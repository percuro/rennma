"""The training plan of one person: what it is for, the profile, the season and its weeks.

A season leads to a main race, or it is a block of weeks with a focus and no race
(services/plan_blocks.py); at most one of them counts for a week. Races on the way
(services/plan_races.py) go with both.

What to train is decided by the rule book alone (app/services/planning, pure functions). Here is
what surrounds it: storing a week once it is made, making it anew without touching what the person
did or changed, and comparing it with the activities.

An injury (services/health_service.py) counts for every week that is made while it lasts: the sport
that is out of the question is not planned, and one that is only possible easily stays easy. The week
that is running is left to the person (services/adaptation.py).

A week holds from the moment it is made; nobody has to confirm it. Making it anew (on demand, or
because goal, block, races or profile changed) keeps every session that is done, moved, skipped or adapted to
how the person was, and every day that is over, and replaces the rest.
"""

import logging
import secrets
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from fastapi import status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.models.plan import (
    STATE_DONE,
    STATE_SKIPPED,
    PlanBlock,
    PlanRace,
    PlanSession,
    PlanWeek,
    SeasonGoal,
    TrainingProfile,
)
from app.models.user import User
from app.schemas.activities import ActivityRow
from app.schemas.plan import (
    AdaptationRead,
    BlockRead,
    DeviceRead,
    FocusChoice,
    FocusSuggestion,
    FocusWrite,
    GoalRead,
    GoalWrite,
    MeansEntry,
    MissedRead,
    PauseAnswer,
    PauseRead,
    PlanRead,
    PlanSetup,
    ProfileRead,
    ProfileWrite,
    RaceWrite,
    RuleRead,
    SeasonRead,
    SeasonWeek,
    SessionChange,
    SessionRead,
    SessionRow,
    StepRead,
    ThresholdValues,
    WeekRead,
)
from app.services import adapted, planning, rule_texts
from app.services.activity_groups import RUN
from app.services.effort import trained, usual_minutes
from app.services.health_service import HealthService
from app.services.history_service import monday
from app.services.plan_blocks import ENDURANCE, WEEK, PlanBlocks, frame_of, rules, to_profile
from app.services.plan_gaps import Pause, PlanGaps
from app.services.plan_matching import is_done, match, state_of
from app.services.plan_races import PlanRaces
from app.services.planning import text as planning_text

logger = logging.getLogger(__name__)

# From this hour on Sunday the next week is made
SUNDAY_HOUR = 18
# How far away a goal may be
MAX_GOAL_DAYS = 730
# A subscribed calendar shows this much of the past
CALENDAR_PAST_DAYS = 60

# Values that are not used any more once they are too old
_AGEING = ("run_pace", "swim_pace", "power")


class PlanService:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime):
        """now: UTC without a zone, as everything stored."""
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now
        self.blocks = PlanBlocks(db, user_id, today, now)
        self.races = PlanRaces(db, user_id, today, now)
        self.health = HealthService(db, user_id, today, now)
        self.gaps = PlanGaps(db, user_id, today, now, self.health)

    # --- Goal and profile -----------------------------------------------------

    def goal(self) -> SeasonGoal | None:
        return self.db.scalar(select(SeasonGoal).where(SeasonGoal.user_id == self.user_id))

    def profile(self) -> TrainingProfile | None:
        return self.db.scalar(select(TrainingProfile).where(TrainingProfile.user_id == self.user_id))

    def goal_read(self, seen_from: date | None = None) -> GoalRead | None:
        """The goal while it still lies ahead (or is today)."""
        goal, seen_from = self.goal(), seen_from or self.today
        if goal is None or goal.day < seen_from:
            return None
        return GoalRead(
            sport=goal.sport,
            format=goal.format,
            day=goal.day,
            name=goal.name,
            days_left=(goal.day - seen_from).days,
        )

    def setup(self, lang: str = "de") -> PlanSetup:
        profile, book = self.profile(), rules()
        return PlanSetup(
            goal=self.goal_read(),
            block=self.blocks.read(self._block()),
            races=self.races.ahead(),
            profile=self._profile_read(profile) if profile is not None else None,
            sports=book.sports(),
            race_minutes={
                sport: {key: book.side_race(sport, key).minutes for key in formats}
                for sport, formats in book.sports().items()
            },
            focuses=[
                FocusChoice(
                    focus=focus.value,
                    weeks=book["focus"][focus.value]["suggested"],
                    why=RuleRead(**rule_texts.explain(book, book["focus"][focus.value]["rule"], lang)),
                )
                for focus in planning.Focus
            ],
            block_weeks=book["blocks"]["weeks"],
            renew_weeks=book["blocks"]["renew_weeks"],
            suggestion=self.blocks.suggestion(profile),
            hours_lately=self.blocks.hours_lately(),
        )

    def _block(self) -> PlanBlock | None:
        """The block of the plan; None on the way to a main race."""
        return self.blocks.current() if self.goal_read() is None else None

    def _profile_read(self, profile: TrainingProfile) -> ProfileRead:
        limit = rules()["targets"]["stale_after_days"]
        known = profile.thresholds
        return ProfileRead(
            hours_now=profile.hours_now,
            hours_peak=profile.hours_peak,
            days=profile.days,
            long_day=profile.long_day,
            means=[MeansEntry(**entry) for entry in profile.means],
            thresholds=ThresholdValues(**{name: entry["value"] for name, entry in known.items()}),
            stale=[
                name
                for name in _AGEING
                if name in known and (self.today - date.fromisoformat(known[name]["day"])).days > limit
            ],
        )

    def set_goal(self, data: GoalWrite, lang: str = "de") -> PlanSetup:
        """From now on the plan leads there: a block ends, and a race on the way of the same day is the goal now."""
        book = rules()
        if data.format not in book.sports().get(data.sport, []):
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "goal_unknown", "Unknown sport or format")
        if not self.today < data.day <= self.today + timedelta(days=MAX_GOAL_DAYS):
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "goal_day_out_of_range",
                "The goal lies between tomorrow and two years from now",
            )
        goal = self.goal()
        if goal is None:
            goal = SeasonGoal(user_id=self.user_id, starts_on=monday(self.today), created_at=self.now)
            self.db.add(goal)
        elif goal.day < self.today or goal.sport != data.sport:
            # Another season
            goal.starts_on = monday(self.today)
        goal.sport, goal.format, goal.day = data.sport, data.format, data.day
        goal.name = data.name.strip() or book.format(data.sport, data.format).label
        # Whoever sets a goal after a break has decided how to go on
        self._remember(self._pause())
        self.blocks.stop(monday(self.today))
        if (race := self.races.on(data.day)) is not None:
            self.db.delete(race)
        self.db.flush()
        self._refresh()
        return self.setup(lang)

    def remove_goal(self) -> None:
        goal = self.goal()
        if goal is not None:
            self.db.delete(goal)
            self._clear_ahead()

    def set_block(self, data: FocusWrite, lang: str = "de") -> PlanSetup:
        """From now on (or next week) without a race to aim at. The one that was stays as a race on the way."""
        goal = self.goal()
        self.blocks.start(data)
        if goal is not None and goal.day >= self.today:
            if self.races.on(goal.day) is None:
                self.db.add(
                    PlanRace(
                        user_id=self.user_id,
                        sport=goal.sport,
                        format=goal.format,
                        day=goal.day,
                        name=goal.name,
                        created_at=self.now,
                    )
                )
            self.db.delete(goal)
        self.db.flush()
        self._refresh()
        return self.setup(lang)

    def remove_block(self) -> None:
        if self._block() is not None:
            self.blocks.stop(monday(self.today))
            self._clear_ahead()

    def write_race(self, data: RaceWrite, race_id: int | None = None, lang: str = "de") -> PlanSetup:
        self.races.write(data, race_id)
        self._refresh()
        return self.setup(lang)

    def remove_race(self, race_id: int) -> None:
        self.db.delete(self.races.get(race_id))
        self.db.flush()
        self._refresh()

    def _clear_ahead(self) -> None:
        """Without a goal or a block there is no plan: what is still ahead goes, what was done stays."""
        for week in self._weeks_from(monday(self.today)):
            matched = self.matched(week)
            for session in list(week.sessions):
                if session.day >= self.today and not is_done(session, matched):
                    week.sessions.remove(session)
            if not week.sessions:
                self.db.delete(week)
        self.db.commit()

    def set_profile(self, data: ProfileWrite, lang: str = "de") -> PlanSetup:
        profile = self.profile()
        before = profile.thresholds if profile is not None else {}
        thresholds = {}
        for name, value in data.thresholds.model_dump(exclude_none=True).items():
            known = before.get(name)
            # A value that did not change keeps its day: it gets old, however often the form is saved
            thresholds[name] = (
                known if known and known["value"] == value else {"value": value, "day": self.today.isoformat()}
            )
        if profile is None:
            profile = TrainingProfile(user_id=self.user_id)
            self.db.add(profile)
        elif profile.hours_now != data.hours_now:
            # "Now" is another one: the hours grow from this week on
            if (goal := self.goal()) is not None:
                goal.starts_on = monday(self.today)
            if (block := self.blocks.current()) is not None:
                block.hours = None
        profile.hours_now, profile.hours_peak = data.hours_now, data.hours_peak
        profile.days, profile.long_day = data.days, data.long_day
        profile.means = [entry.model_dump() for entry in data.means]
        profile.thresholds = thresholds
        self.db.flush()
        self._refresh()
        return self.setup(lang)

    def _refresh(self) -> None:
        """Something the plan is made from changed: make this week, and the next one if it is there, anew."""
        this_week = monday(self.today)
        if self.season() is not None:
            starts = {week.start for week in self._weeks_from(this_week)} | {this_week}
            for block in (self._block(), self.blocks.following()):
                if block is not None and block.starts_on == this_week + WEEK:
                    # It begins on Monday: there is something to see right away
                    starts.add(block.starts_on)
            for start in sorted(starts):
                # Where the season is over by now (the new goal is earlier) nothing is planned
                self._make(start, self._season_of(start))
        self.db.commit()

    # --- The season -----------------------------------------------------------

    def _season_of(self, start: date, means: planning.Profile | None = None) -> planning.SeasonFrame | None:
        """The frame the week from `start` belongs to; None if nothing is planned then. means: with this
        profile instead of the stored one."""
        goal, row = self.goal(), self.profile()
        if row is None:
            return None
        profile = means or to_profile(row)
        if goal is not None and goal.day >= self.today:
            aim = planning.Goal(goal.sport, goal.format, goal.day, goal.name)
            season = planning.build_frame(aim, profile, rules(), goal.starts_on)
        elif (block := self.blocks.covering(start)) is not None:
            season = frame_of(block, profile)
        else:
            return None
        return season if any(frame.start == start for frame in season.weeks) else None

    def season(self, start: date | None = None) -> planning.SeasonFrame | None:
        """What to show for the week from `start`: its own frame, else the running one, else the one
        that begins next. None without a profile, or with neither a goal nor a block ahead."""
        this_week = monday(self.today)
        for week in dict.fromkeys((start or this_week, this_week)):
            if (season := self._season_of(week)) is not None:
                return season
        block, profile = self._block(), self.profile()
        return frame_of(block, to_profile(profile)) if block is not None and profile is not None else None

    def history(self, start: date) -> planning.History:
        """What was really trained before the week that begins on `start`."""
        runs = self.db.scalars(
            select(Activity.seconds).where(
                Activity.user_id == self.user_id,
                Activity.group == RUN,
                # Cross-country skiing wears the colour of running; it does not make a longer run safe
                Activity.type_key.not_like("%skiing%"),
                Activity.day >= start - timedelta(days=30),
                Activity.day < start,
            )
        ).all()
        found = self.db.execute(
            select(Activity.day, Activity.seconds).where(
                Activity.user_id == self.user_id,
                Activity.group.in_(ENDURANCE),
                Activity.day >= start - 3 * WEEK,
                Activity.day < start,
            )
        ).all()
        hours = [0.0, 0.0, 0.0]
        for day, seconds in found:
            hours[(day - (start - 3 * WEEK)).days // 7] += seconds / 3600
        known = self.db.scalar(select(Activity.id).where(Activity.user_id == self.user_id).limit(1)) is not None
        return planning.History(
            longest_run_min_30d=max(runs) // 60 if runs else None,
            # Nothing imported at all is not the same as nothing trained
            recent_week_hours=tuple(hours) if known else (),
        )

    # --- Making a week --------------------------------------------------------

    def _week(self, start: date) -> PlanWeek | None:
        return self.db.scalar(select(PlanWeek).where(PlanWeek.user_id == self.user_id, PlanWeek.start == start))

    def _weeks_from(self, start: date) -> list[PlanWeek]:
        query = select(PlanWeek).where(PlanWeek.user_id == self.user_id, PlanWeek.start >= start)
        return list(self.db.scalars(query.order_by(PlanWeek.start)))

    def activities(self, start: date, end: date) -> list[Activity]:
        """Both days included, in the order they were done."""
        return list(
            self.db.scalars(
                select(Activity)
                .where(Activity.user_id == self.user_id, Activity.day >= start, Activity.day <= end)
                .order_by(Activity.started_local, Activity.id)
            )
        )

    def matched(self, week: PlanWeek) -> dict[int, Activity]:
        return match(week.sessions, self.activities(week.start, week.start + timedelta(days=6)))

    def make(self, start: date) -> None:
        """This week or the next one, on demand."""
        if not self._can_make(start):
            if self.season() is None:
                raise AppError(status.HTTP_409_CONFLICT, "plan_not_ready", "Goal and profile come first")
            raise AppError(status.HTTP_409_CONFLICT, "week_not_open", "Only this week and the next one")
        self._make(start, self._due_season(start))
        self.db.commit()

    def _can_make(self, start: date) -> bool:
        this_week = monday(self.today)
        if start not in (this_week, this_week + WEEK) or self.profile() is None:
            return False
        return self._season_of(start) is not None or (self.goal_read() is None and self.blocks.goes_on(start))

    def _due_season(self, start: date) -> planning.SeasonFrame | None:
        """The frame of a week that is to be made: a block until further notice is followed by the next."""
        season, profile = self._season_of(start), self.profile()
        if season is None and profile is not None and self.goal_read() is None:
            if self.blocks.renew(start, profile) is not None:
                season = self._season_of(start)
        return season

    def make_due(self, hour: int) -> int:
        """What the background job does: this week if it is missing, the next one from Sunday evening on."""
        this_week = monday(self.today)
        due = [this_week]
        if self.today.weekday() == 6 and hour >= SUNDAY_HOUR:
            due.append(this_week + WEEK)
        made = 0
        for start in due:
            if self._week(start) is None and self._can_make(start):
                try:
                    self._make(start, self._due_season(start))
                    self.db.commit()
                except IntegrityError:
                    # The person asked for it at the same moment
                    self.db.rollback()
                    continue
                made += 1
        return made

    def _make(self, start: date, season: planning.SeasonFrame | None) -> None:
        """Make the week anew around what stays; without a season only that is left."""
        week = self._week(start)
        kept: list[PlanSession] = []
        matched: dict[int, Activity] = {}
        if week is not None:
            matched = self.matched(week)
            for session in list(week.sessions):
                if self._stays(session, matched):
                    kept.append(session)
                else:
                    week.sessions.remove(session)
        if season is None:
            if week is not None and not kept:
                self.db.delete(week)
            self.db.flush()
            return
        profile = self.profile()
        assert profile is not None  # there is no season without one
        book = rules()
        frame = next(frame for frame in season.weeks if frame.start == start)
        plan = self._possible(start, frame, to_profile(profile))
        if week is None:
            week = PlanWeek(user_id=self.user_id, start=start)
            self.db.add(week)
        week.phase, week.recovery = frame.phase.value, frame.recovery
        week.focus = frame.focus.value if frame.focus is not None else None
        week.notes = list(dict.fromkeys((*frame.notes, *plan.notes)))
        week.rules_version, week.created_at = book.version, self.now
        uids = planning.session_uids(plan, secrets.token_hex(8))
        for session, uid in self._missing(zip(plan.sessions, uids, strict=True), kept, matched):
            week.sessions.append(self._row(session, uid))
        self.db.flush()

    def _possible(self, start: date, frame: planning.WeekFrame, profile: planning.Profile) -> planning.WeekPlan:
        """The sessions of a week, as far as an injury, a vacation and the days after an illness allow them."""
        book, history, races = rules(), self.history(start), self.races.around(start)
        days = [self.health.sports_on(day) for day in self._days_left(start)]
        # What cannot be done on any day of it; a vacation that takes only some of them comes below
        left = [m for m in profile.means if any(day.get(m.modality, planning.FREE).possible for day in days)]
        if len(left) == len(profile.means):
            plan = planning.build_week(frame, profile, book, history, races)
        else:
            other = replace(profile, means=tuple(left)) if any(m.modality not in _NO_ENDURANCE for m in left) else None
            season = self._season_of(start, other) if other is not None else None
            plan = None
            if season is not None:
                frame = next(f for f in season.weeks if f.start == start)
                plan = planning.build_week(frame, other, book, history, races)
            if plan is None or not any(s.modality not in _NO_ENDURANCE for s in plan.sessions):
                # Nothing is left to train for this goal: only a race stays, whether to start is the person's call
                plan = planning.build_week(frame, profile, book, history, races)
                plan = replace(plan, sessions=tuple(s for s in plan.sessions if s.kind is planning.Kind.RACE), notes=())
        plan = replace(plan, sessions=self._where_possible(plan.sessions, profile, history))
        usual = self._usual()
        return replace(plan, sessions=tuple(self._gentler(session, usual) for session in plan.sessions))

    def _days_left(self, start: date) -> list[date]:
        """The days of a week from today on."""
        return [day for day in (start + timedelta(days=n) for n in range(7)) if day >= self.today] or [start]

    def _where_possible(
        self, sessions: Iterable[planning.Session], profile: planning.Profile, history: planning.History
    ) -> tuple[planning.Session, ...]:
        """On the days of a vacation another sport that can be done there, or nothing. It is not made up for."""
        out: list[planning.Session] = []
        for session in sessions:
            sports = self.health.sports_on(session.day)
            if session.kind is not planning.Kind.RACE and sports.get(session.modality, planning.FREE).away:
                other = planning.instead(session, profile, sports, rules(), history.longest_run_min_30d)
                if other is None or any((s.day, s.modality) == (other.day, other.modality) for s in out):
                    continue
                session = replace(other, why=(adapted.WHY,))
            out.append(session)
        return tuple(out)

    def _gentler(self, session: planning.Session, usual: dict[planning.Modality, float]) -> planning.Session:
        """As easy as the way back from an injury or an illness asks for on that day."""
        sport = self.health.sports_on(session.day).get(session.modality, planning.FREE)
        ill = self.health.illness_on(session.day)
        softer = session
        if sport.level is planning.Allowed.EASY and (session.hard or sport.returning):
            softer = planning.soften(session, sport, rules(), usual.get(session.modality))
        elif ill.limit is not None and not ill.ill and session.hard:
            softer = planning.soften(session, planning.FREE, rules())
        # That it is easy is all the plan says about it: the reason is nobody else's business
        return softer if softer is session else replace(softer, why=(adapted.WHY,))

    def follow_health(self) -> None:
        """Something was entered or changed about it: weeks after this one that are there are made anew."""
        for week in self._weeks_from(monday(self.today) + WEEK):
            self._make(week.start, self._season_of(week.start))
        self.db.commit()

    def _pause(self) -> Pause | None:
        """The break to ask about, while there is a plan it is a break from."""
        season, profile = self.season(), self.profile()
        return self.gaps.pause(profile, season.weeks[0].start) if season is not None and profile is not None else None

    def _remember(self, pause: Pause | None) -> None:
        profile = self.profile()
        if pause is not None and profile is not None:
            profile.pause_answered = pause.last

    def answer_pause(self, data: PauseAnswer) -> None:
        """Go on as planned, or begin anew: a goal keeps its day and the hours grow from those of the
        profile again; weeks without a race become the ones for coming back."""
        pause = self._pause()
        if pause is None or pause.last != data.last:
            raise AppError(status.HTTP_409_CONFLICT, "pause_answered", "This break was answered already")
        self._remember(pause)
        if data.restart:
            goal = self.goal()
            if goal is not None and self.goal_read() is not None:
                goal.starts_on = monday(self.today)
            else:
                self.blocks.come_back()
            self.db.flush()
            self._refresh()
        self.db.commit()

    def make_anew(self) -> None:
        """This week, and the next one if it is there, from what was really trained."""
        self._refresh()

    def around(self, day: date) -> planning.Around:
        """What a suggestion for a session of that day needs to know about the sports."""
        profile = self.profile()
        return planning.Around(
            sports=self.health.sports_on(day),
            profile=to_profile(profile) if profile is not None else None,
            usual=self._usual(),
            longest_run=self.history(self.today).longest_run_min_30d,
        )

    def _usual(self) -> dict[planning.Modality, float]:
        return usual_minutes(trained(self.db, self.user_id, self.today - 4 * WEEK, self.today, self.means()))

    def means(self) -> list[planning.Modality]:
        """The sports of the profile, in the order of preference; empty without one."""
        profile = self.profile()
        return [planning.Modality(entry["modality"]) for entry in profile.means] if profile is not None else []

    def _stays(self, session: PlanSession, matched: dict[int, Activity]) -> bool:
        return (
            session.day < self.today
            or session.state is not None
            or session.moved
            or session.adaptation is not None
            or is_done(session, matched)
        )

    def _missing(
        self,
        made: Iterable[tuple[planning.Session, str]],
        kept: list[PlanSession],
        matched: dict[int, Activity],
    ) -> list[tuple[planning.Session, str]]:
        """What of a freshly made week is not there yet.

        A session that stays takes the place of the one it was made from; else, unless it was only
        missed, of one of the same kind, else of the same sport. Days that are over get nothing new:
        what was missed is not made up for.
        """
        kept, left = list(kept), list(made)

        def take(same) -> None:
            for session in list(kept):
                found = next((entry for entry in left if same(session, entry[0])), None)
                if found is not None:
                    left.remove(found)
                    kept.remove(session)

        def was(row: PlanSession, session: planning.Session) -> bool:
            # What it was planned as, whatever a balance made of it since
            return adapted.origin(row) == (session.modality.value, session.kind.value)

        def like(row: PlanSession, session: planning.Session) -> bool:
            return (row.modality, row.kind) == (session.modality.value, session.kind.value)

        take(lambda row, session: was(row, session) and row.planned_day == session.day)
        kept = [row for row in kept if self._counts(row, matched)]
        left = [entry for entry in left if entry[0].day >= self.today]
        take(was)
        take(like)
        take(lambda row, session: adapted.origin(row)[0] == session.modality.value)
        take(lambda row, session: row.modality == session.modality.value)
        return left

    @staticmethod
    def _counts(row: PlanSession, matched: dict[int, Activity]) -> bool:
        """Whether a session was not just missed."""
        return row.state is not None or row.moved or row.adaptation is not None or is_done(row, matched)

    def _row(self, session: planning.Session, uid: str) -> PlanSession:
        return PlanSession(
            user_id=self.user_id,
            uid=uid,
            day=session.day,
            planned_day=session.day,
            **adapted.content(session),
            state=None,
            changed_at=self.now,
        )

    # --- Reading --------------------------------------------------------------

    def read(self, start: date | None) -> PlanRead:
        start = monday(start or self.today)
        end = start + timedelta(days=6)
        season, week = self.season(start), self._week(start)
        frames = season.weeks if season is not None else ()
        numbers = {frame.start: frame.index + 1 for frame in frames}
        activities = self.activities(start, end)
        matched = match(week.sessions, activities) if week is not None else {}
        used = {activity.id for activity in matched.values()}
        made = {found.start for found in self._weeks_from(frames[0].start)} if frames else set()
        race_weeks = {monday(race.day) for race in self.races.rows(frames[0].start)} if frames else set()
        return PlanRead(
            today=self.today,
            goal=self.goal_read(),
            block=self.blocks.read(self._block()),
            next_block=self.blocks.read(self.blocks.following()) if self._block() is not None else None,
            races=self.races.ahead(),
            suggestion=self._next_block(),
            has_profile=self.profile() is not None,
            **(self._undone(week) if start == monday(self.today) else {"pause": None, "missed": None}),
            season=SeasonRead(
                current=numbers.get(monday(self.today)),
                weeks=[
                    SeasonWeek(
                        start=frame.start,
                        phase=frame.phase.value,
                        recovery=frame.recovery,
                        minutes=frame.minutes,
                        focus=frame.focus.value if frame.focus is not None else None,
                        side_race=frame.start in race_weeks,
                        race=frame.race_day is not None,
                        made=frame.start in made,
                    )
                    for frame in frames
                ],
            )
            if season is not None
            else None,
            start=start,
            end=end,
            week=self._week_read(week, numbers.get(start), matched, activities) if week is not None else None,
            extra=[ActivityRow.model_validate(activity) for activity in activities if activity.id not in used],
            can_make=self._can_make(start),
        )

    def _undone(self, week: PlanWeek | None) -> dict[str, PauseRead | MissedRead | None]:
        """The break or the missed session to ask about; a break leaves no room for single sessions."""
        profile = self.profile()
        if profile is None or (pause := self._pause()) is None:
            return {"pause": None, "missed": self._missed(profile) if profile is not None else None}
        lighter = week is not None and "scaled_to_history" in week.notes
        read = PauseRead(days=pause.days, last=pause.last, over=pause.over, lighter=lighter, hours=profile.hours_now)
        return {"pause": read, "missed": None}

    def _missed(self, profile: TrainingProfile) -> MissedRead | None:
        week = self._week(monday(self.today - timedelta(days=1)))
        if week is None:
            return None
        matched = self.matched(week)
        row = self.gaps.missed(row for row in week.sessions if state_of(row, matched, self.today) == "missed")
        if row is None:
            return None
        return MissedRead(
            session=self.session_row(row, matched), move_to=self.gaps.move_to(row, week.sessions, profile)
        )

    def _next_block(self) -> FocusSuggestion | None:
        """What could come next, once nothing is planned after this week."""
        profile = self.profile()
        if profile is None or self.goal_read() is not None:
            return None
        block = self.blocks.current()
        if self.blocks.following() is not None:
            return None
        last = monday(self.today) + WEEK - timedelta(days=1)
        if block is not None and (block.renews or self.blocks.read(block).end > last):
            return None
        return self.blocks.suggestion(profile)

    def _week_read(
        self, week: PlanWeek, number: int | None, matched: dict[int, Activity], activities: list[Activity]
    ) -> WeekRead:
        rows = sorted(week.sessions, key=lambda s: (s.day, s.kind == planning.Kind.STRENGTH, s.id))
        counted = [row for row in rows if row.state != STATE_SKIPPED]
        by_hand = sum(row.minutes for row in counted if row.state == STATE_DONE and row.id not in matched)
        hard = sorted({row.day for row in counted if planning.Kind(row.kind) in _HARD})
        return WeekRead(
            start=week.start,
            end=week.start + timedelta(days=6),
            number=number,
            phase=week.phase,
            focus=week.focus,
            recovery=week.recovery,
            notes=[*week.notes, *self._health_notes(week)],
            sessions=[self.session_row(row, matched) for row in rows],
            minutes_planned=sum(row.minutes for row in counted),
            minutes_done=round(sum(activity.seconds for activity in activities) / 60) + by_hand,
            hard_in_a_row=any((b - a).days == 1 for a, b in zip(hard, hard[1:], strict=False)),
        )

    def _health_notes(self, week: PlanWeek) -> list[str]:
        """What an injury or a vacation does to this week. Worked out on reading: what is stored tells nothing of it."""
        if week.start + WEEK <= self.today:
            return []
        limits = self.health.sports_on(max(week.start, self.today))
        blocked = [m for m in self.means() if limits.get(m, planning.FREE).level is planning.Allowed.NO]
        away = any(self.health.on_vacation(day) for day in self._days_left(week.start))
        return [*(f"sport_blocked:{modality.value}" for modality in blocked), *(["vacation"] if away else [])]

    def session_row(self, row: PlanSession, matched: dict[int, Activity]) -> SessionRow:
        activity = matched.get(row.id)
        return SessionRow(
            id=row.id,
            day=row.day,
            modality=row.modality,
            group=row.group,
            kind=row.kind,
            name=row.name,
            minutes=row.minutes,
            reps=row.reps,
            rep_minutes=row.rep_minutes,
            indoor=row.indoor,
            tags=row.tags,
            state=state_of(row, matched, self.today),
            moved=row.moved,
            adaptation=self._adaptation_read(row, matched),
            activity=ActivityRow.model_validate(activity) if activity is not None else None,
        )

    def _adaptation_read(self, row: PlanSession, matched: dict[int, Activity]) -> AdaptationRead | None:
        if row.adaptation is None:
            return None
        can_undo = adapted.can_undo(row, is_done(row, matched), self.today)
        return AdaptationRead(**adapted.told(row), can_undo=can_undo)

    def sessions(self, start: date, end: date, skipped: bool = False) -> list[tuple[PlanSession, bool]]:
        """The sessions of these days, and whether each is done; those that were skipped only on request."""
        rows = list(
            self.db.scalars(
                select(PlanSession)
                .where(PlanSession.user_id == self.user_id, PlanSession.day >= start, PlanSession.day <= end)
                .order_by(PlanSession.day, PlanSession.id)
            )
        )
        matched = match(rows, self.activities(start, end))
        return [(row, is_done(row, matched)) for row in rows if skipped or row.state != STATE_SKIPPED]

    def day_sessions(self) -> tuple[list[PlanSession], dict[int, Activity]]:
        """Today's sessions, and what each was done with."""
        query = select(PlanSession).where(PlanSession.user_id == self.user_id, PlanSession.day == self.today)
        rows = list(self.db.scalars(query.order_by(PlanSession.id)))
        return rows, match(rows, self.activities(self.today, self.today))

    def has_week(self, start: date) -> bool:
        return self._week(start) is not None

    # --- One session ----------------------------------------------------------

    def own_session(self, session_id: int) -> PlanSession:
        row = self.db.get(PlanSession, session_id)
        # Somebody else's is as unknown as one that does not exist
        if row is None or row.user_id != self.user_id:
            raise AppError(status.HTTP_404_NOT_FOUND, "planned_session_not_found", "Session not found")
        return row

    def thresholds(self) -> tuple[planning.Thresholds, bool]:
        """What the targets are made from: the person's own values first, then Garmin's heart rate
        zones. True if the heart rates are Garmin's."""
        profile = self.profile()
        known = profile.thresholds if profile is not None else {}

        def threshold(name: str, convert=float) -> planning.Threshold | None:
            entry = known.get(name)
            if entry is None:
                return None
            return planning.Threshold(convert(entry["value"]), date.fromisoformat(entry["day"]))

        own = planning.Thresholds(
            heart_rate=threshold("heart_rate"),
            run_speed=threshold("run_pace", lambda seconds: 1000 / seconds),
            swim_speed=threshold("swim_pace", lambda seconds: 100 / seconds),
            power=threshold("power"),
        )
        zones = self.db.scalar(select(GarminLink.heart_zones).where(GarminLink.user_id == self.user_id))
        if not zones or own.heart_rate is not None:
            return own, False
        try:
            return planning.thresholds_from_garmin(zones, None, None).with_own(own), True
        except ValueError:
            logger.warning("Garmin's heart rate zones of account %s make no sense", self.user_id)
            return own, False

    def workout(self, row: PlanSession) -> tuple[planning.Workout, str | None]:
        thresholds, garmin = self.thresholds()
        workout = planning.build_workout(adapted.to_session(row), thresholds, rules())
        targets = workout.targets()
        heart_rate = any(target.heart_rate for target in targets)
        own = any(target.speed or target.power for target in targets) or (heart_rate and not garmin)
        if heart_rate and garmin:
            return workout, "both" if own else "garmin"
        return workout, "own" if own else None

    def session(self, session_id: int, lang: str) -> SessionRead:
        row = self.own_session(session_id)
        matched = self.matched(row.week)
        workout, source = self.workout(row)
        book, modality = rules(), planning.Modality(row.modality)
        reasons = [*row.why, *(rule for target in workout.targets() for rule in target.why)]
        return SessionRead(
            **self.session_row(row, matched).model_dump(),
            week_start=row.week.start,
            phase=row.week.phase,
            focus=row.week.focus,
            recovery=row.week.recovery,
            blocks=[
                BlockRead(
                    repeat=block.repeat,
                    steps=[
                        StepRead(
                            role=step.role.value,
                            seconds=step.seconds,
                            zone=step.target.zone.value,
                            aims=planning_text.target_parts(step.target, modality, lang),
                        )
                        for step in block.steps
                    ],
                )
                for block in workout.blocks
            ],
            hints=planning_text.tag_lines(workout.session, lang),
            why=[RuleRead(**rule_texts.explain(book, rule, lang)) for rule in dict.fromkeys(reasons)],
            aims_from=source,
            devices=[
                DeviceRead(key=maker.key, label=maker.label, tested=maker.tested)
                for maker in planning.MAKERS.values()
                if maker.format is not None and modality in maker.modalities and workout.blocks
            ],
        )

    def change(self, session_id: int, data: SessionChange, lang: str) -> SessionRead:
        row = self.own_session(session_id)
        if data.day is not None and data.day != row.day:
            if row.kind == planning.Kind.RACE:
                raise AppError(status.HTTP_409_CONFLICT, "race_day_fixed", "A race is moved where it was entered")
            if is_done(row, self.matched(row.week)):
                raise AppError(status.HTTP_409_CONFLICT, "session_done", "What is done stays where it is")
            if not row.week.start <= data.day < row.week.start + WEEK:
                raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "session_other_week", "Only within the same week")
            # Moved by hand, it no longer changes places with another one
            adapted.forget(row, adapted.MOVED)
            row.day, row.changed_at = data.day, self.now
        if data.state is not None:
            row.state = None if data.state == "planned" else data.state
            row.changed_at = self.now
            if row.state != STATE_SKIPPED:
                adapted.forget(row, adapted.SKIPPED)
        self.db.commit()
        return self.session(session_id, lang)

    def file(self, session_id: int, maker: str) -> planning.ExportFile:
        row = self.own_session(session_id)
        try:
            return planning.export_workout(self.workout(row)[0], maker, self.now.replace(tzinfo=UTC), rules())
        except planning.ExportError as exc:
            raise AppError(status.HTTP_404_NOT_FOUND, "no_workout_file", "No file for this sport and device") from exc

    def calendar(self, lang: str) -> str:
        """The plan as a feed: everything ahead and the last weeks, without what was skipped."""
        rows = self.db.scalars(
            select(PlanSession)
            .where(
                PlanSession.user_id == self.user_id,
                PlanSession.day >= self.today - timedelta(days=CALENDAR_PAST_DAYS),
                (PlanSession.state.is_(None)) | (PlanSession.state != STATE_SKIPPED),
            )
            .order_by(PlanSession.day, PlanSession.id)
        )
        entries = [planning.Entry(row.uid, self.workout(row)[0], row.changed_at.replace(tzinfo=UTC)) for row in rows]
        return planning.calendar(entries, "Training", lang)


_NO_ENDURANCE = {planning.Modality.STRENGTH, planning.Modality.OTHER}
_HARD = {planning.Kind.THRESHOLD, planning.Kind.INTERVALS, planning.Kind.RACE}


def make_due_weeks(db: Session, today: date, hour: int, now: datetime) -> int:
    """The weeks that are due for everybody; one person's trouble does not keep the others waiting."""
    query = select(User.id).join(TrainingProfile, TrainingProfile.user_id == User.id).where(User.is_active)
    made = 0
    for user_id in db.scalars(query).all():
        try:
            made += PlanService(db, user_id, today, now).make_due(hour)
        except Exception:
            logger.exception("The plan of account %s could not be made", user_id)
            db.rollback()
    return made


def delete_all(db: Session, user_id: int) -> None:
    """Everything of the plan, for a deleted account."""
    for model in (PlanSession, PlanWeek, PlanBlock, PlanRace, SeasonGoal, TrainingProfile):
        db.execute(delete(model).where(model.user_id == user_id))

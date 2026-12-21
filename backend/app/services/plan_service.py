"""The training plan of one person: goal, profile, the season and its weeks.

What to train is decided by the rule book alone (app/services/planning, pure functions). Here is
what surrounds it: storing a week once it is made, making it anew without touching what the person
did or changed, and comparing it with the activities.

A week holds from the moment it is made; nobody has to confirm it. Making it anew (on demand, or
because goal or profile changed) keeps every session that is done, moved or skipped and every day
that is over, and replaces the rest.
"""

import logging
import secrets
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta

from fastapi import status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.garmin import GarminLink
from app.models.plan import STATE_DONE, STATE_SKIPPED, PlanSession, PlanWeek, SeasonGoal, TrainingProfile
from app.models.user import User
from app.schemas.activities import ActivityRow
from app.schemas.plan import (
    BlockRead,
    DeviceRead,
    GoalRead,
    GoalWrite,
    MeansEntry,
    PlanRead,
    PlanSetup,
    ProfileRead,
    ProfileWrite,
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
from app.services import planning, rule_texts
from app.services.activity_groups import BIKE, RUN, STRENGTH, SWIM
from app.services.history_service import monday
from app.services.plan_matching import is_done, match, state_of
from app.services.planning import text as planning_text

logger = logging.getLogger(__name__)

# From this hour on Sunday the next week is made
SUNDAY_HOUR = 18
# How far away a goal may be
MAX_GOAL_DAYS = 730
# A subscribed calendar shows this much of the past
CALENDAR_PAST_DAYS = 60
WEEK = timedelta(days=7)

_GROUPS = {
    planning.Modality.RUN: RUN,
    planning.Modality.TRAIL: RUN,
    planning.Modality.XC_CLASSIC: RUN,
    planning.Modality.XC_SKATE: RUN,
    planning.Modality.BIKE: BIKE,
    planning.Modality.SWIM: SWIM,
    planning.Modality.STRENGTH: STRENGTH,
}
_ENDURANCE = (SWIM, BIKE, RUN)
# Values that are not used any more once they are too old
_AGEING = ("run_pace", "swim_pace", "power")


def rules() -> planning.Rules:
    return planning.Rules.load()


def to_session(row: PlanSession) -> planning.Session:
    return planning.Session(
        day=row.day,
        modality=planning.Modality(row.modality),
        kind=planning.Kind(row.kind),
        minutes=row.minutes,
        zones=planning.Zones(row.zone_low, row.zone_mid, row.zone_high),
        discipline=planning.Discipline(row.discipline) if row.discipline else None,
        reps=row.reps,
        rep_minutes=row.rep_minutes,
        tags=tuple(row.tags),
        why=tuple(row.why),
        indoor=row.indoor,
    )


class PlanService:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime):
        """now: UTC without a zone, as everything stored."""
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now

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

    def setup(self) -> PlanSetup:
        profile = self.profile()
        return PlanSetup(
            goal=self.goal_read(),
            profile=self._profile_read(profile) if profile is not None else None,
            sports=rules().sports(),
        )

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

    def set_goal(self, data: GoalWrite) -> PlanSetup:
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
        self.db.flush()
        self._refresh()
        return self.setup()

    def remove_goal(self) -> None:
        """Without a goal there is no plan: what is still ahead goes, what was done stays."""
        goal = self.goal()
        if goal is None:
            return
        self.db.delete(goal)
        for week in self._weeks_from(monday(self.today)):
            matched = self._matched(week)
            for session in list(week.sessions):
                if session.day >= self.today and not is_done(session, matched):
                    week.sessions.remove(session)
            if not week.sessions:
                self.db.delete(week)
        self.db.commit()

    def set_profile(self, data: ProfileWrite) -> PlanSetup:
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
        elif profile.hours_now != data.hours_now and (goal := self.goal()) is not None:
            # "Now" is another one: the hours grow from this week on
            goal.starts_on = monday(self.today)
        profile.hours_now, profile.hours_peak = data.hours_now, data.hours_peak
        profile.days, profile.long_day = data.days, data.long_day
        profile.means = [entry.model_dump() for entry in data.means]
        profile.thresholds = thresholds
        self.db.flush()
        self._refresh()
        return self.setup()

    def _refresh(self) -> None:
        """Goal or profile changed: make this week, and the next one if it is there, anew."""
        season = self.season()
        if season is None:
            self.db.commit()
            return
        this_week = monday(self.today)
        starts = {week.start for week in self._weeks_from(this_week)} | {this_week}
        inside = {frame.start for frame in season.weeks}
        for start in sorted(starts):
            if start in inside:
                self._make(start, season)
            else:
                # The new goal is earlier: nothing is planned after it
                self._make(start, season, after=True)
        self.db.commit()

    # --- The season -----------------------------------------------------------

    def _means(self, profile: TrainingProfile) -> planning.Profile:
        return planning.Profile(
            hours_now=profile.hours_now,
            hours_peak=profile.hours_peak,
            days=tuple(profile.days),
            long_day=profile.long_day,
            means=tuple(
                planning.Means(
                    planning.Modality(entry["modality"]),
                    months=frozenset(entry["months"]) if entry["months"] else None,
                    min_sessions=entry["min_sessions"],
                    max_sessions=entry["max_sessions"],
                )
                for entry in profile.means
            ),
        )

    def season(self) -> planning.SeasonFrame | None:
        """The frame from the first week to the goal; None without a goal ahead or without a profile."""
        goal, profile = self.goal(), self.profile()
        if goal is None or profile is None or goal.day < self.today:
            return None
        aim = planning.Goal(goal.sport, goal.format, goal.day, goal.name)
        return planning.build_frame(aim, self._means(profile), rules(), goal.starts_on)

    def _history(self, start: date) -> planning.History:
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
                Activity.group.in_(_ENDURANCE),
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

    def _matched(self, week: PlanWeek) -> dict[int, Activity]:
        return match(week.sessions, self.activities(week.start, week.start + timedelta(days=6)))

    def make(self, start: date) -> None:
        """This week or the next one, on demand."""
        season = self.season()
        if season is None:
            raise AppError(status.HTTP_409_CONFLICT, "plan_not_ready", "Goal and profile come first")
        if not self._can_make(start, season):
            raise AppError(status.HTTP_409_CONFLICT, "week_not_open", "Only this week and the next one")
        self._make(start, season)
        self.db.commit()

    def _can_make(self, start: date, season: planning.SeasonFrame) -> bool:
        this_week = monday(self.today)
        return start in (this_week, this_week + WEEK) and any(frame.start == start for frame in season.weeks)

    def make_due(self, hour: int) -> int:
        """What the background job does: this week if it is missing, the next one from Sunday evening on."""
        season = self.season()
        if season is None:
            return 0
        this_week = monday(self.today)
        due = [this_week]
        if self.today.weekday() == 6 and hour >= SUNDAY_HOUR:
            due.append(this_week + WEEK)
        made = 0
        for start in due:
            if self._can_make(start, season) and self._week(start) is None:
                try:
                    self._make(start, season)
                    self.db.commit()
                except IntegrityError:
                    # The person asked for it at the same moment
                    self.db.rollback()
                    continue
                made += 1
        return made

    def _make(self, start: date, season: planning.SeasonFrame, *, after: bool = False) -> None:
        """Make the week anew around what stays; after=True: the season is over, only what stays stays."""
        week = self._week(start)
        kept: list[PlanSession] = []
        matched: dict[int, Activity] = {}
        if week is not None:
            matched = self._matched(week)
            for session in list(week.sessions):
                if self._stays(session, matched):
                    kept.append(session)
                else:
                    week.sessions.remove(session)
        if after:
            if week is not None and not kept:
                self.db.delete(week)
            self.db.flush()
            return
        profile = self.profile()
        assert profile is not None  # season() is None without one
        book = rules()
        frame = next(frame for frame in season.weeks if frame.start == start)
        plan = planning.build_week(frame, self._means(profile), book, self._history(start))
        if week is None:
            week = PlanWeek(user_id=self.user_id, start=start)
            self.db.add(week)
        week.phase, week.recovery = frame.phase.value, frame.recovery
        week.notes = list(dict.fromkeys((*frame.notes, *plan.notes)))
        week.rules_version, week.created_at = book.version, self.now
        uids = planning.session_uids(plan, secrets.token_hex(8))
        for session, uid in self._missing(zip(plan.sessions, uids, strict=True), kept, matched):
            week.sessions.append(self._row(session, uid))
        self.db.flush()

    def _stays(self, session: PlanSession, matched: dict[int, Activity]) -> bool:
        return session.day < self.today or session.state is not None or session.moved or is_done(session, matched)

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

        def like(row: PlanSession, session: planning.Session) -> bool:
            return (row.modality, row.kind) == (session.modality.value, session.kind.value)

        take(lambda row, session: like(row, session) and row.planned_day == session.day)
        kept = [row for row in kept if row.state is not None or row.moved or is_done(row, matched)]
        left = [entry for entry in left if entry[0].day >= self.today]
        take(like)
        take(lambda row, session: row.modality == session.modality.value)
        return left

    def _row(self, session: planning.Session, uid: str) -> PlanSession:
        return PlanSession(
            user_id=self.user_id,
            uid=uid,
            day=session.day,
            planned_day=session.day,
            modality=session.modality.value,
            group=_GROUPS[session.modality],
            kind=session.kind.value,
            minutes=session.minutes,
            discipline=session.discipline.value if session.discipline else None,
            zone_low=session.zones.low,
            zone_mid=session.zones.mid,
            zone_high=session.zones.high,
            reps=session.reps,
            rep_minutes=session.rep_minutes,
            indoor=session.indoor,
            tags=list(session.tags),
            why=list(session.why),
            state=None,
            changed_at=self.now,
        )

    # --- Reading --------------------------------------------------------------

    def read(self, start: date | None) -> PlanRead:
        start = monday(start or self.today)
        end = start + timedelta(days=6)
        season, week = self.season(), self._week(start)
        frames = season.weeks if season is not None else ()
        numbers = {frame.start: frame.index + 1 for frame in frames}
        activities = self.activities(start, end)
        matched = match(week.sessions, activities) if week is not None else {}
        used = {activity.id for activity in matched.values()}
        made = {found.start for found in self._weeks_from(frames[0].start)} if frames else set()
        return PlanRead(
            today=self.today,
            goal=self.goal_read(),
            has_profile=self.profile() is not None,
            season=SeasonRead(
                current=numbers.get(monday(self.today)),
                weeks=[
                    SeasonWeek(
                        start=frame.start,
                        phase=frame.phase.value,
                        recovery=frame.recovery,
                        minutes=frame.minutes,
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
            can_make=season is not None and self._can_make(start, season),
        )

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
            recovery=week.recovery,
            notes=week.notes,
            sessions=[self.session_row(row, matched) for row in rows],
            minutes_planned=sum(row.minutes for row in counted),
            minutes_done=round(sum(activity.seconds for activity in activities) / 60) + by_hand,
            hard_in_a_row=any((b - a).days == 1 for a, b in zip(hard, hard[1:], strict=False)),
        )

    def session_row(self, row: PlanSession, matched: dict[int, Activity]) -> SessionRow:
        activity = matched.get(row.id)
        return SessionRow(
            id=row.id,
            day=row.day,
            modality=row.modality,
            group=row.group,
            kind=row.kind,
            minutes=row.minutes,
            reps=row.reps,
            rep_minutes=row.rep_minutes,
            indoor=row.indoor,
            tags=row.tags,
            state=state_of(row, matched, self.today),
            moved=row.moved,
            activity=ActivityRow.model_validate(activity) if activity is not None else None,
        )

    def sessions(self, start: date, end: date) -> list[tuple[PlanSession, bool]]:
        """The sessions of these days without the skipped ones, and whether each is done."""
        rows = list(
            self.db.scalars(
                select(PlanSession)
                .where(PlanSession.user_id == self.user_id, PlanSession.day >= start, PlanSession.day <= end)
                .order_by(PlanSession.day, PlanSession.id)
            )
        )
        matched = match(rows, self.activities(start, end))
        return [(row, is_done(row, matched)) for row in rows if row.state != STATE_SKIPPED]

    def day_sessions(self) -> tuple[list[PlanSession], dict[int, Activity]]:
        """Today's sessions, and what each was done with."""
        query = select(PlanSession).where(PlanSession.user_id == self.user_id, PlanSession.day == self.today)
        rows = list(self.db.scalars(query.order_by(PlanSession.id)))
        return rows, match(rows, self.activities(self.today, self.today))

    def has_week(self, start: date) -> bool:
        return self._week(start) is not None

    # --- One session ----------------------------------------------------------

    def _session(self, session_id: int) -> PlanSession:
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
        workout = planning.build_workout(to_session(row), thresholds, rules())
        targets = workout.targets()
        heart_rate = any(target.heart_rate for target in targets)
        own = any(target.speed or target.power for target in targets) or (heart_rate and not garmin)
        if heart_rate and garmin:
            return workout, "both" if own else "garmin"
        return workout, "own" if own else None

    def session(self, session_id: int, lang: str) -> SessionRead:
        row = self._session(session_id)
        matched = self._matched(row.week)
        workout, source = self.workout(row)
        book, modality = rules(), planning.Modality(row.modality)
        reasons = [*row.why, *(rule for target in workout.targets() for rule in target.why)]
        return SessionRead(
            **self.session_row(row, matched).model_dump(),
            week_start=row.week.start,
            phase=row.week.phase,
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
        row = self._session(session_id)
        if data.day is not None and data.day != row.day:
            if is_done(row, self._matched(row.week)):
                raise AppError(status.HTTP_409_CONFLICT, "session_done", "What is done stays where it is")
            if not row.week.start <= data.day < row.week.start + WEEK:
                raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "session_other_week", "Only within the same week")
            row.day, row.changed_at = data.day, self.now
        if data.state is not None:
            row.state = None if data.state == "planned" else data.state
            row.changed_at = self.now
        self.db.commit()
        return self.session(session_id, lang)

    def file(self, session_id: int, maker: str) -> planning.ExportFile:
        row = self._session(session_id)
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


_HARD = {planning.Kind.THRESHOLD, planning.Kind.INTERVALS}


def make_due_weeks(db: Session, today: date, hour: int, now: datetime) -> int:
    """The weeks that are due for everybody; one person's trouble does not keep the others waiting."""
    query = select(User.id).join(SeasonGoal, SeasonGoal.user_id == User.id).where(User.is_active)
    made = 0
    for user_id in db.scalars(query.where(SeasonGoal.day >= today)).all():
        try:
            made += PlanService(db, user_id, today, now).make_due(hour)
        except Exception:
            logger.exception("The plan of account %s could not be made", user_id)
            db.rollback()
    return made


def delete_all(db: Session, user_id: int) -> None:
    """Everything of the plan, for a deleted account."""
    for model in (PlanSession, PlanWeek, SeasonGoal, TrainingProfile):
        db.execute(delete(model).where(model.user_id == user_id))

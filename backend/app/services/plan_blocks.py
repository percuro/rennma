"""Weeks without a race to aim at: the blocks of one person, one after the other.

At most one block counts for a week. Starting one ends whatever else would have counted from that
Monday on. One "until further notice" is a block like the others that is followed by the next as
soon as a week after it is due; what the next one works on is the app's own suggestion, except
that whoever holds their form goes on doing so.

Nothing here commits: that is the plan's business (services/plan_service.py).
"""

from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.activity import Activity
from app.models.plan import PlanBlock, SeasonGoal, TrainingProfile
from app.schemas.plan import FocusRead, FocusSuggestion, FocusWrite
from app.services import planning
from app.services.activity_groups import BIKE, OTHER, RUN, STRENGTH, SWIM
from app.services.history_service import monday

WEEK = timedelta(days=7)
ENDURANCE = (SWIM, BIKE, RUN)
# The usual hours are a mean of this many full weeks
USUAL_WEEKS = 4
# A block that ended longer ago says nothing about what comes next
LAST_BLOCK_DAYS = 28
# With heart rates for less than this share of the time nobody knows how hard it was
KNOWN_SHARE = 0.5
GROUP_OF = {
    planning.Modality.RUN: RUN,
    planning.Modality.TRAIL: RUN,
    planning.Modality.XC_CLASSIC: RUN,
    planning.Modality.XC_SKATE: RUN,
    planning.Modality.BIKE: BIKE,
    planning.Modality.SWIM: SWIM,
    planning.Modality.STRENGTH: STRENGTH,
    # A race of several sports
    planning.Modality.OTHER: OTHER,
}
_SPORT_OF = {RUN: "running", BIKE: "cycling", SWIM: "swimming"}


def rules() -> planning.Rules:
    return planning.Rules.load()


def to_profile(row: TrainingProfile) -> planning.Profile:
    return planning.Profile(
        hours_now=row.hours_now,
        hours_peak=row.hours_peak,
        days=tuple(row.days),
        long_day=row.long_day,
        means=tuple(
            planning.Means(
                planning.Modality(entry["modality"]),
                months=frozenset(entry["months"]) if entry["months"] else None,
                min_sessions=entry["min_sessions"],
                max_sessions=entry["max_sessions"],
            )
            for entry in row.means
        ),
    )


def end_of(row: PlanBlock) -> date:
    """The Monday after its last week."""
    end = row.starts_on + row.weeks * WEEK
    return min(end, row.ended_on) if row.ended_on is not None else end


def frame_of(row: PlanBlock, profile: planning.Profile) -> planning.SeasonFrame:
    block = planning.TrainingBlock(row.sport, planning.Focus(row.focus), row.weeks, row.starts_on, row.hours)
    return planning.build_block(block, profile, rules())


class PlanBlocks:
    def __init__(self, db: Session, user_id: int, today: date, now: datetime):
        self.db = db
        self.user_id = user_id
        self.today = today
        self.now = now
        self.this_week = monday(today)

    # --- Which one counts -----------------------------------------------------

    def rows(self) -> list[PlanBlock]:
        query = select(PlanBlock).where(PlanBlock.user_id == self.user_id)
        return list(self.db.scalars(query.order_by(PlanBlock.starts_on)))

    def covering(self, start: date) -> PlanBlock | None:
        """The block the week from `start` belongs to."""
        return next((row for row in reversed(self.rows()) if row.starts_on <= start < end_of(row)), None)

    def current(self) -> PlanBlock | None:
        """The running one, else the one that begins next."""
        ahead = (row for row in self.rows() if row.starts_on > self.this_week)
        return self.covering(self.this_week) or next(ahead, None)

    def following(self) -> PlanBlock | None:
        """The one that is there already for the time after the running one."""
        running = self.current()
        return next((row for row in self.rows() if running is not None and row.starts_on > running.starts_on), None)

    def _renewable(self, start: date) -> PlanBlock | None:
        last = next(reversed(self.rows()), None)
        if last is not None and last.renews and last.ended_on is None and end_of(last) <= start:
            return last
        return None

    def goes_on(self, start: date) -> bool:
        """The week from `start` lies after a block that is followed by the next."""
        return self._renewable(start) is not None

    # --- Starting and ending --------------------------------------------------

    def start(self, data: FocusWrite) -> PlanBlock:
        book = rules()
        if data.sport not in book["blocks"]["formats"]:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "goal_unknown", "Unknown sport")
        if data.weeks is not None and data.weeks not in book["blocks"]["weeks"]:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "block_weeks_unknown", "Not one of the lengths")
        weeks = data.weeks or book["blocks"]["renew_weeks"]
        start = self.this_week + (WEEK if data.start == "next_week" else timedelta())
        running = self.covering(start)
        if (
            running is not None
            and (running.sport, running.focus) == (data.sport, data.focus)
            and running.starts_on + weeks * WEEK > start
        ):
            # Only its length is another one: it goes on where it is
            for row in self.rows():
                if row.starts_on > running.starts_on:
                    self.db.delete(row)
            running.weeks, running.renews, running.ended_on = weeks, data.weeks is None, None
            self.db.flush()
            return running
        self.stop(start)
        return self._add(data.sport, data.focus, weeks, data.weeks is None, start)

    def come_back(self) -> None:
        """After a break: the weeks for coming back take the place of the running ones, from this week on."""
        running = self.covering(self.this_week)
        if running is None:
            return
        sport, renews = running.sport, running.renews
        self.stop(self.this_week)
        back = planning.Focus.RETURN.value
        self._add(sport, back, rules()["focus"][back]["suggested"], renews, self.this_week)

    def stop(self, start: date) -> None:
        """From this Monday on nothing counts any more."""
        for row in self.rows():
            if row.starts_on >= start:
                self.db.delete(row)
            elif end_of(row) > start or (row.renews and row.ended_on is None):
                row.ended_on = min(start, end_of(row))
        self.db.flush()

    def _add(
        self,
        sport: str,
        focus: str,
        weeks: int,
        renews: bool,
        start: date,
        hours: float | None = None,
        why: planning.FocusSuggestion | None = None,
    ) -> PlanBlock:
        row = PlanBlock(
            user_id=self.user_id,
            sport=sport,
            focus=focus,
            weeks=weeks,
            renews=renews,
            hours=hours,
            starts_on=start,
            reason=why.reason if why is not None else None,
            numbers=why.numbers if why is not None else {},
            created_at=self.now,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def renew(self, start: date, profile: TrainingProfile) -> PlanBlock | None:
        """The next block of a plan until further notice, from the week that is due."""
        last = self._renewable(start)
        if last is None:
            return None
        weeks = rules()["blocks"]["renew_weeks"]
        usual = last.hours or profile.hours_now
        if last.focus == planning.Focus.MAINTAIN:
            return self._add(last.sport, last.focus, weeks, True, start, last.hours)
        found = self._suggest(start, profile)
        hours = usual
        if found.focus not in (planning.Focus.MAINTAIN, planning.Focus.RETURN):
            # On from where the last one arrived, but not from more than was really done
            level = [week.minutes for week in frame_of(last, to_profile(profile)).weeks if not week.recovery][-1] / 60
            done = self._week_hours(start)[-USUAL_WEEKS:]
            hours = max(1.0, round(min(level, max(done)) if done else level, 1))
        return self._add(last.sport, found.focus.value, weeks, True, start, hours, found)

    # --- What the last weeks looked like --------------------------------------

    def _full_weeks(self, start: date, number: int) -> list[date]:
        """The Mondays of the last weeks before `start` that are over; today's counts from its Sunday on."""
        last = self.this_week if self.today.weekday() == 6 else self.this_week - WEEK
        last = min(last, start - WEEK)
        return [last - n * WEEK for n in reversed(range(number))]

    def _week_hours(self, start: date) -> list[float]:
        """Endurance hours of the last weeks, newest last; empty when nothing was ever imported."""
        weeks = self._full_weeks(start, rules()["suggestion"]["look_back_weeks"])
        if self.db.scalar(select(Activity.id).where(Activity.user_id == self.user_id).limit(1)) is None:
            return []
        hours: dict[date, float] = defaultdict(float)
        found = self.db.execute(
            select(Activity.day, Activity.seconds).where(
                Activity.user_id == self.user_id,
                Activity.group.in_(ENDURANCE),
                Activity.day >= weeks[0],
                Activity.day < weeks[-1] + WEEK,
            )
        )
        for day, seconds in found:
            hours[monday(day)] += seconds / 3600
        return [hours[week] for week in weeks]

    def _hard_share(self, start: date) -> float | None:
        """The share of the time above the first threshold: above Garmin's zone 2, as the targets have it."""
        weeks = self._full_weeks(start, rules()["suggestion"]["look_back_weeks"])
        found = self.db.scalars(
            select(Activity).where(
                Activity.user_id == self.user_id,
                Activity.group.in_(ENDURANCE),
                Activity.day >= weeks[0],
                Activity.day < weeks[-1] + WEEK,
            )
        ).all()
        zones = [activity.zones for activity in found if activity.zones and sum(activity.zones)]
        known = sum(map(sum, zones))
        if not known or known < KNOWN_SHARE * sum(activity.seconds for activity in found):
            return None
        return sum(sum(values[2:]) for values in zones) / known

    def hours_lately(self) -> float | None:
        hours = self._week_hours(self.this_week + WEEK)[-USUAL_WEEKS:]
        return round(sum(hours) / len(hours), 1) if hours else None

    # --- What comes next ------------------------------------------------------

    def _last(self, start: date) -> PlanBlock | None:
        """The block before `start`, if it is not long over and most of it was there."""
        last = next((row for row in reversed(self.rows()) if row.starts_on < start), None)
        if last is None:
            return None
        end = min(end_of(last), start)
        ran = (end - last.starts_on) // WEEK
        return last if ran * 2 >= last.weeks and (start - end).days <= LAST_BLOCK_DAYS else None

    def _suggest(self, start: date, profile: TrainingProfile | None) -> planning.FocusSuggestion:
        book = rules()
        last = self._last(start)
        goal = self.db.scalar(select(SeasonGoal).where(SeasonGoal.user_id == self.user_id, SeasonGoal.day < self.today))
        hours = self._week_hours(start)
        usual = (last.hours if last is not None else None) or (profile.hours_now if profile is not None else None)
        return planning.suggest_focus(
            planning.Lately(
                today=self.today,
                usual_hours=usual or max(sum(hours) / len(hours) if hours else 0, 1.0),
                week_hours=tuple(hours),
                hard_share=self._hard_share(start),
                race_day=goal.day if goal is not None else None,
                race_minutes=book.side_race(goal.sport, goal.format).minutes if goal is not None else 0,
                last_focus=planning.Focus(last.focus) if last is not None else None,
            ),
            book,
        )

    def _sport(self, profile: TrainingProfile | None) -> str:
        """Of the last plan; without one what was trained most, and all three together are a triathlon.

        Only what the person wants to train with counts: who swims now and then but left it out
        is not on the way to a triathlon.
        """
        last = next(reversed(self.rows()), None)
        if last is not None:
            return last.sport
        goal = self.db.scalar(select(SeasonGoal).where(SeasonGoal.user_id == self.user_id))
        if goal is not None:
            return goal.sport
        wanted = [GROUP_OF[means.modality] for means in to_profile(profile).means] if profile is not None else []
        # In the order of preference
        groups = [group for group in dict.fromkeys(wanted) if group in ENDURANCE] or [RUN, BIKE, SWIM]
        seconds: dict[str, int] = defaultdict(int)
        found = self.db.execute(
            select(Activity.group, Activity.seconds).where(
                Activity.user_id == self.user_id,
                Activity.group.in_(groups),
                Activity.day >= self.this_week - rules()["suggestion"]["look_back_weeks"] * WEEK,
            )
        )
        for group, value in found:
            seconds[group] += value
        if len(seconds) == len(ENDURANCE):
            return "triathlon"
        return _SPORT_OF[max(groups, key=lambda group: seconds[group])]

    def suggestion(self, profile: TrainingProfile | None) -> FocusSuggestion:
        """For the week after the running block if that ends with this one, else for this week."""
        running = self.covering(self.this_week)
        start = self.this_week + WEEK if running is not None else self.this_week
        found = self._suggest(start, profile)
        return FocusSuggestion(
            sport=self._sport(profile),
            focus=found.focus.value,
            weeks=found.weeks,
            reason=found.reason,
            numbers=found.numbers,
            start=start,
        )

    def read(self, row: PlanBlock | None) -> FocusRead | None:
        if row is None:
            return None
        return FocusRead(
            sport=row.sport,
            focus=row.focus,
            weeks=row.weeks,
            renews=row.renews,
            start=row.starts_on,
            end=end_of(row) - timedelta(days=1),
            reason=row.reason,
            numbers=row.numbers,
        )

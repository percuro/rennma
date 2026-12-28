"""The balance of a day: in the morning how the person is and what that means for training, in the
evening what became of the day and what tomorrow brings.

It only puts together what others work out: the form of the day (recovery_service.py), the sessions
(adaptation.py), illness and injury (health_service.py), the challenge (challenge_service.py), and the
rules themselves (planning). Reading it changes nothing.

The person's own impression comes first, and until it is given or skipped the numbers of the night are
not sent along: whoever has seen a bad score feels worse (rule "impression_first").
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta
from functools import cached_property
from statistics import fmean

from sqlalchemy import select

from app.models.activity import Activity
from app.models.daily import DailyValues
from app.models.garmin import GarminLink
from app.schemas.activities import ActivityRow
from app.schemas.balance import (
    AdviceRead,
    Amount,
    AskRead,
    BalanceRead,
    BedtimeRead,
    ChallengeRead,
    EveningRead,
    HealthNow,
    MorningRead,
    NightRead,
    SessionAdvice,
    SportNow,
)
from app.schemas.plan import RuleRead
from app.services import planning, rule_texts
from app.services.adaptation import AdaptationService
from app.services.challenge_service import ChallengeService
from app.services.effort import modality_of, most_done, trained
from app.services.garmin_sync import NIGHT_LATELY
from app.services.history_service import monday
from app.services.plan_blocks import GROUP_OF, rules
from app.services.plan_service import PlanService
from app.services.planning import Allowed, Modality
from app.services.recovery_service import RecoveryService

# From this hour on the day is looked back on
EVENING_HOUR = 18


def _clock(minutes: float) -> str:
    return f"{int(minutes) // 60 % 24:02d}:{int(minutes) % 60:02d}"


@dataclass(frozen=True)
class InShort:
    """What another app shows of it (overview_service.py)."""

    asks_feeling: bool
    advice: AdviceRead | None = None
    session: str | None = None
    challenge: ChallengeRead | None = None


class BalanceService:
    def __init__(self, plan: PlanService, recovery: RecoveryService, hour: int, lang: str):
        self.db = plan.db
        self.user_id = plan.user_id
        self.today = plan.today
        self.hour = hour
        self.lang = lang
        self.plan = plan
        self.recovery = recovery
        self.health = plan.health
        self.adaptation = AdaptationService(plan, recovery, lang)
        self.challenges = ChallengeService(self.db, self.user_id, self.today, plan.now, lang)

    def _why(self, keys: Iterable[str]) -> list[RuleRead]:
        return [RuleRead(**rule_texts.explain(rules(), key, self.lang)) for key in dict.fromkeys(keys)]

    @cached_property
    def _row(self) -> DailyValues | None:
        return self.recovery.days.get(self.today)

    @cached_property
    def _activities(self) -> list[Activity]:
        return self.plan.activities(self.today, self.today)

    @property
    def gentle(self) -> bool:
        """A day on which nothing asks for more movement."""
        return self.recovery.level() in ("easy", "rest") or bool(self.health.limits_on(self.today))

    # --- Morning --------------------------------------------------------------

    def _night(self) -> NightRead | None:
        row, night, hrv = self._row, self.recovery.night, self.recovery.hrv
        if row is None or (row.sleep_seconds is None and row.hrv is None and row.resting_heart_rate is None):
            return None
        hrv_nights, pulse_nights = self.recovery.hrv_nights, self.recovery.pulse_nights
        low = hrv.week_mean is not None and hrv.low is not None and hrv.week_mean < hrv.low
        cycle = None
        if (low and hrv_nights.doubtful) or (night.pulse_high and pulse_nights.doubtful):
            cycle = "doubtful"
        elif hrv_nights.by_half or pulse_nights.by_half:
            cycle = "by_half"
        return NightRead(
            sleep_seconds=row.sleep_seconds,
            sleep_score=row.sleep_score,
            usual_sleep=round(night.usual_sleep) if night.usual_sleep is not None else None,
            sleep_short=night.short,
            hrv=row.hrv,
            hrv_week=hrv.week_mean,
            hrv_low=hrv.low,
            hrv_high=hrv.high,
            resting_heart_rate=row.resting_heart_rate,
            usual_heart_rate=round(night.usual_pulse) if night.usual_pulse is not None else None,
            heart_rate_high=night.pulse_high,
            battery=row.battery_high,
            cycle=cycle,
        )

    def _night_can_come(self) -> bool:
        """Garmin is connected and gave a night lately. In the evening nobody waits for the last one."""
        if self.hour >= EVENING_HOUR:
            return False
        lately = (row for day, row in self.recovery.days.items() if self.today - NIGHT_LATELY <= day < self.today)
        if not any(row.sleep_seconds is not None for row in lately):
            return False
        link = self.db.scalar(select(GarminLink).where(GarminLink.user_id == self.user_id))
        return link is not None and not link.refused and link.expires_on >= self.today

    def advice(self) -> AdviceRead:
        """For a day without a plan. Only what was done before today counts: it stays the same all day."""
        means = self.plan.means()
        first = self.today - timedelta(days=rules()["advice"]["history_days"])
        past = trained(self.db, self.user_id, first, self.today - timedelta(days=1), means)
        found = planning.advise(
            self.today,
            self.recovery.known,
            past,
            means or most_done(past),
            self.plan.thresholds()[0],
            rules(),
            self.health.sports_on(self.today),
        )
        minutes, effort = found.minutes or (None, None), found.effort or (None, None)
        return AdviceRead(
            level=found.level.value,
            minutes_from=minutes[0],
            minutes_to=minutes[1],
            modality=found.modality.value if found.modality is not None else None,
            group=GROUP_OF[found.modality] if found.modality is not None else None,
            heart_rate_from=found.pulse_from,
            heart_rate_to=found.pulse_to,
            effort_from=effort[0],
            effort_to=effort[1],
            sports=[modality.value for modality in found.sports],
            notes=list(found.notes),
            why=self._why(found.why),
        )

    @cached_property
    def has_plan(self) -> bool:
        return self.plan.has_week(monday(self.today))

    @cached_property
    def _sessions(self) -> list[SessionAdvice]:
        return self.adaptation.sessions_today() if self.has_plan else []

    @property
    def _asks_feeling(self) -> bool:
        """Whoever is ill has said how they are."""
        row = self._row
        return not self.recovery.known.ill and (row is None or (row.feeling is None and not row.feeling_skipped))

    def _morning(self) -> MorningRead:
        row, readiness, asks = self._row, self.recovery.readiness, self._asks_feeling
        night = self._night()
        why = [rules()["today"]["rule"], "impression_first", rules()["night"]["rule"], "shown_only"]
        if self.health.cycle:
            why += [rules()["cycle"]["rule"], rules()["cycle"]["form_rule"]]
        return MorningRead(
            asks_feeling=asks,
            feeling=row.feeling if row is not None else None,
            waiting=night is None and self._night_can_come(),
            night=None if asks else night,
            readiness=readiness,
            has_plan=self.has_plan,
            sessions=self._sessions,
            later=self.adaptation.sessions_later() if self.has_plan else [],
            advice=self.advice() if not self.has_plan else None,
            why=self._why(why),
        )

    # --- Evening --------------------------------------------------------------

    def _amount(self, name: str) -> Amount:
        """Today's value against the mean of the last four weeks, today left out."""
        since = self.today - timedelta(days=rules()["today"]["hrv_baseline_days"])
        past = [getattr(row, name) for day, row in self.recovery.days.items() if since <= day < self.today]
        known = [value for value in past if value is not None]
        enough = len(known) >= rules()["challenges"]["min_days"]
        return Amount(
            value=getattr(self._row, name) if self._row is not None else None,
            usual=round(fmean(known)) if enough else None,
        )

    def _bedtime(self) -> tuple[BedtimeRead | None, bool]:
        """When to go to bed for tomorrow, and whether today's training ended late."""
        since = self.today - timedelta(days=rules()["today"]["hrv_baseline_days"])
        rows = [row for day, row in self.recovery.days.items() if day >= since and not self.health.sick(day)]
        nights = [planning.SleepTimes(r.sleep_start, r.sleep_end) for r in rows if r.sleep_start and r.sleep_end]
        sleeps = [row.sleep_seconds for row in rows if row.sleep_seconds]
        found = planning.bedtime(nights, sleeps, self.today + timedelta(days=1), rules())
        usual = planning.usual_start(nights, rules())
        ended = max((a.started_local + timedelta(seconds=a.seconds) for a in self._activities), default=None)
        late = ended is not None and planning.trained_late(ended, self.today, usual, rules())
        if found is None:
            return None, late
        return BedtimeRead(at=_clock(found.at), wake=_clock(found.wake), sleep_minutes=found.sleep_minutes), late

    def _evening(self) -> EveningRead:
        row, tomorrow = self._row, self.today + timedelta(days=1)
        planned = [s.session for s in self._sessions if s.session.state != "skipped"]
        coming = [found for found, _ in self.plan.sessions(tomorrow, tomorrow)]
        bedtime, late = self._bedtime()
        why = ["shown_only", rules()["exertion"]["rule"]]
        if bedtime is not None:
            why.append(rules()["evening"]["bedtime_rule"])
        if late:
            why.append(rules()["evening"]["rule"])
        return EveningRead(
            activities=[ActivityRow.model_validate(activity) for activity in self._activities],
            minutes_done=round(sum(activity.seconds for activity in self._activities) / 60),
            minutes_planned=sum(session.minutes for session in planned) if self.has_plan else None,
            steps=self._amount("steps"),
            floors=self._amount("floors"),
            stress=self._amount("stress"),
            battery_last=row.battery_last if row is not None else None,
            battery_charged=row.battery_charged if row is not None else None,
            battery_drained=row.battery_drained if row is not None else None,
            tomorrow_planned=self.plan.has_week(monday(tomorrow)),
            tomorrow=[self.plan.session_row(found, {}) for found in coming],
            bedtime=bedtime,
            late=late,
            why=self._why(why),
        )

    # --- What is asked, and what holds ----------------------------------------

    def _ask(self) -> AskRead | None:
        """One question at a time; that an illness is over matters most."""
        if (entry := self.health.ask_illness()) is not None:
            return AskRead(kind="still_ill", entry_id=entry)
        if (found := self.health.ask_block()) is not None:
            return AskRead(kind="block_sport", entry_id=found[0], modality=found[1].value)
        means = self.health.sports()
        done = [modality_of(a.type_key, a.group, means) for a in self._activities]
        if (found := self.health.ask_pain(done)) is not None:
            return AskRead(kind="pain", entry_id=found[0], modality=found[1].value)
        if (entry := self.health.ask_injury()) is not None:
            return AskRead(kind="injury_changed", entry_id=entry)
        if self.has_plan and (entry := self.health.ask_replan()) is not None:
            return AskRead(kind="replan", entry_id=entry)
        open_still = next((a for a in self._activities if a.exertion is None), None)
        if open_still is not None:
            return AskRead(kind="exertion", activity=ActivityRow.model_validate(open_still))
        return None

    def _health(self) -> HealthNow:
        ill, running = self.health.illness_on(self.today), [e for e in self.health.read().entries if e.running]
        limits = self.health.limits_on(self.today)
        return HealthNow(
            ill=ill.severity.value if ill.ill and ill.severity is not None else None,
            ill_days=ill.days,
            easy_until=ill.easy_until,
            sports=[
                SportNow(
                    modality=modality.value,
                    level="no" if found.level is Allowed.NO else "easy",
                    returning=found.returning,
                    short=found.short,
                    until=found.until,
                )
                for modality, found in limits.items()
            ],
            body_parts=list(dict.fromkeys(entry.body_part for entry in running if entry.body_part)),
            running=running,
            see_doctor=self.health.see_doctor(),
            cycle=self.health.cycle,
            next_vacation=self.health.next_vacation(),
        )

    def read(self) -> BalanceRead:
        evening = self.hour >= EVENING_HOUR
        return BalanceRead(
            today=self.today,
            part="evening" if evening else "morning",
            ask=self._ask(),
            health=self._health(),
            morning=self._morning(),
            evening=self._evening() if evening else None,
            challenge=self.challenges.today_read(self.recovery.days, self.gentle, evening),
        )

    def in_short(self) -> InShort:
        evening = self.hour >= EVENING_HOUR
        chosen = self.challenges.today_read(self.recovery.days, self.gentle, evening).chosen
        if self._asks_feeling and not evening:
            return InShort(asks_feeling=True, challenge=chosen)
        # Only what is still to be decided: a session that was changed already stands there as it is now
        suggested = {advice.action for advice in self._sessions if advice.options and advice.action != "keep"}
        session = "easier" if suggested & {"easier", "replace"} else "rest" if suggested else None
        return InShort(
            asks_feeling=False,
            advice=self.advice() if not self.has_plan else None,
            session=session,
            challenge=chosen,
        )

    # --- Answers --------------------------------------------------------------

    def choose_challenge(self, key: str | None) -> None:
        self.challenges.choose(key, self.recovery.days, self.gentle)

    def say_pain(self, entry_id: int, modality: str, pain: str) -> None:
        self.health.set_pain(entry_id, Modality(modality), pain)
        # Clear pain on the way back starts it once more, for the weeks ahead too
        self.plan.follow_health()

    def block(self, entry_id: int, modality: str, block: bool) -> None:
        self.health.block(entry_id, Modality(modality), block)
        self.plan.follow_health()

    def replan(self, entry_id: int, replan: bool) -> None:
        """After a long illness: the plan anew from what was really trained, or left as it is."""
        if replan:
            self.plan.make_anew()
        self.health.replanned(entry_id)

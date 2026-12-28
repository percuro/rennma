"""Brings the activities and the values of the days from Garmin here, in the background.

Every sync reads the last RECENT_DAYS days as a whole: what is new or changed is taken over, and
what Garmin no longer names is removed once a second sync misses it too (one odd answer must not
delete anything). After that comes everything older, page by page from the newest to the oldest.
How far that got is stored with every page, as a day, so an interrupted import goes on where it
stopped; the day itself is read again, which changes nothing.

A person may replace or remove their key, or delete their account, while Garmin answers. Each
write therefore starts by claiming the connection with the key it was asked with; if that is
gone, the answer is thrown away.
"""

import asyncio
import logging
import time as ticking
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.daily import DailyValues
from app.models.garmin import GarminLink
from app.models.user import User
from app.services import day_settings, garmin_activities, garmin_days, secret_box
from app.services.background import ThreadRuns
from app.services.garmin_client import (
    GarminClient,
    GarminError,
    KeyRefused,
    KeyUnreadable,
    Limited,
    Unavailable,
    UnexpectedAnswer,
)

logger = logging.getLogger(__name__)

INTERVAL = timedelta(hours=2)
# In the morning the balance waits for the night: until it is there, at the latest until the person's
# own time (day_settings), Garmin is asked this often
MORNING_INTERVAL = timedelta(minutes=15)
# Who had no night in so many days does not wear the watch in bed: nothing to wait for
NIGHT_LATELY = timedelta(days=7)
RECENT_DAYS = 14
PAGE = 100
# Sleep, HRV and the rest: what the person's own normal range is made from. Nights are asked for in
# pieces of a week, the longest range that was tried (docs/garmin.md)
DAYS_BACK = 28
DAYS_PIECE = 7
# So that one person's first import does not keep everyone else waiting
PAGES_PER_RUN = 20
# Garmin not reachable, or an answer nobody can read
RETRY_AFTER = timedelta(minutes=10)
# Asked too often and Garmin does not say for how long
LIMITED_FOR = timedelta(minutes=30)
# How often the loop looks whether something is due
TICK_SECONDS = 2


class Gone(Exception):
    """The key was replaced or removed while Garmin answered."""


@dataclass(frozen=True)
class Job:
    """What a run needs to know about a connection; the row itself is not held while Garmin is asked."""

    link_id: int
    user_id: int
    secret: str


def is_due(link: GarminLink, now: datetime, today: date, interval: timedelta = INTERVAL) -> bool:
    if link.refused or link.expires_on < today:
        return False
    if link.not_before is not None and now < link.not_before:
        # The person may ask again earlier, but not when Garmin wants to be left alone
        return link.asked and link.last_error != Limited.code
    # Runs follow one another in one thread, so an attempt that is unfinished now was cut off
    if link.asked or link.unfinished or link.last_attempt_at is None or not link.backfill_done:
        return True
    return now - link.last_attempt_at >= interval


def waiting_for_the_night(db: Session, today: date) -> set[int]:
    """The people whose watch gave a night lately, but not the one that ended today."""
    nights = select(DailyValues.user_id).where(DailyValues.sleep_seconds.is_not(None))
    lately = nights.where(DailyValues.day >= today - NIGHT_LATELY, DailyValues.day < today)
    return set(db.scalars(lately)) - set(db.scalars(nights.where(DailyValues.day == today)))


class GarminSync:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        now: Callable[[], datetime],
        today: Callable[[], date],
        time_of_day: Callable[[], time],
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = ticking.sleep,
    ):
        self._session_factory = session_factory
        self._now = now
        self._today = today
        self._time_of_day = time_of_day
        self._transport = transport
        self._sleep = sleep

    def run_due(self) -> int:
        """Sync every connection whose time has come; returns how many."""
        now, today = self._now(), self._today()
        with self._session_factory() as db:
            links = db.scalars(select(GarminLink).join(User, User.id == GarminLink.user_id).where(User.is_active))
            waiting = self._waiting(db, today)
            jobs = [
                Job(link.id, link.user_id, link.secret)
                for link in links
                if is_due(link, now, today, MORNING_INTERVAL if link.user_id in waiting else INTERVAL)
            ]
        for job in jobs:
            self._run(job)
        return len(jobs)

    def _waiting(self, db: Session, today: date) -> set[int]:
        """Whose morning it is now, without its night."""
        at = self._time_of_day()
        if not day_settings.MORNING_FROM <= at < day_settings.MORNING_RANGE[1]:
            return set()
        latest = day_settings.latest_mornings(db)
        waiting = waiting_for_the_night(db, today)
        return {user_id for user_id in waiting if at < latest.get(user_id, day_settings.MORNING_LATEST)}

    def _run(self, job: Job) -> None:
        try:
            self._sync(job)
        except Gone:
            logger.info("Garmin connection %s changed during its sync", job.link_id)
        except KeyRefused as exc:
            self._failed(job, exc.code, refused=True, token=None, token_expires_at=None)
        except Limited as exc:
            wait = max(timedelta(seconds=exc.retry_after or 0), LIMITED_FOR)
            self._failed(job, exc.code, not_before=self._now() + wait)
        except GarminError as exc:
            logger.warning("Garmin connection %s: %s (%s)", job.link_id, exc.code, exc)
            self._failed(job, exc.code, not_before=self._now() + RETRY_AFTER)
        except Exception:
            logger.exception("Garmin connection %s: the sync failed", job.link_id)
            self._failed(job, GarminError.code, not_before=self._now() + RETRY_AFTER)

    def _sync(self, job: Job) -> None:
        with self._session_factory() as db:
            link = db.get(GarminLink, job.link_id)
            if link is None:
                raise Gone
            key = secret_box.unseal(link.secret)
            token = secret_box.unseal(link.token) if link.token else None
            expires, before, done = link.token_expires_at, link.backfill_before, link.backfill_done
            days_until = link.days_until
            self._claim(db, job, last_attempt_at=self._now(), last_error=None)
            db.commit()
        if key is None:
            raise KeyUnreadable("the stored key cannot be read")
        with GarminClient(key, token, expires, transport=self._transport, sleep=self._sleep) as client:
            try:
                first = self._recent(job, client)
                if not done:
                    self._older(job, client, before or first)
                self._days(job, client, days_until)
            finally:
                self._keep_token(job, client, token)
        with self._session_factory() as db:
            self._claim(db, job, last_sync_at=self._now(), last_error=None, not_before=None)
            db.commit()

    def _recent(self, job: Job, client: GarminClient) -> date:
        """The last days as Garmin has them now; returns the first of them."""
        today = self._today()
        # A day more: elsewhere it may already be tomorrow
        first, last = today - timedelta(days=RECENT_DAYS), today + timedelta(days=1)
        found: list[dict] = []
        while True:
            page = client.activities(start=len(found), limit=PAGE, first_day=first, last_day=last)
            found += page
            if len(page) < PAGE:
                break
        rows = [row for entry in found if (row := garmin_activities.read(entry))]
        named = {row["garmin_id"] for row in rows}
        with self._session_factory() as db:
            self._claim(db, job)
            self._store(db, job, rows)
            # Not the first day: Garmin may cut it at another midnight
            here = db.scalars(select(Activity).where(Activity.user_id == job.user_id, Activity.day > first))
            for activity in here:
                if activity.garmin_id in named:
                    continue
                if activity.missing_since is None:
                    activity.missing_since = self._now()
                else:
                    db.delete(activity)
            db.commit()
        return first

    def _days(self, job: Job, client: GarminClient, until: date | None) -> None:
        """How the nights and days were: four weeks at first, then the last week again each time,
        because a watch may send its night late. An endpoint that does not answer as expected
        is left out: Garmin just gave the activities, so the way there and the key are fine."""
        today = self._today()
        oldest = today - timedelta(days=DAYS_BACK)
        first = oldest if until is None else max(oldest, min(until, today) - timedelta(days=DAYS_PIECE))
        found: dict[date, dict] = {}
        complete = True
        for ask, read, piece in (
            (client.summaries, garmin_days.summaries, DAYS_BACK),
            (client.sleep, garmin_days.sleep, DAYS_PIECE),
            (client.hrv, garmin_days.hrv, DAYS_PIECE),
        ):
            try:
                start = first
                while start <= today:
                    end = min(start + timedelta(days=piece), today)
                    for day, values in read(ask(start, end)).items():
                        found.setdefault(day, {}).update(values)
                    start = end + timedelta(days=1)
            except (UnexpectedAnswer, Unavailable) as exc:
                complete = False
                logger.warning("Garmin connection %s: no %s (%s)", job.link_id, ask.__name__, exc)
        zones = {}
        if until != today:
            try:
                zones = {"heart_zones": garmin_days.heart_zones(client.heart_zones())}
            except (UnexpectedAnswer, Unavailable) as exc:
                logger.warning("Garmin connection %s: no heart rate zones (%s)", job.link_id, exc)
        with self._session_factory() as db:
            self._claim(db, job, **({"days_until": today} if complete else {}), **zones)
            here = {
                row.day: row
                for row in db.scalars(
                    select(DailyValues).where(DailyValues.user_id == job.user_id, DailyValues.day >= first)
                )
            }
            for day, values in found.items():
                row = here.get(day)
                if row is None:
                    if day < first or not any(values.values()):
                        continue
                    row = DailyValues(user_id=job.user_id, day=day)
                    db.add(row)
                for column, value in values.items():
                    setattr(row, column, value)
            db.commit()

    def _older(self, job: Job, client: GarminClient, before: date) -> None:
        """Everything up to the day `before`, at most PAGES_PER_RUN pages of it."""
        start = 0
        for _ in range(PAGES_PER_RUN):
            page = client.activities(start=start, limit=PAGE, last_day=before)
            rows = [row for entry in page if (row := garmin_activities.read(entry))]
            done = len(page) < PAGE
            if not rows and not done:
                raise UnexpectedAnswer("a page without a single readable activity")
            oldest = min((row["day"] for row in rows), default=before)
            # A whole page of one day: go on inside that day, or the same page would come forever
            start = start + PAGE if oldest >= before else 0
            before = min(oldest, before)
            with self._session_factory() as db:
                self._claim(db, job, backfill_before=before, backfill_done=done)
                self._store(db, job, rows)
                db.commit()
            if done:
                return

    def _store(self, db: Session, job: Job, rows: list[dict]) -> None:
        numbers = [row["garmin_id"] for row in rows]
        here = {
            activity.garmin_id: activity
            for activity in db.scalars(
                select(Activity).where(Activity.user_id == job.user_id, Activity.garmin_id.in_(numbers))
            )
        }
        for row in rows:
            activity = here.get(row["garmin_id"])
            if activity is None:
                activity = here[row["garmin_id"]] = Activity(user_id=job.user_id)
                db.add(activity)
            for column, value in row.items():
                setattr(activity, column, value)
            activity.missing_since = None

    def _claim(self, db: Session, job: Job, **values: object) -> None:
        """Write to the connection only if it still has the key of this run. This is the first
        statement of its transaction, so nobody can change or remove the connection until the end."""
        changed = db.execute(
            update(GarminLink)
            .where(GarminLink.id == job.link_id, GarminLink.secret == job.secret)
            .values(values or {"id": GarminLink.id})
            .execution_options(synchronize_session=False)
        )
        if changed.rowcount != 1:
            db.rollback()
            raise Gone

    def _keep_token(self, job: Job, client: GarminClient, before: str | None) -> None:
        if client.token is None or client.token == before:
            return
        with self._session_factory() as db, suppress(Gone):
            self._claim(db, job, token=secret_box.seal(client.token), token_expires_at=client.token_expires_at)
            db.commit()

    def _failed(self, job: Job, code: str, **values: object) -> None:
        with self._session_factory() as db, suppress(Gone):
            self._claim(db, job, last_error=code, **values)
            db.commit()


async def sync_loop(runs: ThreadRuns, *works: Callable[[], object]) -> None:
    """Runs one work after the other until it is cancelled (app.web): the Garmin sync, then what
    builds on it. A run that fails must not end the loop."""
    while True:
        for work in works:
            try:
                await runs.run(work)
            except Exception:
                logger.exception("A background run failed")
        await asyncio.sleep(TICK_SECONDS)

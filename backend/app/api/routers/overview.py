"""The person's training for other apps, with a key or a session. Stable: see app/api/contract.py."""

from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import Clock, get_clock, get_today
from app.api.routers.plan import get_service as get_plan
from app.api.routers.recovery import get_service as get_recovery
from app.db.database import get_db
from app.models.user import User
from app.schemas.overview import OverviewDays, OverviewToday, OverviewWorkouts
from app.services.balance_service import BalanceService
from app.services.mail_texts import pick_locale
from app.services.overview_service import OverviewService, check_day, check_range
from app.services.plan_service import PlanService
from app.services.recovery_service import RecoveryService

router = APIRouter()


def get_service(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    plan: PlanService = Depends(get_plan),
    recovery: RecoveryService = Depends(get_recovery),
    clock: Clock = Depends(get_clock),
) -> OverviewService:
    # Another app shows it: its language counts, not the one chosen here
    balance = BalanceService(plan, recovery, clock.hour(), pick_locale(request=request))
    return OverviewService(db, user, plan, recovery, balance)


@router.get("/today", response_model=OverviewToday)
def read_today(
    day: date | None = Query(default=None, alias="date", description="Today by default; tomorrow at the latest"),
    service: OverviewService = Depends(get_service),
    today: date = Depends(get_today),
):
    """What is planned and done on a day, its week, the 28 days up to it, the goal and the balance of the day."""
    return service.day(check_day(day, today))


@router.get("/days", response_model=OverviewDays)
def read_days(
    start: date | None = Query(default=None, alias="from", description="Monday of this week by default"),
    end: date | None = Query(default=None, alias="to", description="Included; six days after `from` by default"),
    service: OverviewService = Depends(get_service),
    today: date = Depends(get_today),
):
    """What is planned and done on every day of a range of at most 62 days."""
    start, end = check_range(start, end, today)
    return service.days(start, end, today)


@router.get("/workouts", response_model=OverviewWorkouts)
def read_workouts(
    since: date | None = Query(default=None, description="Only from this day on; everything by default"),
    service: OverviewService = Depends(get_service),
    today: date = Depends(get_today),
):
    """All activities in a few numbers each, the oldest first, in one answer."""
    return service.workouts(since, today)

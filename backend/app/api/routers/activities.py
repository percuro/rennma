"""What the person trained: today's page, the history and single activities. Only ever their own."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.activities import ActivityPage, ActivityRead, ExertionWrite, HistoryRead, Span, TodayRead
from app.services.history_service import HistoryService

router = APIRouter()


def get_service(user: User = Depends(require_user), db: Session = Depends(get_db)) -> HistoryService:
    return HistoryService(db, user)


@router.get("/today", response_model=TodayRead)
def today(service: HistoryService = Depends(get_service), day: date = Depends(get_today)):
    return service.today(day)


@router.get("/history", response_model=HistoryRead)
def history(span: Span = "4w", service: HistoryService = Depends(get_service), day: date = Depends(get_today)):
    """The last 4 or 12 weeks by week, or the last 12 months by month; the running one included."""
    return service.history(span, day)


@router.get("/activities", response_model=ActivityPage)
def activities(
    before: str | None = Query(default=None, max_length=60, description="next_before of the previous page"),
    limit: int = Query(default=30, ge=1, le=100),
    service: HistoryService = Depends(get_service),
):
    return service.page(before, limit)


@router.get("/activities/{activity_id}", response_model=ActivityRead)
def activity(activity_id: int, service: HistoryService = Depends(get_service)):
    return service.get(activity_id)


@router.put("/activities/{activity_id}/exertion", response_model=ActivityRead)
def rate(activity_id: int, data: ExertionWrite, service: HistoryService = Depends(get_service)):
    """How hard it was, 0 to 10; null takes it back. From 7 on it counts as hard for the next days."""
    return service.rate(activity_id, data.exertion)

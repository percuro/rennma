"""How the person is today: their own impression, the nights, and a suggestion for the session."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.api.routers.plan import get_service as get_plan
from app.db.database import get_db
from app.models.user import User
from app.schemas.recovery import DnaRead, DnaSpan, FeelingWrite, RecoveryRead
from app.services.dna_service import DnaService
from app.services.plan_service import PlanService
from app.services.recovery_service import RecoveryService

router = APIRouter()


def get_service(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    today: date = Depends(get_today),
    plan: PlanService = Depends(get_plan),
) -> RecoveryService:
    return RecoveryService(db, user.id, today, plan)


@router.get("", response_model=RecoveryRead)
def read(service: RecoveryService = Depends(get_service)):
    """The last seven days, the form of the day and what it means for today's session. Changes nothing."""
    return service.read()


@router.get("/dna", response_model=DnaRead)
def read_dna(
    span: DnaSpan = "4w",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    today: date = Depends(get_today),
):
    """Load and recovery of every day of the last 4 or 12 weeks, side by side."""
    return DnaService(db, user.id, today).read(span)


@router.put("/feeling", response_model=RecoveryRead)
def set_feeling(data: FeelingWrite, service: RecoveryService = Depends(get_service)):
    """How one feels today; the plan stays as it is."""
    return service.set_feeling(data.feeling)

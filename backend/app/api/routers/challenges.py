"""Which challenges are offered: the ready ones, each to be switched off, and the person's own."""

from datetime import UTC

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import Clock, get_clock
from app.db.database import get_db
from app.models.user import User
from app.schemas.balance import ChallengeOn, ChallengesRead, OwnChallengeWrite
from app.schemas.plan import Lang
from app.services.challenge_service import ChallengeService

router = APIRouter()


def get_service(
    lang: Lang = "de",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> ChallengeService:
    return ChallengeService(db, user.id, clock.today(), clock.now().astimezone(UTC).replace(tzinfo=None), lang)


@router.get("", response_model=ChallengesRead)
def read(service: ChallengeService = Depends(get_service)):
    return service.settings_read()


@router.put("/ready/{key}", response_model=ChallengesRead)
def switch(key: str, data: ChallengeOn, service: ChallengeService = Depends(get_service)):
    service.switch(key, data.on)
    return service.settings_read()


@router.post("/own", response_model=ChallengesRead, status_code=status.HTTP_201_CREATED)
def add(data: OwnChallengeWrite, service: ChallengeService = Depends(get_service)):
    service.add(data)
    return service.settings_read()


@router.delete("/own/{challenge_id}", response_model=ChallengesRead)
def remove(challenge_id: int, service: ChallengeService = Depends(get_service)):
    service.remove(challenge_id)
    return service.settings_read()

"""The person's own Garmin connection. The key is never given out again, only its last characters."""

from datetime import date

import httpx
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.garmin import GarminKeyWrite, GarminRead
from app.services.garmin_service import GarminService

router = APIRouter()


def get_transport() -> httpx.BaseTransport | None:
    """How Garmin is reached; tests put a stand-in here."""
    return None


def get_service(
    db: Session = Depends(get_db),
    today: date = Depends(get_today),
    transport: httpx.BaseTransport | None = Depends(get_transport),
) -> GarminService:
    return GarminService(db, today, transport)


@router.get("", response_model=GarminRead)
def read(user: User = Depends(require_user), service: GarminService = Depends(get_service)):
    return service.read(user)


@router.put("/key", response_model=GarminRead)
def set_key(
    data: GarminKeyWrite,
    request: Request,
    user: User = Depends(require_user),
    service: GarminService = Depends(get_service),
):
    """Garmin is asked at once whether it takes the key; the import starts a few seconds later."""
    return service.set_key(user, data, request)


@router.delete("/key", status_code=status.HTTP_204_NO_CONTENT)
def remove_key(user: User = Depends(require_user), service: GarminService = Depends(get_service)):
    """The activities that are here stay; no new ones come."""
    service.remove_key(user)


@router.post("/sync", response_model=GarminRead, status_code=status.HTTP_202_ACCEPTED)
def sync_now(user: User = Depends(require_user), service: GarminService = Depends(get_service)):
    return service.request_sync(user)

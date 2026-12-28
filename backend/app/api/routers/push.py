"""Notifications of this instance (Web Push): the person's devices and the times of their day."""

from collections.abc import Iterator
from datetime import UTC

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import Clock, get_clock
from app.db.database import get_db
from app.models.user import User
from app.schemas.push import (
    DayTimes,
    DayTimesWrite,
    PushConfigRead,
    PushDeviceRead,
    PushDeviceWrite,
    PushSubscriptionCreate,
)
from app.services.push_service import PushService, make_sender, require_push_enabled
from app.services.webpush.sender import PushSender

router = APIRouter()
enabled = [Depends(require_push_enabled)]


def get_push_sender(db: Session = Depends(get_db)) -> Iterator[PushSender]:
    """Overridden in tests with a sender on a mocked push service."""
    sender = make_sender(db)
    try:
        yield sender
    finally:
        sender.close()


def get_service(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)) -> PushService:
    return PushService(db, user, request.state.session_id)


@router.get("/config", response_model=PushConfigRead)
def config(service: PushService = Depends(get_service)):
    return service.config()


@router.get("/times", response_model=DayTimes)
def times(service: PushService = Depends(get_service)):
    return service.times()


@router.put("/times", response_model=DayTimes)
def set_times(data: DayTimesWrite, service: PushService = Depends(get_service)):
    return service.set_times(data)


@router.get("/subscriptions", response_model=list[PushDeviceRead], dependencies=enabled)
def devices(service: PushService = Depends(get_service)):
    return service.devices()


@router.post("/subscriptions", response_model=PushDeviceRead, status_code=status.HTTP_201_CREATED, dependencies=enabled)
def subscribe(
    data: PushSubscriptionCreate, request: Request, response: Response, service: PushService = Depends(get_service)
):
    device, created = service.subscribe(data, request)
    if not created:
        response.status_code = status.HTTP_200_OK
    return device


@router.put("/subscriptions/{subscription_id}", response_model=PushDeviceRead, dependencies=enabled)
def change(subscription_id: int, data: PushDeviceWrite, service: PushService = Depends(get_service)):
    return service.change(subscription_id, data.morning, data.evening)


@router.delete("/subscriptions/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=enabled)
def remove(subscription_id: int, service: PushService = Depends(get_service)):
    service.remove(subscription_id)


@router.post("/subscriptions/{subscription_id}/test", status_code=status.HTTP_204_NO_CONTENT, dependencies=enabled)
def send_test(
    subscription_id: int,
    request: Request,
    service: PushService = Depends(get_service),
    sender: PushSender = Depends(get_push_sender),
    clock: Clock = Depends(get_clock),
):
    service.send_test(subscription_id, request, sender, clock.now().astimezone(UTC).replace(tzinfo=None))

"""The training plan: goal, profile, the weeks and their sessions. Only ever one's own."""

from datetime import UTC, date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import Clock, get_clock
from app.db.database import get_db
from app.models.user import User
from app.schemas.plan import (
    GoalWrite,
    Lang,
    PlanRead,
    PlanSetup,
    ProfileWrite,
    SessionChange,
    SessionRead,
    WeekMake,
)
from app.services.plan_service import PlanService

router = APIRouter()


def get_service(
    user: User = Depends(require_user), db: Session = Depends(get_db), clock: Clock = Depends(get_clock)
) -> PlanService:
    return PlanService(db, user.id, clock.today(), clock.now().astimezone(UTC).replace(tzinfo=None))


@router.get("", response_model=PlanRead)
def read_plan(
    week: date | None = Query(default=None, description="Any day of the week; this week by default"),
    service: PlanService = Depends(get_service),
):
    """A week of the plan with what was done, and the frame of the season."""
    return service.read(week)


@router.get("/setup", response_model=PlanSetup)
def read_setup(service: PlanService = Depends(get_service)):
    return service.setup()


@router.put("/goal", response_model=PlanSetup)
def set_goal(data: GoalWrite, service: PlanService = Depends(get_service)):
    """Makes the running week anew from today on; what is done, moved or skipped stays."""
    return service.set_goal(data)


@router.delete("/goal", status_code=status.HTTP_204_NO_CONTENT)
def remove_goal(service: PlanService = Depends(get_service)):
    service.remove_goal()


@router.put("/profile", response_model=PlanSetup)
def set_profile(data: ProfileWrite, service: PlanService = Depends(get_service)):
    """Makes the running week anew from today on; what is done, moved or skipped stays."""
    return service.set_profile(data)


@router.post("/weeks", response_model=PlanRead)
def make_week(data: WeekMake, service: PlanService = Depends(get_service)):
    """This week or the next one, made now; what is done, moved or skipped stays."""
    service.make(data.start)
    return service.read(data.start)


@router.get("/sessions/{session_id}", response_model=SessionRead)
def read_session(session_id: int, lang: Lang = "de", service: PlanService = Depends(get_service)):
    return service.session(session_id, lang)


@router.patch("/sessions/{session_id}", response_model=SessionRead)
def change_session(
    session_id: int, data: SessionChange, lang: Lang = "de", service: PlanService = Depends(get_service)
):
    """Move it to another day of its week, skip it, tick it off, or take that back."""
    return service.change(session_id, data, lang)


@router.get(
    "/sessions/{session_id}/workout",
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}, "description": "A workout file"}},
)
def workout_file(
    session_id: int,
    device: str = Query(max_length=20, description="Key of an entry of `devices`"),
    service: PlanService = Depends(get_service),
):
    file = service.file(session_id, device)
    return Response(
        file.data, media_type=file.media_type, headers={"Content-Disposition": f'attachment; filename="{file.name}"'}
    )


@router.get(
    "/calendar.ics",
    response_class=Response,
    responses={200: {"content": {"text/calendar": {}}, "description": "The plan as an iCalendar feed"}},
)
def read_calendar(lang: Lang = "de", service: PlanService = Depends(get_service)):
    """The sessions as all-day entries, to subscribe to. With a key of the scope "calendar", which a
    calendar app may also send as ?key=."""
    return Response(
        service.calendar(lang),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'inline; filename="training.ics"', "Cache-Control": "private, max-age=300"},
    )

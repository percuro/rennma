"""The training plan: what it is for, the profile, the weeks and their sessions. Only ever one's own."""

from datetime import UTC, date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import Clock, get_clock, get_today
from app.db.database import get_db
from app.models.user import User
from app.schemas.plan import (
    FocusWrite,
    GoalWrite,
    Lang,
    PauseAnswer,
    PlanRead,
    PlanSetup,
    ProfileWrite,
    RaceWrite,
    SessionChange,
    SessionRead,
    WeekMake,
)
from app.schemas.review import ReviewRead
from app.services.plan_review import PlanReview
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
def read_setup(lang: Lang = "de", service: PlanService = Depends(get_service)):
    """What the plan is made from, what can be chosen, and what the app would suggest."""
    return service.setup(lang)


# Each of these makes the running week anew from today on; what is done, moved or skipped stays


@router.put("/goal", response_model=PlanSetup)
def set_goal(data: GoalWrite, lang: Lang = "de", service: PlanService = Depends(get_service)):
    """The main race. Ends the weeks without one."""
    return service.set_goal(data, lang)


@router.delete("/goal", status_code=status.HTTP_204_NO_CONTENT)
def remove_goal(service: PlanService = Depends(get_service)):
    service.remove_goal()


@router.put("/block", response_model=PlanSetup)
def set_block(data: FocusWrite, lang: Lang = "de", service: PlanService = Depends(get_service)):
    """Weeks with a focus and without a main race; one that was set becomes a race on the way."""
    return service.set_block(data, lang)


@router.delete("/block", status_code=status.HTTP_204_NO_CONTENT)
def remove_block(service: PlanService = Depends(get_service)):
    service.remove_block()


@router.post("/races", response_model=PlanSetup, status_code=status.HTTP_201_CREATED)
def add_race(data: RaceWrite, lang: Lang = "de", service: PlanService = Depends(get_service)):
    """A race on the way, in any sport."""
    return service.write_race(data, lang=lang)


@router.put("/races/{race_id}", response_model=PlanSetup)
def change_race(race_id: int, data: RaceWrite, lang: Lang = "de", service: PlanService = Depends(get_service)):
    return service.write_race(data, race_id, lang)


@router.delete("/races/{race_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_race(race_id: int, service: PlanService = Depends(get_service)):
    service.remove_race(race_id)


@router.post("/pause", response_model=PlanRead)
def answer_pause(data: PauseAnswer, service: PlanService = Depends(get_service)):
    """How to go on after some time without training (`pause` of the plan)."""
    service.answer_pause(data)
    return service.read(None)


@router.put("/profile", response_model=PlanSetup)
def set_profile(data: ProfileWrite, lang: Lang = "de", service: PlanService = Depends(get_service)):
    return service.set_profile(data, lang)


@router.get("/review", response_model=ReviewRead)
def read_review(
    week: date | None = Query(default=None, description="Any day of it; the running week by default"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
    today: date = Depends(get_today),
):
    """What was planned against what was done in a week, and the seven before it."""
    return PlanReview(db, user.id, today).read(week)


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

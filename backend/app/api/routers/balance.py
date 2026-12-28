"""The balance of the day, morning and evening, and everything that can be answered or tapped there.

Every answer sends the whole balance back: one tap can change the level, the sessions and the next question.
"""

from datetime import UTC

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import Clock, get_clock
from app.db.database import get_db
from app.models.user import User
from app.schemas.balance import ActionWrite, BalanceRead, ChallengeChoice, ChallengeCount, ChallengeDone, ReplanWrite
from app.schemas.entries import BlockWrite, PainWrite
from app.schemas.plan import Lang
from app.schemas.recovery import FeelingWrite
from app.services.balance_service import BalanceService
from app.services.plan_service import PlanService
from app.services.recovery_service import RecoveryService

router = APIRouter()


def build(db: Session, user_id: int, clock: Clock, lang: str) -> BalanceService:
    """With nothing read yet: what was answered a moment ago counts already."""
    today, now = clock.today(), clock.now().astimezone(UTC).replace(tzinfo=None)
    plan = PlanService(db, user_id, today, now)
    return BalanceService(plan, RecoveryService(db, user_id, today, plan), clock.hour(), lang)


class Answer:
    def __init__(
        self,
        lang: Lang = "de",
        user: User = Depends(require_user),
        db: Session = Depends(get_db),
        clock: Clock = Depends(get_clock),
    ):
        self._from = (db, user.id, clock, lang)
        self.service = build(*self._from)

    def read(self) -> BalanceRead:
        return build(*self._from).read()


@router.get("", response_model=BalanceRead)
def read(answer: Answer = Depends()):
    """How the person is, what it means for today, and in the evening what became of the day."""
    return answer.read()


@router.put("/feeling", response_model=BalanceRead)
def set_feeling(data: FeelingWrite, answer: Answer = Depends()):
    """The own impression, 1 to 5; null = rather not say today."""
    answer.service.recovery.say_feeling(data.feeling, skipped=True)
    return answer.read()


@router.post("/sessions/{session_id}", response_model=BalanceRead)
def adapt(session_id: int, data: ActionWrite, answer: Answer = Depends()):
    """One of the options offered for a session of this week. A race is never touched."""
    answer.service.adaptation.apply(session_id, data.action)
    return answer.read()


@router.delete("/sessions/{session_id}", response_model=BalanceRead)
def take_back(session_id: int, answer: Answer = Depends()):
    """The session as it was before, together with the one it changed places with."""
    answer.service.adaptation.take_back(session_id)
    return answer.read()


@router.post("/vacation", response_model=BalanceRead)
def accept_vacation(answer: Answer = Depends()):
    """Every session of this week that cannot be done on the vacation, as it is suggested, in one go."""
    answer.service.adaptation.accept_vacation()
    return answer.read()


@router.put("/entries/{entry_id}/unchanged", response_model=BalanceRead)
def unchanged(entry_id: int, answer: Answer = Depends()):
    """Still ill, or still injured: asked again tomorrow, or in a week."""
    answer.service.health.unchanged(entry_id)
    return answer.read()


@router.put("/entries/{entry_id}/pain", response_model=BalanceRead)
def say_pain(entry_id: int, data: PainWrite, answer: Answer = Depends()):
    """Whether today's training in a limited sport hurt."""
    answer.service.say_pain(entry_id, data.modality, data.pain)
    return answer.read()


@router.put("/entries/{entry_id}/block", response_model=BalanceRead)
def block(entry_id: int, data: BlockWrite, answer: Answer = Depends()):
    """After clear pain: whether the sport is out of the question again."""
    answer.service.block(entry_id, data.modality, data.block)
    return answer.read()


@router.put("/entries/{entry_id}/replan", response_model=BalanceRead)
def replan(entry_id: int, data: ReplanWrite, answer: Answer = Depends()):
    """After a long illness: make this week and the next one anew, or leave them."""
    answer.service.replan(entry_id, data.replan)
    return answer.read()


@router.put("/challenge", response_model=BalanceRead)
def choose_challenge(data: ChallengeChoice, answer: Answer = Depends()):
    """One of the three of today; null = none."""
    answer.service.choose_challenge(data.key)
    return answer.read()


@router.delete("/challenge", response_model=BalanceRead)
def unchoose_challenge(answer: Answer = Depends()):
    """Back to the three."""
    answer.service.challenges.unchoose()
    return answer.read()


@router.put("/challenge/done", response_model=BalanceRead)
def tick_challenge(data: ChallengeDone, answer: Answer = Depends()):
    answer.service.challenges.tick(data.done)
    return answer.read()


@router.put("/challenge/count", response_model=BalanceRead)
def count_challenge(data: ChallengeCount, answer: Answer = Depends()):
    """How often it was done so far today."""
    answer.service.challenges.count(data.count)
    return answer.read()

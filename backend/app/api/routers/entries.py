"""Illness, injury and period, as the person enters them. Only ever their own, and nobody else sees them."""

from fastapi import APIRouter, Depends, status

from app.api.routers.plan import get_service as get_plan
from app.schemas.entries import CycleWrite, EntryWrite, HealthRead
from app.services.plan_service import PlanService

router = APIRouter()


@router.get("", response_model=HealthRead)
def read(plan: PlanService = Depends(get_plan)):
    return plan.health.read()


@router.post("", response_model=HealthRead, status_code=status.HTTP_201_CREATED)
def create(data: EntryWrite, plan: PlanService = Depends(get_plan)):
    """Also for days that are over. Weeks of the plan after this one follow by themselves."""
    plan.health.write(data)
    plan.follow_health()
    return plan.health.read()


@router.put("/cycle", response_model=HealthRead)
def set_cycle(data: CycleWrite, plan: PlanService = Depends(get_plan)):
    """Off, nothing of it is to be seen and nothing is compared by it; what was entered stays."""
    plan.health.set_cycle(data.on)
    return plan.health.read()


@router.put("/{entry_id}", response_model=HealthRead)
def change(entry_id: int, data: EntryWrite, plan: PlanService = Depends(get_plan)):
    plan.health.write(data, entry_id)
    plan.follow_health()
    return plan.health.read()


@router.delete("/{entry_id}", response_model=HealthRead)
def delete(entry_id: int, plan: PlanService = Depends(get_plan)):
    """As if it had never been entered."""
    plan.health.delete(entry_id)
    plan.follow_health()
    return plan.health.read()

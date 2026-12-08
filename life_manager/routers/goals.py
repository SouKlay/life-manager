"""Rotas de metas de vida e aportes (cada usuário só vê as próprias)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..auth import get_current_user
from ..database import get_db

router = APIRouter(prefix="/goals", tags=["Metas"])


def _get_goal(db: Session, goal_id: int, user: models.User) -> models.Goal:
    goal = db.get(models.Goal, goal_id)
    if not goal or goal.user_id != user.id:
        raise HTTPException(status_code=404, detail="Meta não encontrada")
    return goal


def _detail(goal: models.Goal) -> schemas.GoalDetail:
    return schemas.GoalDetail(
        **services.goal_stats(goal).model_dump(),
        contributions=[schemas.ContributionOut.model_validate(c) for c in goal.contributions],
    )


@router.post("", response_model=schemas.GoalOut, status_code=status.HTTP_201_CREATED)
def create_goal(
    data: schemas.GoalCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    goal = models.Goal(**data.model_dump(), user_id=user.id)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return services.goal_stats(goal)


@router.get("", response_model=list[schemas.GoalOut])
def list_goals(
    only_active: bool = False,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    goals = services.all_goal_stats(db, user.id)
    return [g for g in goals if not g.completed] if only_active else goals


@router.get("/{goal_id}", response_model=schemas.GoalDetail)
def get_goal(goal_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return _detail(_get_goal(db, goal_id, user))


@router.patch("/{goal_id}", response_model=schemas.GoalOut)
def update_goal(
    goal_id: int,
    data: schemas.GoalUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    goal = _get_goal(db, goal_id, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(goal, field, value)
    db.commit()
    db.refresh(goal)
    return services.goal_stats(goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    db.delete(_get_goal(db, goal_id, user))
    db.commit()


@router.post(
    "/{goal_id}/contributions",
    response_model=schemas.GoalDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_contribution(
    goal_id: int,
    data: schemas.ContributionCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Registra dinheiro guardado (valor positivo) ou retirado (valor negativo) da meta."""
    if data.amount == 0:
        raise HTTPException(status_code=422, detail="O valor do aporte não pode ser zero")
    goal = _get_goal(db, goal_id, user)
    saved = sum(c.amount for c in goal.contributions)
    if saved + data.amount < 0:
        raise HTTPException(status_code=422, detail="Não é possível retirar mais do que está guardado")
    goal.contributions.append(models.Contribution(**data.model_dump()))
    db.commit()
    db.refresh(goal)
    return _detail(goal)


@router.delete("/{goal_id}/contributions/{contribution_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contribution(
    goal_id: int,
    contribution_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    _get_goal(db, goal_id, user)
    c = db.get(models.Contribution, contribution_id)
    if not c or c.goal_id != goal_id:
        raise HTTPException(status_code=404, detail="Aporte não encontrado")
    db.delete(c)
    db.commit()

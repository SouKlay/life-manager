"""Rotas de receitas e despesas (cada usuário só vê as próprias)."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..auth import get_current_user
from ..database import get_db

incomes_router = APIRouter(prefix="/incomes", tags=["Receitas"])
expenses_router = APIRouter(prefix="/expenses", tags=["Despesas"])

CurrentUser = models.User


def _get_or_404(db: Session, model, item_id: int, user: CurrentUser):
    item = db.get(model, item_id)
    if not item or item.user_id != user.id:
        raise HTTPException(status_code=404, detail="Registro não encontrado")
    return item


def _apply_update(db: Session, item, data):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


def _create(db: Session, model, data, user: CurrentUser):
    item = model(**data.model_dump(), user_id=user.id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# ---------- Receitas ----------
@incomes_router.post("", response_model=schemas.IncomeOut, status_code=status.HTTP_201_CREATED)
def create_income(
    data: schemas.IncomeCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return _create(db, models.Income, data, user)


@incomes_router.get("", response_model=list[schemas.IncomeOut])
def list_incomes(
    year: int | None = Query(None, description="Filtra pelo mês (inclui recorrentes)"),
    month: int | None = Query(None, ge=1, le=12),
    category: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    if year and month:
        items = services.incomes_for_month(db, user.id, year, month)
    else:
        items = db.scalars(
            select(models.Income)
            .where(models.Income.user_id == user.id)
            .order_by(models.Income.date.desc())
        ).all()
    if category:
        items = [i for i in items if i.category.lower() == category.lower()]
    return items


@incomes_router.get("/{item_id}", response_model=schemas.IncomeOut)
def get_income(item_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return _get_or_404(db, models.Income, item_id, user)


@incomes_router.patch("/{item_id}", response_model=schemas.IncomeOut)
def update_income(
    item_id: int,
    data: schemas.IncomeUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return _apply_update(db, _get_or_404(db, models.Income, item_id, user), data)


@incomes_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income(item_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    db.delete(_get_or_404(db, models.Income, item_id, user))
    db.commit()


# ---------- Despesas ----------
@expenses_router.post("", response_model=schemas.ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    data: schemas.ExpenseCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return _create(db, models.Expense, data, user)


@expenses_router.get("", response_model=list[schemas.ExpenseOut])
def list_expenses(
    year: int | None = Query(None, description="Filtra pelo mês (inclui recorrentes)"),
    month: int | None = Query(None, ge=1, le=12),
    category: str | None = None,
    paid: bool | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    if year and month:
        items = services.expenses_for_month(db, user.id, year, month)
    else:
        items = db.scalars(
            select(models.Expense)
            .where(models.Expense.user_id == user.id)
            .order_by(models.Expense.date.desc())
        ).all()
    if category:
        items = [e for e in items if e.category.lower() == category.lower()]
    if paid is not None:
        items = [e for e in items if e.paid == paid]
    return items


@expenses_router.get("/categories", response_model=list[str])
def list_expense_categories(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return db.scalars(
        select(models.Expense.category)
        .where(models.Expense.user_id == user.id)
        .distinct()
        .order_by(models.Expense.category)
    ).all()


@expenses_router.get("/{item_id}", response_model=schemas.ExpenseOut)
def get_expense(item_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return _get_or_404(db, models.Expense, item_id, user)


@expenses_router.patch("/{item_id}", response_model=schemas.ExpenseOut)
def update_expense(
    item_id: int,
    data: schemas.ExpenseUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return _apply_update(db, _get_or_404(db, models.Expense, item_id, user), data)


@expenses_router.post("/{item_id}/pay", response_model=schemas.ExpenseOut)
def mark_expense_paid(item_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    """Atalho para marcar uma despesa como paga."""
    item = _get_or_404(db, models.Expense, item_id, user)
    item.paid = True
    db.commit()
    db.refresh(item)
    return item


@expenses_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(item_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    db.delete(_get_or_404(db, models.Expense, item_id, user))
    db.commit()

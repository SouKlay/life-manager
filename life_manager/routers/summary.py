"""Rotas de resumo financeiro e dashboard (dados do usuário logado)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..auth import get_current_user
from ..database import get_db

router = APIRouter(tags=["Resumo"])


@router.get("/summary", response_model=schemas.MonthlySummary)
def get_summary(
    year: int | None = Query(None, description="Padrão: ano atual"),
    month: int | None = Query(None, ge=1, le=12, description="Padrão: mês atual"),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Resumo do mês: receitas, despesas, saldo, gastos por categoria e alertas."""
    today = date.today()
    return services.monthly_summary(db, user.id, year or today.year, month or today.month)


@router.get("/history", response_model=list[schemas.MonthPoint])
def get_history(
    months: int = Query(6, ge=1, le=36),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Receitas x despesas dos últimos N meses."""
    return services.history(db, user.id, months)


@router.get("/dashboard", response_model=schemas.Dashboard)
def get_dashboard(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Tudo de uma vez: mês atual, histórico de 6 meses e metas."""
    today = date.today()
    goals = services.all_goal_stats(db, user.id)
    return schemas.Dashboard(
        current_month=services.monthly_summary(db, user.id, today.year, today.month),
        history=services.history(db, user.id, 6),
        goals=goals,
        total_saved_in_goals=round(sum(g.saved_amount for g in goals), 2),
    )

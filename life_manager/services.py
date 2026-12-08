"""Regras de negócio: cálculos de metas e resumo financeiro."""
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models, schemas


# ---------- Utilidades de data ----------
def month_index(d: date) -> int:
    """Converte uma data em um número de mês contínuo (facilita comparar/subtrair meses)."""
    return d.year * 12 + (d.month - 1)


def months_between(start: date, end: date) -> int:
    """Quantidade de meses de `start` até `end`, contando o mês atual (mínimo 0)."""
    return max(month_index(end) - month_index(start) + 1, 0)


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def occurs_in_month(item_date: date, recurring: bool, year: int, month: int) -> bool:
    """Lançamento conta no mês se for do próprio mês, ou se for recorrente e já tiver começado."""
    target = year * 12 + (month - 1)
    if recurring:
        return month_index(item_date) <= target
    return month_index(item_date) == target


# ---------- Lançamentos do mês ----------
def incomes_for_month(db: Session, user_id: int, year: int, month: int) -> list[models.Income]:
    rows = db.scalars(
        select(models.Income).where(models.Income.user_id == user_id).order_by(models.Income.date)
    ).all()
    return [i for i in rows if occurs_in_month(i.date, i.recurring, year, month)]


def expenses_for_month(db: Session, user_id: int, year: int, month: int) -> list[models.Expense]:
    rows = db.scalars(
        select(models.Expense).where(models.Expense.user_id == user_id).order_by(models.Expense.date)
    ).all()
    return [e for e in rows if occurs_in_month(e.date, e.recurring, year, month)]


# ---------- Metas ----------
def goal_stats(goal: models.Goal, today: date | None = None) -> schemas.GoalOut:
    today = today or date.today()
    saved = round(sum(c.amount for c in goal.contributions), 2)
    remaining = round(max(goal.target_amount - saved, 0), 2)
    completed = remaining == 0
    progress = round(min(saved / goal.target_amount * 100, 100), 1) if goal.target_amount else 0

    months_left = monthly_needed = on_track = None
    if goal.deadline:
        months_left = months_between(today, goal.deadline)
        if completed:
            monthly_needed, on_track = 0.0, True
        else:
            # Prazo vencido: precisa de tudo que falta "agora"
            monthly_needed = round(remaining / months_left, 2) if months_left else remaining
            elapsed = max(months_between(goal.created_at, today), 1)
            avg_per_month = saved / elapsed
            on_track = months_left > 0 and avg_per_month * months_left >= remaining

    return schemas.GoalOut(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_amount=goal.target_amount,
        deadline=goal.deadline,
        priority=goal.priority,
        created_at=goal.created_at,
        saved_amount=saved,
        remaining_amount=remaining,
        progress_percent=progress,
        completed=completed,
        months_left=months_left,
        monthly_needed=monthly_needed,
        on_track=on_track,
    )


def all_goal_stats(db: Session, user_id: int) -> list[schemas.GoalOut]:
    goals = db.scalars(
        select(models.Goal)
        .where(models.Goal.user_id == user_id)
        .order_by(models.Goal.priority, models.Goal.id)
    ).all()
    return [goal_stats(g) for g in goals]


# ---------- Resumo ----------
def _by_category(items, total: float) -> list[schemas.CategoryTotal]:
    sums: dict[str, float] = defaultdict(float)
    for it in items:
        sums[it.category] += it.amount
    return [
        schemas.CategoryTotal(
            category=cat,
            total=round(val, 2),
            percent=round(val / total * 100, 1) if total else 0.0,
        )
        for cat, val in sorted(sums.items(), key=lambda kv: kv[1], reverse=True)
    ]


def monthly_summary(db: Session, user_id: int, year: int, month: int) -> schemas.MonthlySummary:
    incomes = incomes_for_month(db, user_id, year, month)
    expenses = expenses_for_month(db, user_id, year, month)

    total_income = round(sum(i.amount for i in incomes), 2)
    total_expenses = round(sum(e.amount for e in expenses), 2)
    paid = round(sum(e.amount for e in expenses if e.paid), 2)
    balance = round(total_income - total_expenses, 2)

    contributions = db.scalars(
        select(models.Contribution).join(models.Goal).where(models.Goal.user_id == user_id)
    ).all()
    saved_in_goals = round(
        sum(c.amount for c in contributions if c.date.year == year and c.date.month == month), 2
    )
    free_balance = round(balance - saved_in_goals, 2)
    savings_rate = round(balance / total_income * 100, 1) if total_income else 0.0

    goals = all_goal_stats(db, user_id)
    active = [g for g in goals if not g.completed]
    goals_needed = round(sum(g.monthly_needed or 0 for g in active), 2)

    expenses_by_cat = _by_category(expenses, total_expenses)

    # ---------- Alertas ----------
    alerts: list[str] = []
    if total_income == 0 and total_expenses > 0:
        alerts.append("Você tem despesas mas nenhuma receita cadastrada neste mês.")
    if balance < 0:
        alerts.append(f"Atenção: você está gastando R$ {-balance:.2f} a mais do que recebe.")
    elif total_income and savings_rate < 10:
        alerts.append(f"Sua taxa de sobra está em {savings_rate}%. O ideal é guardar pelo menos 10-20%.")
    if total_income:
        for cat in expenses_by_cat:
            share = cat.total / total_income * 100
            if share >= 35:
                alerts.append(f"'{cat.category}' consome {share:.0f}% da sua renda.")
    pending = round(total_expenses - paid, 2)
    if pending > 0:
        alerts.append(f"Há R$ {pending:.2f} em despesas ainda não pagas.")
    if goals_needed > 0 and goals_needed > balance:
        alerts.append(
            f"Suas metas pedem R$ {goals_needed:.2f}/mês, mas sobram R$ {balance:.2f}. "
            "Considere ajustar prazos ou cortar gastos."
        )
    for g in active:
        if g.months_left == 0:
            alerts.append(f"O prazo da meta '{g.title}' já passou e faltam R$ {g.remaining_amount:.2f}.")
        elif g.on_track is False:
            alerts.append(f"A meta '{g.title}' está atrasada no ritmo atual de aportes.")

    return schemas.MonthlySummary(
        year=year,
        month=month,
        total_income=total_income,
        total_expenses=total_expenses,
        paid_expenses=paid,
        pending_expenses=pending,
        balance=balance,
        saved_in_goals=saved_in_goals,
        free_balance=free_balance,
        savings_rate=savings_rate,
        expenses_by_category=expenses_by_cat,
        income_by_category=_by_category(incomes, total_income),
        goals_monthly_needed=goals_needed,
        alerts=alerts,
    )


def history(db: Session, user_id: int, months: int, today: date | None = None) -> list[schemas.MonthPoint]:
    today = today or date.today()
    points = []
    for delta in range(-(months - 1), 1):
        y, m = shift_month(today.year, today.month, delta)
        inc = sum(i.amount for i in incomes_for_month(db, user_id, y, m))
        exp = sum(e.amount for e in expenses_for_month(db, user_id, y, m))
        points.append(
            schemas.MonthPoint(
                year=y, month=m,
                total_income=round(inc, 2),
                total_expenses=round(exp, 2),
                balance=round(inc - exp, 2),
            )
        )
    return points

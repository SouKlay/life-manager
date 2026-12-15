"""Calendário e prazos: junta eventos, contas, receitas e metas em uma linha do tempo."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models, schemas
from .services import is_paid, month_index, occurrence_date, shift_month

# Até quantos meses para trás uma conta fixa não paga ainda aparece como atrasada
OVERDUE_LOOKBACK_MONTHS = 12


def occurrences(start: date, recurrence: str, first: date, last: date) -> list[date]:
    """Datas em que um item acontece dentro do intervalo [first, last].

    recurrence: "none" (uma vez), "monthly" (todo mês) ou "yearly" (todo ano).
    Recorrentes nunca acontecem antes da data inicial.
    """
    if recurrence == "none":
        return [start] if first <= start <= last else []

    result = []
    if recurrence == "monthly":
        idx = max(month_index(first), month_index(start))
        while idx <= month_index(last):
            y, m = idx // 12, idx % 12 + 1
            d = occurrence_date(start, y, m)
            if first <= d <= last and d >= start:
                result.append(d)
            idx += 1
    elif recurrence == "yearly":
        for y in range(max(first.year, start.year), last.year + 1):
            d = occurrence_date(start, y, start.month)
            if first <= d <= last and d >= start:
                result.append(d)
    return result


def _recurrence(item) -> str:
    return "monthly" if item.recurring else "none"


def items_between(db: Session, user_id: int, first: date, last: date, today: date) -> list[schemas.CalendarItem]:
    """Todos os itens do usuário entre duas datas, já com as ocorrências das recorrentes."""
    items: list[schemas.CalendarItem] = []

    def add(kind, obj, d, title, done, **extra):
        items.append(
            schemas.CalendarItem(
                kind=kind,
                id=obj.id,
                title=title,
                date=d,
                done=done,
                overdue=not done and d < today,
                days_left=(d - today).days,
                **extra,
            )
        )

    for ev in db.scalars(select(models.Event).where(models.Event.user_id == user_id)):
        for d in occurrences(ev.date, ev.recurrence, first, last):
            recurring = ev.recurrence != "none"
            # lembretes recorrentes não ficam "atrasados": contam como feitos depois que passam
            done = ev.done if not recurring else d < today
            add("event", ev, d, ev.title, done, time=ev.time, category=ev.category, recurring=recurring)

    for ex in db.scalars(select(models.Expense).where(models.Expense.user_id == user_id)):
        for d in occurrences(ex.date, _recurrence(ex), first, last):
            add(
                "expense", ex, d, ex.description, is_paid(ex, d.year, d.month),
                category=ex.category, amount=ex.amount, recurring=ex.recurring,
            )

    for inc in db.scalars(select(models.Income).where(models.Income.user_id == user_id)):
        for d in occurrences(inc.date, _recurrence(inc), first, last):
            # receita não "atrasa": só mostramos se já passou ou não
            add(
                "income", inc, d, inc.description, d <= today,
                category=inc.category, amount=inc.amount, recurring=inc.recurring,
            )

    for goal in db.scalars(
        select(models.Goal).where(models.Goal.user_id == user_id, models.Goal.deadline.is_not(None))
    ):
        if first <= goal.deadline <= last:
            saved = sum(c.amount for c in goal.contributions)
            completed = saved >= goal.target_amount
            add("goal", goal, goal.deadline, f"Prazo da meta: {goal.title}", completed,
                amount=goal.target_amount, category="Meta")

    items.sort(key=lambda i: (i.date, i.time or "99:99", i.kind, i.id))
    return items


def calendar_month(db: Session, user_id: int, year: int, month: int, today: date | None = None) -> schemas.CalendarMonth:
    today = today or date.today()
    first = date(year, month, 1)
    ny, nm = shift_month(year, month, 1)
    last = date(ny, nm, 1) - timedelta(days=1)
    return schemas.CalendarMonth(year=year, month=month, items=items_between(db, user_id, first, last, today))


def deadlines(db: Session, user_id: int, days: int = 30, today: date | None = None) -> schemas.Deadlines:
    """Prazos atrasados (contas não pagas, eventos não feitos, metas vencidas) e os próximos N dias."""
    today = today or date.today()
    ly, lm = shift_month(today.year, today.month, -OVERDUE_LOOKBACK_MONTHS)
    past = items_between(db, user_id, date(ly, lm, 1), today - timedelta(days=1), today)
    overdue = [i for i in past if i.overdue and i.kind != "income"]

    future = items_between(db, user_id, today, today + timedelta(days=days), today)
    upcoming = [i for i in future if not i.done or i.kind == "income"]
    return schemas.Deadlines(overdue=overdue, upcoming=upcoming)

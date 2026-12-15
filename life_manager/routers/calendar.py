"""Rotas de eventos (compromissos/prazos) e do calendário."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import calendar_service, models, schemas
from ..auth import get_current_user
from ..database import get_db

events_router = APIRouter(prefix="/events", tags=["Eventos e prazos"])
calendar_router = APIRouter(prefix="/calendar", tags=["Calendário"])


def _get_event(db: Session, event_id: int, user: models.User) -> models.Event:
    ev = db.get(models.Event, event_id)
    if not ev or ev.user_id != user.id:
        raise HTTPException(status_code=404, detail="Evento não encontrado")
    return ev


# ---------- Eventos ----------
@events_router.post("", response_model=schemas.EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    data: schemas.EventCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    ev = models.Event(**data.model_dump(), user_id=user.id)
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@events_router.get("", response_model=list[schemas.EventOut])
def list_events(
    done: bool | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    items = db.scalars(
        select(models.Event).where(models.Event.user_id == user.id).order_by(models.Event.date, models.Event.time)
    ).all()
    if done is not None:
        items = [e for e in items if e.done == done]
    if category:
        items = [e for e in items if e.category.lower() == category.lower()]
    return items


@events_router.get("/{event_id}", response_model=schemas.EventOut)
def get_event(event_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return _get_event(db, event_id, user)


@events_router.patch("/{event_id}", response_model=schemas.EventOut)
def update_event(
    event_id: int,
    data: schemas.EventUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    ev = _get_event(db, event_id, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(ev, field, value)
    db.commit()
    db.refresh(ev)
    return ev


@events_router.post("/{event_id}/done", response_model=schemas.EventOut)
def mark_event_done(
    event_id: int,
    done: bool = Query(True, description="false para desmarcar"),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    ev = _get_event(db, event_id, user)
    ev.done = done
    db.commit()
    db.refresh(ev)
    return ev


@events_router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    db.delete(_get_event(db, event_id, user))
    db.commit()


# ---------- Calendário ----------
@calendar_router.get("", response_model=schemas.CalendarMonth)
def get_calendar(
    year: int | None = Query(None, description="Padrão: ano atual"),
    month: int | None = Query(None, ge=1, le=12, description="Padrão: mês atual"),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Tudo o que acontece no mês: eventos, contas a pagar, receitas e prazos de metas."""
    today = date.today()
    return calendar_service.calendar_month(db, user.id, year or today.year, month or today.month)


@calendar_router.get("/deadlines", response_model=schemas.Deadlines)
def get_deadlines(
    days: int = Query(30, ge=1, le=365, description="Quantos dias à frente olhar"),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Prazos atrasados e os que vencem nos próximos dias."""
    return calendar_service.deadlines(db, user.id, days)

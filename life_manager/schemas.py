"""Formatos de entrada/saída da API (validação com Pydantic)."""
from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Usuários ----------
class UserCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80, examples=["Kaique"])
    email: EmailStr = Field(..., examples=["voce@exemplo.com"])
    password: str = Field(..., min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    created_at: Date


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Receitas ----------
class IncomeBase(BaseModel):
    description: str = Field(..., min_length=1, max_length=120, examples=["Salário"])
    amount: float = Field(..., gt=0, examples=[3500.0])
    category: str = Field("Salário", max_length=60)
    date: Date = Field(default_factory=Date.today)
    recurring: bool = False


class IncomeCreate(IncomeBase):
    pass


class IncomeUpdate(BaseModel):
    description: str | None = Field(None, min_length=1, max_length=120)
    amount: float | None = Field(None, gt=0)
    category: str | None = Field(None, max_length=60)
    date: Date | None = None
    recurring: bool | None = None


class IncomeOut(IncomeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---------- Despesas ----------
class ExpenseBase(BaseModel):
    description: str = Field(..., min_length=1, max_length=120, examples=["Aluguel"])
    amount: float = Field(..., gt=0, examples=[1200.0])
    category: str = Field("Outros", max_length=60, examples=["Moradia"])
    date: Date = Field(default_factory=Date.today)
    recurring: bool = False
    paid: bool = False


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    description: str | None = Field(None, min_length=1, max_length=120)
    amount: float | None = Field(None, gt=0)
    category: str | None = Field(None, max_length=60)
    date: Date | None = None
    recurring: bool | None = None
    paid: bool | None = None


class ExpenseOut(ExpenseBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---------- Eventos / prazos ----------
Recurrence = Literal["none", "monthly", "yearly"]


class EventBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=120, examples=["Prova de Banco de Dados"])
    date: Date = Field(default_factory=Date.today)
    time: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$", examples=["19:30"])
    category: str = Field("Pessoal", max_length=60, examples=["Estudos"])
    notes: str | None = None
    recurrence: Recurrence = Field("none", description="none = uma vez, monthly = todo mês, yearly = todo ano")


class EventCreate(EventBase):
    done: bool = False


class EventUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=120)
    date: Date | None = None
    time: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    category: str | None = Field(None, max_length=60)
    notes: str | None = None
    recurrence: Recurrence | None = None
    done: bool | None = None


class EventOut(EventBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    done: bool


# ---------- Calendário ----------
ItemKind = Literal["event", "expense", "income", "goal"]


class CalendarItem(BaseModel):
    kind: ItemKind = Field(..., description="event, expense (conta a pagar), income (a receber) ou goal (prazo de meta)")
    id: int
    title: str
    date: Date = Field(..., description="Data desta ocorrência (para recorrentes, a data no mês)")
    time: str | None = None
    category: str | None = None
    amount: float | None = None
    recurring: bool = False
    done: bool = Field(..., description="Evento concluído / conta paga / meta concluída")
    overdue: bool
    days_left: int = Field(..., description="Dias até a data (negativo = atrasado)")


class CalendarMonth(BaseModel):
    year: int
    month: int
    items: list[CalendarItem]


class Deadlines(BaseModel):
    overdue: list[CalendarItem]
    upcoming: list[CalendarItem]


# ---------- Metas ----------
class GoalBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=120, examples=["Reserva de emergência"])
    description: str | None = None
    target_amount: float = Field(..., gt=0, examples=[10000.0])
    deadline: Date | None = Field(None, examples=["2027-12-31"])
    priority: int = Field(2, ge=1, le=3, description="1 = alta, 2 = média, 3 = baixa")


class GoalCreate(GoalBase):
    pass


class GoalUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = None
    target_amount: float | None = Field(None, gt=0)
    deadline: Date | None = None
    priority: int | None = Field(None, ge=1, le=3)


class ContributionCreate(BaseModel):
    amount: float = Field(..., description="Positivo para guardar, negativo para retirar")
    date: Date = Field(default_factory=Date.today)
    note: str | None = Field(None, max_length=200)


class ContributionOut(ContributionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    goal_id: int


class GoalOut(GoalBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: Date
    saved_amount: float
    remaining_amount: float
    progress_percent: float
    completed: bool
    months_left: int | None
    monthly_needed: float | None = Field(
        None, description="Quanto guardar por mês para bater a meta no prazo"
    )
    on_track: bool | None = Field(
        None, description="Se o ritmo médio de aportes é suficiente para bater o prazo"
    )


class GoalDetail(GoalOut):
    contributions: list[ContributionOut]


# ---------- Resumo ----------
class CategoryTotal(BaseModel):
    category: str
    total: float
    percent: float


class MonthlySummary(BaseModel):
    year: int
    month: int
    total_income: float
    total_expenses: float
    paid_expenses: float
    pending_expenses: float
    balance: float = Field(..., description="Receitas - despesas")
    saved_in_goals: float = Field(..., description="Aportes feitos em metas no mês")
    free_balance: float = Field(..., description="Saldo - aportes em metas")
    savings_rate: float = Field(..., description="% da renda que sobrou")
    expenses_by_category: list[CategoryTotal]
    income_by_category: list[CategoryTotal]
    goals_monthly_needed: float = Field(
        ..., description="Soma do que precisa guardar por mês em todas as metas ativas"
    )
    alerts: list[str]


class MonthPoint(BaseModel):
    year: int
    month: int
    total_income: float
    total_expenses: float
    balance: float


class Dashboard(BaseModel):
    current_month: MonthlySummary
    history: list[MonthPoint]
    goals: list[GoalOut]
    total_saved_in_goals: float

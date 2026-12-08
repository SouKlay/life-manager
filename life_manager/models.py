"""Tabelas do banco de dados."""
from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    """Usuário do sistema. Cada um só enxerga os próprios dados."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[date] = mapped_column(Date, default=date.today)


def _owner_column() -> Mapped[int]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class Income(Base):
    """Receita: salário, freelas, rendimentos..."""

    __tablename__ = "incomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = _owner_column()
    description: Mapped[str] = mapped_column(String(120))
    amount: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(60), default="Salário")
    date: Mapped[date] = mapped_column(Date)
    # Recorrente = repete todo mês a partir de `date` (ex.: salário)
    recurring: Mapped[bool] = mapped_column(Boolean, default=False)


class Expense(Base):
    """Despesa: aluguel, mercado, lazer..."""

    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = _owner_column()
    description: Mapped[str] = mapped_column(String(120))
    amount: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(60), default="Outros")
    date: Mapped[date] = mapped_column(Date)
    # Recorrente = despesa fixa que repete todo mês (ex.: aluguel, internet)
    recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    paid: Mapped[bool] = mapped_column(Boolean, default=False)


class Goal(Base):
    """Meta de vida: viagem, reserva de emergência, carro..."""

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = _owner_column()
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_amount: Mapped[float] = mapped_column(Float)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=2)  # 1 alta, 2 média, 3 baixa
    created_at: Mapped[date] = mapped_column(Date, default=date.today)

    contributions: Mapped[list["Contribution"]] = relationship(
        back_populates="goal", cascade="all, delete-orphan", order_by="Contribution.date"
    )


class Contribution(Base):
    """Aporte (dinheiro guardado) em uma meta."""

    __tablename__ = "contributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"))
    amount: Mapped[float] = mapped_column(Float)
    date: Mapped[date] = mapped_column(Date, default=date.today)
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)

    goal: Mapped[Goal] = relationship(back_populates="contributions")

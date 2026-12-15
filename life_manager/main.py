"""Ponto de entrada da API.

Rodar:  uvicorn life_manager.main:app --reload
Site:   http://127.0.0.1:8000
Docs:   http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .routers import calendar, goals, summary, transactions, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)  # cria as tabelas se não existirem
    yield


app = FastAPI(
    title="Life Manager",
    description="Controle de receitas, despesas e metas de vida.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(users.router)
app.include_router(transactions.incomes_router)
app.include_router(transactions.expenses_router)
app.include_router(goals.router)
app.include_router(summary.router)
app.include_router(calendar.events_router)
app.include_router(calendar.calendar_router)


STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def frontend():
    """Página web do Life Manager."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", tags=["Status"])
def health():
    return {"app": "Life Manager", "status": "ok", "docs": "/docs"}

"""Testes da API. Rodar: python -m pytest"""
import os
from datetime import date

os.environ["LIFE_MANAGER_DB"] = "sqlite:///./test_life_manager.db"

import pytest
from fastapi.testclient import TestClient

from life_manager.database import Base, engine
from life_manager.main import app


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def register_and_login(c: TestClient, email: str, password: str = "senhaforte123") -> dict:
    r = c.post("/auth/register", json={"name": "Teste", "email": email, "password": password})
    assert r.status_code == 201, r.text
    r = c.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def anon():
    """Cliente sem login."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(anon):
    """Cliente já logado."""
    anon.headers.update(register_and_login(anon, "kaique@exemplo.com"))
    return anon


TODAY = date.today()


def test_income_and_expense_crud(client):
    r = client.post("/incomes", json={"description": "Salário", "amount": 4000, "recurring": True})
    assert r.status_code == 201
    inc_id = r.json()["id"]

    r = client.post("/expenses", json={"description": "Aluguel", "amount": 1500, "category": "Moradia"})
    assert r.status_code == 201
    exp_id = r.json()["id"]

    assert client.patch(f"/incomes/{inc_id}", json={"amount": 4200}).json()["amount"] == 4200
    assert client.post(f"/expenses/{exp_id}/pay").json()["paid"] is True
    assert client.get("/expenses/categories").json() == ["Moradia"]

    assert client.delete(f"/expenses/{exp_id}").status_code == 204
    assert client.get(f"/expenses/{exp_id}").status_code == 404


def test_validation(client):
    assert client.post("/expenses", json={"description": "X", "amount": -5}).status_code == 422
    assert client.post("/goals", json={"title": "X", "target_amount": 0}).status_code == 422


def test_recurring_counts_in_later_months(client):
    client.post("/incomes", json={"description": "Salário", "amount": 3000, "date": "2026-01-05", "recurring": True})
    client.post("/expenses", json={"description": "Show", "amount": 200, "date": "2026-01-10"})

    jan = client.get("/summary?year=2026&month=1").json()
    mar = client.get("/summary?year=2026&month=3").json()
    dec25 = client.get("/summary?year=2025&month=12").json()

    assert jan["total_income"] == 3000 and jan["total_expenses"] == 200
    assert mar["total_income"] == 3000 and mar["total_expenses"] == 0
    assert dec25["total_income"] == 0


def test_summary_and_alerts(client):
    d = TODAY.isoformat()
    client.post("/incomes", json={"description": "Salário", "amount": 2000, "date": d})
    client.post("/expenses", json={"description": "Aluguel", "amount": 1500, "category": "Moradia", "date": d, "paid": True})
    client.post("/expenses", json={"description": "Mercado", "amount": 700, "category": "Alimentação", "date": d})

    s = client.get("/summary").json()
    assert s["balance"] == -200
    assert s["pending_expenses"] == 700
    assert s["expenses_by_category"][0]["category"] == "Moradia"
    assert any("gastando" in a for a in s["alerts"])
    assert any("Moradia" in a for a in s["alerts"])


def test_goal_progress_and_contributions(client):
    deadline = date(TODAY.year + 1, TODAY.month, 1).isoformat()  # 13 meses contando o atual
    g = client.post("/goals", json={"title": "Viagem", "target_amount": 1300, "deadline": deadline}).json()
    assert g["months_left"] == 13
    assert g["monthly_needed"] == 100

    r = client.post(f"/goals/{g['id']}/contributions", json={"amount": 650})
    assert r.status_code == 201
    detail = r.json()
    assert detail["progress_percent"] == 50
    assert detail["remaining_amount"] == 650
    assert len(detail["contributions"]) == 1

    # não pode retirar mais do que tem
    assert client.post(f"/goals/{g['id']}/contributions", json={"amount": -1000}).status_code == 422

    client.post(f"/goals/{g['id']}/contributions", json={"amount": 650})
    done = client.get(f"/goals/{g['id']}").json()
    assert done["completed"] is True and done["progress_percent"] == 100
    assert client.get("/goals?only_active=true").json() == []


def test_dashboard(client):
    client.post("/incomes", json={"description": "Salário", "amount": 5000, "recurring": True, "date": "2026-01-01"})
    client.post("/goals", json={"title": "Reserva", "target_amount": 10000})
    d = client.get("/dashboard").json()
    assert len(d["history"]) == 6
    assert d["current_month"]["total_income"] == 5000
    assert d["goals"][0]["title"] == "Reserva"


# ---------- Autenticação ----------
def test_routes_require_login(anon):
    for path in ["/incomes", "/expenses", "/goals", "/summary", "/dashboard", "/auth/me"]:
        assert anon.get(path).status_code == 401, path
    assert anon.get("/incomes", headers={"Authorization": "Bearer token-falso"}).status_code == 401


def test_register_and_login_errors(anon):
    register_and_login(anon, "a@exemplo.com")
    # e-mail duplicado (mesmo com maiúsculas)
    r = anon.post("/auth/register", json={"name": "X", "email": "A@exemplo.com", "password": "outrasenha1"})
    assert r.status_code == 409
    # senha errada / usuário inexistente
    assert anon.post("/auth/login", data={"username": "a@exemplo.com", "password": "errada123"}).status_code == 401
    assert anon.post("/auth/login", data={"username": "nao@existe.com", "password": "x"}).status_code == 401
    # validações
    assert anon.post("/auth/register", json={"name": "X", "email": "invalido", "password": "senhaforte1"}).status_code == 422
    assert anon.post("/auth/register", json={"name": "X", "email": "b@exemplo.com", "password": "curta"}).status_code == 422


def test_me(client):
    me = client.get("/auth/me").json()
    assert me["email"] == "kaique@exemplo.com"
    assert "password" not in me and "password_hash" not in me


def test_users_cannot_see_each_other(anon):
    h1 = register_and_login(anon, "um@exemplo.com")
    h2 = register_and_login(anon, "dois@exemplo.com")

    inc = anon.post("/incomes", json={"description": "Salário", "amount": 5000}, headers=h1).json()
    goal = anon.post("/goals", json={"title": "Carro", "target_amount": 30000}, headers=h1).json()

    # usuário 2 não vê nem mexe nos dados do usuário 1
    assert anon.get("/incomes", headers=h2).json() == []
    assert anon.get("/goals", headers=h2).json() == []
    assert anon.get(f"/incomes/{inc['id']}", headers=h2).status_code == 404
    assert anon.delete(f"/incomes/{inc['id']}", headers=h2).status_code == 404
    assert anon.post(f"/goals/{goal['id']}/contributions", json={"amount": 10}, headers=h2).status_code == 404
    assert anon.get("/summary", headers=h2).json()["total_income"] == 0

    # usuário 1 continua vendo tudo
    assert anon.get("/summary", headers=h1).json()["total_income"] == 5000


def test_delete_account(anon):
    h = register_and_login(anon, "sair@exemplo.com")
    anon.post("/incomes", json={"description": "Salário", "amount": 100}, headers=h)
    g = anon.post("/goals", json={"title": "X", "target_amount": 100}, headers=h).json()
    anon.post(f"/goals/{g['id']}/contributions", json={"amount": 10}, headers=h)
    assert anon.delete("/auth/me", headers=h).status_code == 204
    assert anon.get("/auth/me", headers=h).status_code == 401
    assert anon.post("/auth/login", data={"username": "sair@exemplo.com", "password": "senhaforte123"}).status_code == 401

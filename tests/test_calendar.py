"""Testes de calendário, prazos e pagamento de contas fixas mês a mês."""
from datetime import date, timedelta

from conftest import register_and_login
from life_manager.calendar_service import occurrences

TODAY = date.today()


def iso(d: date) -> str:
    return d.isoformat()


# ---------- Ocorrências de itens recorrentes ----------
def test_occurrences_monthly_keeps_day_and_clamps_end_of_month():
    got = occurrences(date(2026, 1, 31), "monthly", date(2026, 1, 1), date(2026, 4, 30))
    assert got == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_occurrences_never_before_start_and_yearly():
    assert occurrences(date(2026, 5, 10), "monthly", date(2026, 1, 1), date(2026, 4, 30)) == []
    assert occurrences(date(2024, 2, 29), "yearly", date(2025, 1, 1), date(2028, 12, 31)) == [
        date(2025, 2, 28), date(2026, 2, 28), date(2027, 2, 28), date(2028, 2, 29),
    ]
    assert occurrences(date(2026, 3, 3), "none", date(2026, 3, 1), date(2026, 3, 31)) == [date(2026, 3, 3)]
    assert occurrences(date(2026, 3, 3), "none", date(2026, 4, 1), date(2026, 4, 30)) == []


# ---------- Contas fixas pagas mês a mês ----------
def test_recurring_expense_paid_per_month(client):
    e = client.post("/expenses", json={
        "description": "Internet", "amount": 100, "date": "2026-01-10", "recurring": True, "paid": True,
    }).json()
    assert e["paid"] is True  # pago no mês de início

    def paid_in(y, m):
        return client.get(f"/expenses?year={y}&month={m}").json()[0]["paid"]

    assert paid_in(2026, 1) is True
    assert paid_in(2026, 2) is False

    r = client.post(f"/expenses/{e['id']}/pay?year=2026&month=2")
    assert r.json()["paid"] is True
    assert paid_in(2026, 2) is True and paid_in(2026, 3) is False

    assert client.get("/summary?year=2026&month=3").json()["pending_expenses"] == 100
    assert client.get("/summary?year=2026&month=2").json()["pending_expenses"] == 0

    # desmarcar
    client.post(f"/expenses/{e['id']}/pay?year=2026&month=2&paid=false")
    assert paid_in(2026, 2) is False
    # filtro por pago respeita o mês
    assert client.get("/expenses?year=2026&month=1&paid=true").json()[0]["id"] == e["id"]
    assert client.get("/expenses?year=2026&month=2&paid=true").json() == []


def test_one_off_expense_pay_still_works(client):
    e = client.post("/expenses", json={"description": "Show", "amount": 80, "date": "2026-03-05"}).json()
    assert client.post(f"/expenses/{e['id']}/pay").json()["paid"] is True
    assert client.patch(f"/expenses/{e['id']}", json={"paid": False}).json()["paid"] is False


# ---------- Eventos ----------
def test_event_crud_and_validation(client):
    r = client.post("/events", json={"title": "Prova de BD", "date": "2026-12-20", "time": "19:30", "category": "Estudos"})
    assert r.status_code == 201
    ev = r.json()
    assert ev["done"] is False and ev["recurrence"] == "none"

    assert client.post(f"/events/{ev['id']}/done").json()["done"] is True
    assert client.get("/events?done=true").json()[0]["id"] == ev["id"]
    assert client.patch(f"/events/{ev['id']}", json={"title": "Prova final"}).json()["title"] == "Prova final"

    assert client.post("/events", json={"title": "X", "time": "25:00"}).status_code == 422
    assert client.post("/events", json={"title": "X", "recurrence": "daily"}).status_code == 422

    assert client.delete(f"/events/{ev['id']}").status_code == 204
    assert client.get(f"/events/{ev['id']}").status_code == 404


def test_events_are_private(anon):
    h1 = register_and_login(anon, "um@exemplo.com")
    h2 = register_and_login(anon, "dois@exemplo.com")
    ev = anon.post("/events", json={"title": "Médico"}, headers=h1).json()
    assert anon.get("/events", headers=h2).json() == []
    assert anon.get(f"/events/{ev['id']}", headers=h2).status_code == 404
    assert anon.get("/calendar", headers=h2).json()["items"] == []


# ---------- Calendário do mês ----------
def test_calendar_month_joins_everything(client):
    client.post("/events", json={"title": "Academia", "date": "2026-01-31", "recurrence": "monthly"})
    client.post("/events", json={"title": "Aniversário da mãe", "date": "2000-02-14", "recurrence": "yearly"})
    client.post("/expenses", json={"description": "Aluguel", "amount": 1200, "date": "2026-01-05", "recurring": True})
    client.post("/incomes", json={"description": "Salário", "amount": 4000, "date": "2026-01-06", "recurring": True})
    client.post("/goals", json={"title": "Viagem", "target_amount": 3000, "deadline": "2026-02-20"})
    client.post("/expenses", json={"description": "Show", "amount": 90, "date": "2026-03-01"})  # outro mês

    feb = client.get("/calendar?year=2026&month=2").json()
    got = [(i["kind"], i["date"], i["title"]) for i in feb["items"]]
    assert got == [
        ("expense", "2026-02-05", "Aluguel"),
        ("income", "2026-02-06", "Salário"),
        ("event", "2026-02-14", "Aniversário da mãe"),
        ("goal", "2026-02-20", "Prazo da meta: Viagem"),
        ("event", "2026-02-28", "Academia"),  # dia 31 vira 28 em fevereiro
    ]
    assert feb["items"][0]["amount"] == 1200 and feb["items"][0]["recurring"] is True


# ---------- Prazos ----------
def test_deadlines_overdue_and_upcoming(client):
    # atrasados
    client.post("/expenses", json={"description": "Boleto atrasado", "amount": 50, "date": iso(TODAY - timedelta(days=3))})
    client.post("/events", json={"title": "Entregar trabalho", "date": iso(TODAY - timedelta(days=2))})
    # não contam como atrasados
    client.post("/expenses", json={"description": "Já paga", "amount": 10, "date": iso(TODAY - timedelta(days=3)), "paid": True})
    client.post("/events", json={"title": "Feito", "date": iso(TODAY - timedelta(days=2)), "done": True})
    client.post("/events", json={"title": "Aniversário", "date": iso(TODAY - timedelta(days=400)), "recurrence": "yearly"})
    # próximos
    client.post("/expenses", json={"description": "Luz", "amount": 150, "date": iso(TODAY + timedelta(days=2))})
    client.post("/events", json={"title": "Dentista", "date": iso(TODAY + timedelta(days=10)), "time": "14:00"})
    client.post("/events", json={"title": "Longe demais", "date": iso(TODAY + timedelta(days=60))})

    d = client.get("/calendar/deadlines?days=30").json()
    overdue = {i["title"]: i for i in d["overdue"]}
    assert set(overdue) == {"Boleto atrasado", "Entregar trabalho"}
    assert overdue["Boleto atrasado"]["days_left"] == -3

    upcoming = [i["title"] for i in d["upcoming"]]
    assert "Luz" in upcoming and "Dentista" in upcoming
    assert "Longe demais" not in upcoming
    assert upcoming.index("Luz") < upcoming.index("Dentista")

    # alertas no resumo do mês atual
    alerts = " ".join(client.get("/summary").json()["alerts"])
    assert "2 prazo(s) atrasado(s)" in alerts
    assert "'Luz'" in alerts and "em 2 dias" in alerts


def test_unpaid_recurring_bill_is_overdue_until_paid(client):
    start = TODAY - timedelta(days=40)
    e = client.post("/expenses", json={"description": "Academia", "amount": 99, "date": iso(start), "recurring": True}).json()
    overdue = [i for i in client.get("/calendar/deadlines").json()["overdue"] if i["id"] == e["id"]]
    assert overdue, "a primeira mensalidade não paga deve aparecer como atrasada"

    for item in overdue:
        y, m = item["date"][:4], item["date"][5:7]
        client.post(f"/expenses/{e['id']}/pay?year={int(y)}&month={int(m)}")
    still = [i for i in client.get("/calendar/deadlines").json()["overdue"] if i["id"] == e["id"]]
    assert still == []

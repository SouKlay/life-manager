"""Configuração compartilhada dos testes."""
import os
import tempfile
from pathlib import Path

# Banco e chave próprios para os testes (antes de importar o app)
_TMP = Path(tempfile.mkdtemp(prefix="life_manager_tests_"))
os.environ["LIFE_MANAGER_DB"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ.setdefault("LIFE_MANAGER_SECRET", "chave-so-para-testes")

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

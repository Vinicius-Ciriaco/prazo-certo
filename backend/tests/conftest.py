import os
import shutil
import tempfile
from pathlib import Path

# precisa vir antes de importar o app: banco e arquivos em pasta temporária, sem agendador
_TMP = Path(tempfile.mkdtemp(prefix="prazocerto-tests-"))
os.environ["PRAZO_DATA_DIR"] = str(_TMP)
os.environ["PRAZO_SCHEDULER"] = "0"
os.environ["PRAZO_OPEN_SIGNUP"] = "1"  # os testes criam várias empresas
os.environ.pop("PRAZO_SMTP_HOST", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE, reset_limiters  # noqa: E402

PASSWORD = "senha-forte-123"


@pytest.fixture(autouse=True)
def fresh_db():
    from app import models  # noqa: F401

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    for sub in ("uploads", "outbox"):
        shutil.rmtree(settings.data_dir / sub, ignore_errors=True)
    reset_limiters()
    yield


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    # o frontend sempre envia o cabeçalho anti-CSRF; os testes fazem o mesmo
    with TestClient(app, headers={CSRF_HEADER: CSRF_VALUE}) as c:
        yield c


def bearer_from(client, response) -> dict:
    """Converte o cookie de sessão em cabeçalho Bearer e limpa o cookie, para cada teste controlar
    explicitamente em nome de quem cada requisição é feita."""
    token = response.cookies.get(SESSION_COOKIE)
    assert token, "a resposta deveria criar o cookie de sessão"
    client.cookies.clear()
    return {"Authorization": f"Bearer {token}"}


def register(client, email="ana@empresa.com", org="Empresa Teste"):
    r = client.post("/api/auth/register", json={
        "org_name": org, "name": "Ana Admin", "email": email, "password": PASSWORD,
    })
    assert r.status_code == 201, r.text
    return bearer_from(client, r)


def login(client, email, password=PASSWORD):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return bearer_from(client, r)


@pytest.fixture
def auth(client):
    return register(client)


def type_id(client, auth, name):
    types = client.get("/api/document-types", headers=auth).json()
    return next(t["id"] for t in types if t["name"] == name)


def new_employee(client, auth, name="João Silva"):
    r = client.post("/api/employees", json={"name": name, "job_title": "Eletricista", "sector": "Manutenção"}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()["id"]

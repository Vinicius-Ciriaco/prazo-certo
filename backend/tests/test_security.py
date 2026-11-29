"""Testes das proteções de segurança: sessão, CSRF, força bruta, permissões, cabeçalhos e injeções."""
import dataclasses
import io
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.config import settings
from app.main import FRONTEND_DIST, app
from app.routers import auth as auth_router
from app.security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE
from conftest import PASSWORD, bearer_from, login, new_employee, register, type_id

CSRF = {CSRF_HEADER: CSRF_VALUE}


def iso(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


# ---------- sessão ----------
def test_session_cookie_is_httponly_strict_and_token_not_in_body(client):
    r = client.post("/api/auth/register", json={"org_name": "Empresa", "name": "Ana", "email": "a@x.com", "password": PASSWORD})
    assert r.status_code == 201
    assert "token" not in r.json()
    cookie = r.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE}=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    # o navegador usa o cookie automaticamente
    assert client.get("/api/auth/me").status_code == 200


def test_logout_clears_cookie(client):
    client.post("/api/auth/register", json={"org_name": "Empresa", "name": "Ana", "email": "a@x.com", "password": PASSWORD})
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_logout_everywhere_revokes_existing_tokens(client, auth):
    other_device = login(client, "ana@empresa.com")
    assert client.post("/api/auth/logout-all", headers=auth).status_code == 204
    assert client.get("/api/auth/me", headers=other_device).status_code == 401
    assert client.get("/api/auth/me", headers=auth).status_code == 401
    assert client.get("/api/auth/me", headers=login(client, "ana@empresa.com")).status_code == 200


def test_change_password(client, auth):
    r = client.put("/api/auth/password", json={"current_password": "errada!!!", "new_password": "nova-senha-456"}, headers=auth)
    assert r.status_code == 400
    r = client.put("/api/auth/password", json={"current_password": PASSWORD, "new_password": "nova-senha-456"}, headers=auth)
    assert r.status_code == 200
    new_session = bearer_from(client, r)
    assert client.get("/api/auth/me", headers=auth).status_code == 401  # sessão antiga caiu
    assert client.get("/api/auth/me", headers=new_session).status_code == 200
    assert client.post("/api/auth/login", json={"email": "ana@empresa.com", "password": PASSWORD}).status_code == 401
    login(client, "ana@empresa.com", "nova-senha-456")


def test_forged_and_expired_tokens_are_rejected(client, auth):
    now = datetime.now(timezone.utc)
    wrong_key = jwt.encode({"sub": "1", "ver": 0, "exp": now + timedelta(hours=1)}, "chave-falsa", algorithm="HS256")
    expired = jwt.encode({"sub": "1", "ver": 0, "exp": now - timedelta(seconds=1)}, settings.secret_key, algorithm="HS256")
    unsigned = jwt.encode({"sub": "1", "ver": 0, "exp": now + timedelta(hours=1)}, None, algorithm="none")
    for token in (wrong_key, expired, unsigned, "abc.def.ghi"):
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_password_rules(client):
    base = {"org_name": "Empresa", "name": "Ana", "email": "a@x.com"}
    assert client.post("/api/auth/register", json={**base, "password": "curta"}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "password": "ç" * 40}).status_code == 422  # 80 bytes
    assert client.post("/api/auth/register", json={**base, "password": " com-espaco "}).status_code == 422


def test_login_with_oversized_password_is_rejected_cleanly(client, auth):
    # bcrypt 5 lança erro para senhas com mais de 72 bytes; o login deve responder 401, nunca 500
    for email in ("ana@empresa.com", "ninguem@x.com"):
        r = client.post("/api/auth/login", json={"email": email, "password": "á" * 60})  # 120 bytes
        assert r.status_code == 401


# ---------- força bruta e enumeração ----------
def test_unknown_email_and_wrong_password_look_the_same(client, auth):
    a = client.post("/api/auth/login", json={"email": "ninguem@x.com", "password": "qualquer-coisa"})
    b = client.post("/api/auth/login", json={"email": "ana@empresa.com", "password": "qualquer-coisa"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_password_spraying_from_one_ip_is_blocked(client, auth):
    for i in range(20):
        client.post("/api/auth/login", json={"email": f"vitima{i}@x.com", "password": "123456789"})
    r = client.post("/api/auth/login", json={"email": "ana@empresa.com", "password": PASSWORD})
    assert r.status_code == 429


def test_register_is_rate_limited_per_ip(client):
    for i in range(5):
        r = client.post("/api/auth/register", json={"org_name": f"Emp {i}", "name": "Ana", "email": f"a{i}@x.com", "password": PASSWORD})
        assert r.status_code == 201
    r = client.post("/api/auth/register", json={"org_name": "Emp 6", "name": "Ana", "email": "a6@x.com", "password": PASSWORD})
    assert r.status_code == 429


def test_signup_closes_after_first_company(client, monkeypatch):
    monkeypatch.setattr(auth_router, "settings", dataclasses.replace(settings, open_signup=False))
    assert client.get("/api/auth/signup").json() == {"open": True}
    register(client)
    assert client.get("/api/auth/signup").json() == {"open": False}
    r = client.post("/api/auth/register", json={"org_name": "Intrusa", "name": "Eva", "email": "eva@x.com", "password": PASSWORD})
    assert r.status_code == 403


# ---------- CSRF ----------
def test_state_changing_requests_require_csrf_header(auth):
    with TestClient(app) as raw:  # cliente sem o cabeçalho, como um site malicioso faria
        r = raw.post("/api/employees", json={"name": "Invasor"}, headers=auth)
        assert r.status_code == 403
        r = raw.post("/api/auth/login", json={"email": "ana@empresa.com", "password": PASSWORD})
        assert r.status_code == 403
        assert raw.get("/api/dashboard", headers=auth).status_code == 200  # leitura continua normal


# ---------- permissões ----------
def test_member_cannot_delete_or_change_rules(client, auth):
    client.post("/api/users", json={"name": "Beto", "email": "beto@empresa.com", "password": PASSWORD}, headers=auth)
    member = login(client, "beto@empresa.com")
    emp = new_employee(client, member)  # membro pode cadastrar
    aso = type_id(client, member, "ASO periódico")
    doc = client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(30)}, headers=member).json()
    assert client.delete(f"/api/documents/{doc['id']}", headers=member).status_code == 403
    assert client.delete(f"/api/employees/{emp}", headers=member).status_code == 403
    assert client.delete(f"/api/document-types/{aso}", headers=member).status_code == 403
    assert client.post("/api/document-types", json={"name": "X tipo", "category": "empresa"}, headers=member).status_code == 403
    assert client.post("/api/users", json={"name": "Hacker", "email": "h@x.com", "password": PASSWORD, "role": "admin"}, headers=member).status_code == 403
    assert client.delete(f"/api/documents/{doc['id']}", headers=auth).status_code == 204


# ---------- cabeçalhos e limites ----------
def test_security_headers(client):
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert "script-src 'self'" in h["content-security-policy"]
    assert h["cache-control"] == "no-store"
    assert h["referrer-policy"] == "no-referrer"


def test_oversized_body_is_rejected_before_processing(client, auth):
    big = b"%PDF" + b"0" * ((settings.max_upload_mb + 2) * 1024 * 1024)
    alvara = type_id(client, auth, "Alvará de funcionamento")
    r = client.post("/api/documents", data={"type_id": alvara, "expiry_date": iso(30)},
                    files={"file": ("grande.pdf", big, "application/pdf")}, headers=auth)
    assert r.status_code == 413


@pytest.mark.skipif(not FRONTEND_DIST.is_dir(), reason="interface não compilada")
def test_spa_does_not_serve_files_outside_dist(client):
    for path in ("/..%2f..%2fbackend%2fapp%2fconfig.py", "/../../data/secret.key", "/%2e%2e/%2e%2e/data/secret.key"):
        r = client.get(path)
        assert "secret" not in r.text.lower() or "<!doctype html>" in r.text.lower()
        assert settings.secret_key not in r.text


# ---------- injeção ----------
def test_excel_export_neutralizes_formulas(client, auth):
    emp = new_employee(client, auth, name="=HYPERLINK(\"http://malicioso\",\"clique\")")
    client.post("/api/documents", data={
        "type_id": type_id(client, auth, "ASO periódico"), "employee_id": emp, "expiry_date": iso(5),
        "notes": "=cmd|' /C calc'!A0",
    }, headers=auth)
    r = client.get("/api/reports/documents.xlsx", headers=auth)
    ws = load_workbook(io.BytesIO(r.content)).active
    for cell in (ws["E4"], ws["I4"]):
        assert cell.value.startswith("=")
        assert cell.data_type == "s", "deveria ser texto, não fórmula"


def test_html_in_names_is_escaped_in_alert_email(client, auth, db):
    from email import message_from_bytes, policy

    from app.alerts import run_alerts

    emp = new_employee(client, auth, name="<script>alert(1)</script>")
    client.post("/api/documents", data={"type_id": type_id(client, auth, "CNH"), "employee_id": emp, "expiry_date": iso(3)}, headers=auth)
    run_alerts(db)
    eml = next(settings.outbox_dir.glob("*.eml"))
    html = message_from_bytes(eml.read_bytes(), policy=policy.default).get_body(preferencelist=("html",)).get_content()
    assert "<script>" not in html and "&lt;script&gt;" in html

import io
from datetime import date, timedelta

from openpyxl import load_workbook

from app import domain
from conftest import login, new_employee, register, type_id

TODAY = date.today()
PDF = b"%PDF-1.4\n%fake but valid header\n"


def iso(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


# ---------- conta ----------
def test_register_login_and_me(client):
    register(client)
    headers = login(client, "ANA@empresa.com")
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["user"]["role"] == "admin"
    assert me["org"]["alert_emails"] == ["ana@empresa.com"]
    assert me["org"]["alert_days"] == [30, 15, 7, 0]


def test_register_seeds_document_types(client, auth):
    names = {t["name"] for t in client.get("/api/document-types", headers=auth).json()}
    assert {"ASO periódico", "NR-35 (trabalho em altura)", "Alvará de funcionamento"} <= names


def test_duplicate_email_and_weak_password(client, auth):
    r = client.post("/api/auth/register", json={"org_name": "Outra", "name": "Yuri", "email": "ana@empresa.com", "password": "senha-forte-123"})
    assert r.status_code == 409
    r = client.post("/api/auth/register", json={"org_name": "Outra", "name": "Yuri", "email": "novo@x.com", "password": "123"})
    assert r.status_code == 422


def test_login_is_rate_limited(client, auth):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "ana@empresa.com", "password": "errada!!"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "ana@empresa.com", "password": "senha-forte-123"})
    assert r.status_code == 429


def test_requires_token(client):
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/dashboard", headers={"Authorization": "Bearer lixo"}).status_code == 401


def test_member_cannot_change_settings(client, auth):
    r = client.post("/api/users", json={"name": "Beto", "email": "beto@empresa.com", "password": "senha-forte-123"}, headers=auth)
    assert r.status_code == 201 and r.json()["role"] == "membro"
    member = login(client, "beto@empresa.com")
    assert client.post("/api/alerts/run", headers=member).status_code == 403
    assert client.put("/api/org", json={"name": "Hack", "alert_days": [1]}, headers=member).status_code == 403
    assert client.get("/api/dashboard", headers=member).status_code == 200


def test_update_org_settings(client, auth):
    r = client.put("/api/org", json={
        "name": "Nova Razão", "cnpj": "12.345.678/0001-90",
        "alert_emails": ["rh@empresa.com", "SST@empresa.com"], "alert_days": [7, 60, 7, 0],
    }, headers=auth)
    assert r.status_code == 200
    assert r.json()["alert_days"] == [60, 7, 0]
    assert r.json()["alert_emails"] == ["rh@empresa.com", "sst@empresa.com"]


# ---------- documentos ----------
def test_expiry_computed_from_issue_and_type_validity(client, auth):
    emp = new_employee(client, auth)
    r = client.post("/api/documents", data={
        "type_id": type_id(client, auth, "NR-35 (trabalho em altura)"), "employee_id": emp, "issue_date": "2026-01-31",
    }, headers=auth)
    assert r.status_code == 201, r.text
    assert r.json()["expiry_date"] == "2028-01-31"


def test_employee_document_requires_employee_and_company_doc_ignores_it(client, auth):
    emp = new_employee(client, auth)
    r = client.post("/api/documents", data={"type_id": type_id(client, auth, "ASO periódico"), "expiry_date": iso(100)}, headers=auth)
    assert r.status_code == 422
    r = client.post("/api/documents", data={
        "type_id": type_id(client, auth, "Alvará de funcionamento"), "employee_id": emp, "expiry_date": iso(100),
    }, headers=auth)
    assert r.status_code == 201 and r.json()["employee"] is None


def test_missing_dates_and_inverted_dates(client, auth):
    avcb = type_id(client, auth, "AVCB / CLCB (bombeiros)")  # sem validade padrão
    assert client.post("/api/documents", data={"type_id": avcb, "issue_date": iso(-10)}, headers=auth).status_code == 422
    r = client.post("/api/documents", data={"type_id": avcb, "issue_date": iso(0), "expiry_date": iso(-1)}, headers=auth)
    assert r.status_code == 422


def test_status_filters_and_dashboard(client, auth):
    emp = new_employee(client, auth)
    aso = type_id(client, auth, "ASO periódico")
    alvara = type_id(client, auth, "Alvará de funcionamento")
    client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(-2)}, headers=auth)
    client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(10)}, headers=auth)
    client.post("/api/documents", data={"type_id": alvara, "expiry_date": iso(200)}, headers=auth)

    vencidos = client.get("/api/documents?status=vencido", headers=auth).json()
    assert len(vencidos) == 1 and vencidos[0]["days_left"] == -2
    assert len(client.get("/api/documents?category=empresa", headers=auth).json()) == 1
    assert len(client.get("/api/documents?q=joão", headers=auth).json()) == 2

    d = client.get("/api/dashboard", headers=auth).json()
    assert d["totals"] == {"total": 3, "vencido": 1, "vencendo": 1, "em_dia": 1}
    assert [u["days_left"] for u in d["upcoming"]] == [-2, 10]
    assert d["employees_irregular"] == 1

    emps = client.get("/api/employees", headers=auth).json()
    assert emps[0]["expired_docs"] == 1 and emps[0]["expiring_docs"] == 1


def test_upload_download_and_signature_check(client, auth):
    alvara = type_id(client, auth, "Alvará de funcionamento")
    r = client.post("/api/documents", data={"type_id": alvara, "expiry_date": iso(90)},
                    files={"file": ("alvará 2026.pdf", PDF, "application/pdf")}, headers=auth)
    assert r.status_code == 201 and r.json()["has_file"]
    dl = client.get(f"/api/documents/{r.json()['id']}/file", headers=auth)
    assert dl.status_code == 200 and dl.content == PDF

    fake = client.post("/api/documents", data={"type_id": alvara, "expiry_date": iso(90)},
                       files={"file": ("virus.pdf", b"MZ\x90\x00", "application/pdf")}, headers=auth)
    assert fake.status_code == 415
    exe = client.post("/api/documents", data={"type_id": alvara, "expiry_date": iso(90)},
                      files={"file": ("x.exe", b"MZ", "application/octet-stream")}, headers=auth)
    assert exe.status_code == 415


def test_renew_archives_previous_document(client, auth):
    emp = new_employee(client, auth)
    aso = type_id(client, auth, "ASO periódico")
    old = client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(5)}, headers=auth).json()
    r = client.post(f"/api/documents/{old['id']}/renew", data={"issue_date": iso(0)}, headers=auth)
    assert r.status_code == 201, r.text
    assert r.json()["expiry_date"] == domain.add_months(TODAY, 12).isoformat()

    active = client.get("/api/documents", headers=auth).json()
    assert [d["id"] for d in active] == [r.json()["id"]]
    history = client.get(f"/api/documents?employee_id={emp}&include_archived=true", headers=auth).json()
    assert len(history) == 2
    assert client.post(f"/api/documents/{old['id']}/renew", data={"expiry_date": iso(900)}, headers=auth).status_code == 409


def test_organizations_are_isolated(client, auth):
    emp = new_employee(client, auth)
    doc = client.post("/api/documents", data={
        "type_id": type_id(client, auth, "ASO periódico"), "employee_id": emp, "expiry_date": iso(30),
    }, headers=auth).json()

    other = register(client, email="carlos@outra.com", org="Outra Ltda")
    assert client.get("/api/documents", headers=other).json() == []
    assert client.get("/api/employees", headers=other).json() == []
    assert client.get(f"/api/documents/{doc['id']}/file", headers=other).status_code == 404
    assert client.delete(f"/api/documents/{doc['id']}", headers=other).status_code == 404
    assert client.put(f"/api/employees/{emp}", json={"name": "Invadido"}, headers=other).status_code == 404
    # nem usando o tipo de documento de outra empresa
    r = client.post("/api/documents", data={"type_id": doc["type"]["id"], "expiry_date": iso(10)}, headers=other)
    assert r.status_code == 404


# ---------- colaboradores e tipos ----------
def test_csv_import_with_semicolon_and_accents(client, auth):
    csv_text = "Nome;Cargo;Setor;E-mail\nMaria José;Técnica de Segurança;SST;maria@x.com\n;;;\nMaria José;dup;;\nPedro;Operador;Produção;invalido\n"
    r = client.post("/api/employees/import", files={"file": ("lista.csv", csv_text.encode("cp1252"), "text/csv")}, headers=auth)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] == 1 and body["skipped"] == 2 and len(body["errors"]) == 1
    assert client.get("/api/employees", headers=auth).json()[0]["job_title"] == "Técnica de Segurança"


def test_delete_rules(client, auth):
    emp = new_employee(client, auth)
    aso = type_id(client, auth, "ASO periódico")
    client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(30)}, headers=auth)
    assert client.delete(f"/api/employees/{emp}", headers=auth).status_code == 409
    assert client.delete(f"/api/document-types/{aso}", headers=auth).status_code == 409
    r = client.post("/api/document-types", json={"name": "ASO periódico", "category": "colaborador"}, headers=auth)
    assert r.status_code == 409
    r = client.post("/api/document-types", json={"name": "Treinamento interno", "category": "colaborador", "validity_months": 6}, headers=auth)
    assert r.status_code == 201
    assert client.delete(f"/api/document-types/{r.json()['id']}", headers=auth).status_code == 204


def test_excel_report(client, auth):
    emp = new_employee(client, auth)
    client.post("/api/documents", data={"type_id": type_id(client, auth, "ASO periódico"), "employee_id": emp, "expiry_date": iso(-1)}, headers=auth)
    r = client.get("/api/reports/documents.xlsx", headers=auth)
    assert r.status_code == 200
    ws = load_workbook(io.BytesIO(r.content)).active
    assert ws["A3"].value == "Situação"
    assert ws["A4"].value == "Vencido" and ws["E4"].value == "João Silva"

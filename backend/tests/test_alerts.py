from datetime import date, timedelta
from email import message_from_bytes, policy

from app.alerts import run_alerts
from app.config import settings
from conftest import new_employee, type_id

TODAY = date.today()


def iso(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


def outbox():
    folder = settings.outbox_dir
    return sorted(folder.glob("*.eml")) if folder.exists() else []


def test_digest_email_is_written_in_simulation_mode(client, auth, db):
    emp = new_employee(client, auth)
    aso = type_id(client, auth, "ASO periódico")
    client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(-3)}, headers=auth)
    client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(10)}, headers=auth)
    client.post("/api/documents", data={"type_id": aso, "employee_id": emp, "expiry_date": iso(300)}, headers=auth)

    preview = client.get("/api/alerts/preview", headers=auth).json()
    assert [p["days_left"] for p in preview] == [-3, 10]

    r = client.post("/api/alerts/run", headers=auth).json()
    assert r == {"organizations": 1, "documents_alerted": 2, "emails": 1, "mode": "simulado", "errors": []}

    files = outbox()
    assert len(files) == 1
    msg = message_from_bytes(files[0].read_bytes(), policy=policy.default)
    assert msg["To"] == "ana@empresa.com"
    assert "1 vencido" in msg["Subject"]
    body = msg.get_body(preferencelist=("plain",)).get_content()
    assert "vencido há 3 dia(s)" in body and "vence em 10 dia(s)" in body

    log = client.get("/api/alerts/log", headers=auth).json()
    assert {(row["threshold_days"], row["status"]) for row in log} == {(0, "simulado"), (15, "simulado")}


def test_no_duplicate_alerts_and_next_milestone_fires(client, auth, db):
    emp = new_employee(client, auth)
    client.post("/api/documents", data={
        "type_id": type_id(client, auth, "ASO periódico"), "employee_id": emp, "expiry_date": iso(20),
    }, headers=auth)

    assert run_alerts(db, ref=TODAY).documents_alerted == 1        # marco 30
    assert run_alerts(db, ref=TODAY).documents_alerted == 0        # mesmo dia: nada
    assert run_alerts(db, ref=TODAY + timedelta(days=3)).documents_alerted == 0   # 17 dias: nada
    assert run_alerts(db, ref=TODAY + timedelta(days=5)).documents_alerted == 1   # 15 dias
    assert run_alerts(db, ref=TODAY + timedelta(days=25)).documents_alerted == 1  # vencido: 7 e 0 juntos, um aviso
    assert run_alerts(db, ref=TODAY + timedelta(days=40)).documents_alerted == 0
    assert len(outbox()) == 3


def test_changing_expiry_rearms_alerts(client, auth, db):
    emp = new_employee(client, auth)
    doc = client.post("/api/documents", data={
        "type_id": type_id(client, auth, "ASO periódico"), "employee_id": emp, "expiry_date": iso(5),
    }, headers=auth).json()
    assert run_alerts(db, ref=TODAY).documents_alerted == 1
    client.put(f"/api/documents/{doc['id']}", data={"expiry_date": iso(6)}, headers=auth)
    assert run_alerts(db, ref=TODAY).documents_alerted == 1


def test_without_recipients_nothing_is_marked_as_sent(client, auth, db):
    client.put("/api/org", json={"name": "Empresa Teste", "alert_emails": [], "alert_days": [30, 0]}, headers=auth)
    client.post("/api/documents", data={"type_id": type_id(client, auth, "Alvará de funcionamento"), "expiry_date": iso(3)}, headers=auth)
    r = run_alerts(db, ref=TODAY)
    assert r.documents_alerted == 0 and r.errors
    client.put("/api/org", json={"name": "Empresa Teste", "alert_emails": ["rh@x.com"], "alert_days": [30, 0]}, headers=auth)
    assert run_alerts(db, ref=TODAY).documents_alerted == 1

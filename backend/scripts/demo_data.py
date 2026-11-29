"""Cria uma empresa fictícia com colaboradores e documentos para demonstração.

Uso (na pasta backend):  .venv\\Scripts\\python scripts\\demo_data.py
Login da demonstração:   demo@example.com / demo12345
Todos os nomes são fictícios.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, create_tables  # noqa: E402
from app.models import Document, DocumentType, Employee, Organization, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.seed import seed_document_types  # noqa: E402

DEMO_EMAIL = "demo@example.com"  # example.com é reservado para exemplos (RFC 2606)
DEMO_PASSWORD = "demo12345"

EMPLOYEES = [
    ("Ana Beatriz Souza", "Técnica de Segurança", "SST"),
    ("Carlos Henrique Lima", "Eletricista", "Manutenção"),
    ("Fernanda Rocha", "Operadora de Empilhadeira", "Logística"),
    ("João Pedro Alves", "Montador", "Produção"),
    ("Mariana Costa", "Motorista", "Logística"),
    ("Rafael Nogueira", "Eletricista", "Manutenção"),
    ("Juliana Martins", "Auxiliar Administrativa", "Administrativo"),
    ("Lucas Ferreira", "Soldador", "Produção"),
]

# (colaborador ou None, tipo, dias até vencer a partir de hoje)
DOCUMENTS = [
    (0, "ASO periódico", 140), (0, "NR-35 (trabalho em altura)", 400),
    (1, "ASO periódico", -12), (1, "NR-10 (eletricidade)", 9),
    (2, "ASO periódico", 25), (2, "NR-11 (empilhadeira)", 210),
    (3, "ASO periódico", 300), (3, "NR-35 (trabalho em altura)", -3),
    (4, "CNH", 6), (4, "ASO periódico", 180),
    (5, "NR-10 (eletricidade)", 520), (5, "ASO periódico", 14),
    (6, "ASO periódico", 260),
    (7, "ASO periódico", 45), (7, "NR-33 (espaço confinado)", 0),
    (None, "Alvará de funcionamento", 22), (None, "AVCB / CLCB (bombeiros)", 610),
    (None, "Certificado digital A1", -1), (None, "Licença sanitária", 95),
    (None, "PGR (Programa de Gerenciamento de Riscos)", 330),
]


def main() -> None:
    create_tables()
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == DEMO_EMAIL)):
            print("A empresa de demonstração já existe.")
            return
        org = Organization(name="Metalúrgica Exemplo Ltda", cnpj="00.000.000/0001-00", alert_emails=DEMO_EMAIL)
        db.add(org)
        db.flush()
        db.add(User(org_id=org.id, name="Usuária Demo", email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD), role="admin"))
        seed_document_types(db, org.id)
        emps = [Employee(org_id=org.id, name=n, job_title=j, sector=s) for n, j, s in EMPLOYEES]
        db.add_all(emps)
        db.flush()
        types = {t.name: t for t in db.scalars(select(DocumentType).where(DocumentType.org_id == org.id))}
        today = date.today()
        for emp_idx, type_name, days in DOCUMENTS:
            t = types[type_name]
            expiry = today + timedelta(days=days)
            issue = expiry - timedelta(days=30 * (t.validity_months or 12))
            db.add(Document(
                org_id=org.id, type_id=t.id, employee_id=emps[emp_idx].id if emp_idx is not None else None,
                issue_date=issue, expiry_date=expiry,
            ))
        db.commit()
    print(f"Pronto! Entre com {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()

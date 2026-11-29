from __future__ import annotations

import csv
import io
from collections import Counter

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import domain
from ..db import get_db
from ..deps import admin_user, current_user
from ..models import Document, Employee, User
from ..schemas import EmployeeIn, EmployeeOut, ImportResult
from ..services import active_documents, get_owned, read_limited, today, warning_days

router = APIRouter(prefix="/api/employees", tags=["colaboradores"])

# cabeçalhos aceitos na importação (minúsculos, sem acento)
CSV_COLUMNS = {
    "nome": "name", "name": "name",
    "cargo": "job_title", "funcao": "job_title", "função": "job_title",
    "setor": "sector", "departamento": "sector",
    "email": "email", "e-mail": "email",
}


def _with_counts(db: Session, user: User, employees: list[Employee]) -> list[EmployeeOut]:
    ref, warn = today(), warning_days(user.org)
    totals: Counter[int] = Counter()
    expired: Counter[int] = Counter()
    expiring: Counter[int] = Counter()
    for doc in active_documents(db, user.org_id):
        if doc.employee_id is None:
            continue
        totals[doc.employee_id] += 1
        st = domain.status_for(doc.expiry_date, ref, warn)
        if st == domain.VENCIDO:
            expired[doc.employee_id] += 1
        elif st == domain.VENCENDO:
            expiring[doc.employee_id] += 1
    out = []
    for e in employees:
        item = EmployeeOut.model_validate(e)
        item.total_docs, item.expired_docs, item.expiring_docs = totals[e.id], expired[e.id], expiring[e.id]
        out.append(item)
    return out


@router.get("", response_model=list[EmployeeOut])
def list_employees(
    q: str | None = None,
    include_inactive: bool = False,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Employee).where(Employee.org_id == user.org_id)
    if not include_inactive:
        stmt = stmt.where(Employee.active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Employee.name.ilike(like) | Employee.sector.ilike(like) | Employee.job_title.ilike(like))
    return _with_counts(db, user, list(db.scalars(stmt.order_by(Employee.name))))


@router.post("", response_model=EmployeeOut, status_code=201)
def create_employee(data: EmployeeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    emp = Employee(org_id=user.org_id, **data.model_dump())
    db.add(emp)
    db.commit()
    return _with_counts(db, user, [emp])[0]


@router.put("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int, data: EmployeeIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    emp = get_owned(db, Employee, employee_id, user.org_id, "Colaborador")
    for k, v in data.model_dump().items():
        setattr(emp, k, v)
    db.commit()
    return _with_counts(db, user, [emp])[0]


@router.delete("/{employee_id}", status_code=204)
def delete_employee(employee_id: int, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    emp = get_owned(db, Employee, employee_id, user.org_id, "Colaborador")
    has_docs = db.scalar(select(func.count()).select_from(Document).where(Document.employee_id == emp.id))
    if has_docs:
        raise HTTPException(409, "Este colaborador tem documentos no histórico. Desative-o em vez de excluir.")
    db.delete(emp)
    db.commit()


@router.post("/import", response_model=ImportResult)
async def import_employees(
    file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)
):
    """Importa colaboradores de um CSV (separador ; ou ,) com colunas nome, cargo, setor, email."""
    raw = await read_limited(file, 2 * 1024 * 1024)
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(400, "Não foi possível ler o arquivo. Salve-o como CSV UTF-8.")

    try:
        dialect = csv.Sniffer().sniff(text[:2048], delimiters=";,")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    mapping = {h: CSV_COLUMNS.get((h or "").strip().lower()) for h in (reader.fieldnames or [])}
    if "name" not in mapping.values():
        raise HTTPException(400, "O CSV precisa de uma coluna 'nome'.")

    existing = {n.lower() for n in db.scalars(select(Employee.name).where(Employee.org_id == user.org_id))}
    created = skipped = 0
    errors: list[str] = []
    for line, row in enumerate(reader, start=2):
        values = {mapping[h]: (v or "").strip() or None for h, v in row.items() if h in mapping and mapping[h]}
        if not values.get("name"):
            skipped += 1
            continue
        if values["name"].lower() in existing:
            skipped += 1
            continue
        try:
            data = EmployeeIn(**values)
        except ValidationError as exc:
            errors.append(f"Linha {line}: {exc.errors()[0]['msg']}")
            continue
        db.add(Employee(org_id=user.org_id, **data.model_dump()))
        existing.add(data.name.lower())
        created += 1
    db.commit()
    return ImportResult(created=created, skipped=skipped, errors=errors[:20])

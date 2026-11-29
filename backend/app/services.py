"""Conversões e consultas compartilhadas entre as rotas."""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import domain
from .models import Document, Organization
from .schemas import DocTypeRef, DocumentOut, EmployeeRef, OrgOut


def today() -> date:
    """Ponto único para "hoje" (facilita testes)."""
    return date.today()


def as_utc(dt: datetime) -> datetime:
    """SQLite devolve datas sem fuso; elas foram gravadas em UTC, então marcamos isso explicitamente."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def warning_days(org: Organization) -> int:
    return max(org.alert_day_list)


def org_out(org: Organization) -> OrgOut:
    return OrgOut(
        id=org.id,
        name=org.name,
        cnpj=org.cnpj,
        alert_emails=org.alert_email_list,
        alert_days=org.alert_day_list,
    )


def document_out(doc: Document, ref_day: date, warn: int) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        type=DocTypeRef.model_validate(doc.type),
        employee=EmployeeRef.model_validate(doc.employee) if doc.employee else None,
        issue_date=doc.issue_date,
        expiry_date=doc.expiry_date,
        days_left=domain.days_left(doc.expiry_date, ref_day),
        status=domain.status_for(doc.expiry_date, ref_day, warn),
        notes=doc.notes,
        has_file=bool(doc.file_path),
        file_name=doc.file_name,
        archived=doc.archived,
        created_at=as_utc(doc.created_at),
    )


def active_documents(db: Session, org_id: int) -> list[Document]:
    stmt = select(Document).where(Document.org_id == org_id, Document.archived.is_(False))
    return list(db.scalars(stmt).unique())


async def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Lê o arquivo em blocos e para assim que passar do limite (não carrega um arquivo gigante inteiro)."""
    chunks: list[bytes] = []
    total = 0
    while chunk := await upload.read(256 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(413, f"Arquivo maior que {max_bytes // (1024 * 1024)} MB.")
        chunks.append(chunk)
    return b"".join(chunks)


def get_owned(db: Session, model, obj_id: int, org_id: int, label: str):
    """Busca um registro garantindo que ele pertence à organização do usuário (isolamento multiempresa)."""
    obj = db.get(model, obj_id)
    if not obj or obj.org_id != org_id:
        raise HTTPException(404, f"{label} não encontrado.")
    return obj

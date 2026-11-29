from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import domain
from ..config import settings
from ..db import get_db
from ..deps import admin_user, current_user
from ..models import AlertLog, Document, DocumentType, Employee, User
from ..schemas import DocumentOut
from ..services import document_out, get_owned, read_limited, today, warning_days

router = APIRouter(prefix="/api/documents", tags=["documentos"])

# assinatura dos primeiros bytes: não confiamos só na extensão
MAGIC = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}


def filter_documents(
    db: Session,
    user: User,
    *,
    status: str | None = None,
    type_id: int | None = None,
    employee_id: int | None = None,
    category: str | None = None,
    q: str | None = None,
    include_archived: bool = False,
) -> list[DocumentOut]:
    stmt = select(Document).join(Document.type).where(Document.org_id == user.org_id)
    if not include_archived:
        stmt = stmt.where(Document.archived.is_(False))
    if type_id:
        stmt = stmt.where(Document.type_id == type_id)
    if employee_id:
        stmt = stmt.where(Document.employee_id == employee_id)
    if category:
        stmt = stmt.where(DocumentType.category == category)
    ref, warn = today(), warning_days(user.org)
    docs = [document_out(d, ref, warn) for d in db.scalars(stmt.order_by(Document.expiry_date)).unique()]
    if status:
        docs = [d for d in docs if d.status == status]
    if q:
        needle = q.strip().lower()
        docs = [
            d for d in docs
            if needle in d.type.name.lower()
            or (d.employee and needle in d.employee.name.lower())
            or (d.notes and needle in d.notes.lower())
        ]
    return docs


@router.get("", response_model=list[DocumentOut])
def list_documents(
    status: str | None = None,
    type_id: int | None = None,
    employee_id: int | None = None,
    category: str | None = None,
    q: str | None = None,
    include_archived: bool = False,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return filter_documents(
        db, user, status=status, type_id=type_id, employee_id=employee_id,
        category=category, q=q, include_archived=include_archived,
    )


def _parse_date(value: str | None, field: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, f"Data inválida em '{field}'. Use o formato AAAA-MM-DD.") from None


def _resolve_dates(doc_type: DocumentType, issue: date | None, expiry: date | None) -> date:
    """Se a validade não vier, calcula pela emissão + validade padrão do tipo."""
    if expiry:
        if issue and expiry < issue:
            raise HTTPException(422, "A data de validade não pode ser anterior à emissão.")
        return expiry
    if issue and doc_type.validity_months:
        return domain.add_months(issue, doc_type.validity_months)
    raise HTTPException(
        422,
        "Informe a data de validade (ou a emissão, se o tipo tiver validade padrão em meses).",
    )


def _check_owner(db: Session, user: User, doc_type: DocumentType, employee_id: int | None) -> int | None:
    if doc_type.category == "colaborador":
        if not employee_id:
            raise HTTPException(422, f"'{doc_type.name}' é um documento de colaborador: escolha o colaborador.")
        get_owned(db, Employee, employee_id, user.org_id, "Colaborador")
        return employee_id
    return None  # documento da empresa não pertence a ninguém


async def _store_file(upload: UploadFile | None, org_id: int) -> tuple[str, str] | None:
    if upload is None or not upload.filename:
        return None
    ext = Path(upload.filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        raise HTTPException(415, "Formato não aceito. Envie PDF, PNG ou JPG.")
    data = await read_limited(upload, settings.max_upload_mb * 1024 * 1024)
    if not any(data.startswith(sig) for sig in MAGIC[ext]):
        raise HTTPException(415, "O conteúdo do arquivo não corresponde à extensão informada.")
    folder = settings.uploads_dir / str(org_id)
    folder.mkdir(parents=True, exist_ok=True)
    stored = folder / f"{uuid.uuid4().hex}{ext}"
    stored.write_bytes(data)
    original = Path(upload.filename).name[:200]
    return str(stored.relative_to(settings.data_dir).as_posix()), original


def _remove_file(rel_path: str | None) -> None:
    if rel_path:
        (settings.data_dir / rel_path).unlink(missing_ok=True)


def _out(db: Session, user: User, doc: Document) -> DocumentOut:
    db.refresh(doc)
    return document_out(doc, today(), warning_days(user.org))


@router.post("", response_model=DocumentOut, status_code=201)
async def create_document(
    type_id: int = Form(...),
    employee_id: int | None = Form(None),
    issue_date: str | None = Form(None),
    expiry_date: str | None = Form(None),
    notes: str | None = Form(None),
    file: UploadFile | None = File(None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    doc_type = get_owned(db, DocumentType, type_id, user.org_id, "Tipo de documento")
    owner = _check_owner(db, user, doc_type, employee_id)
    issue = _parse_date(issue_date, "emissão")
    expiry = _resolve_dates(doc_type, issue, _parse_date(expiry_date, "validade"))
    stored = await _store_file(file, user.org_id)
    doc = Document(
        org_id=user.org_id, type_id=doc_type.id, employee_id=owner, issue_date=issue,
        expiry_date=expiry, notes=(notes or "").strip() or None,
        file_path=stored[0] if stored else None, file_name=stored[1] if stored else None,
    )
    db.add(doc)
    db.commit()
    return _out(db, user, doc)


@router.put("/{doc_id}", response_model=DocumentOut)
async def update_document(
    doc_id: int,
    issue_date: str | None = Form(None),
    expiry_date: str | None = Form(None),
    notes: str | None = Form(None),
    remove_file: bool = Form(False),
    file: UploadFile | None = File(None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    doc = get_owned(db, Document, doc_id, user.org_id, "Documento")
    issue = _parse_date(issue_date, "emissão")
    expiry = _resolve_dates(doc.type, issue, _parse_date(expiry_date, "validade"))
    if expiry != doc.expiry_date:
        # nova validade = novo ciclo de avisos
        db.execute(delete(AlertLog).where(AlertLog.document_id == doc.id))
    doc.issue_date, doc.expiry_date = issue, expiry
    doc.notes = (notes or "").strip() or None
    stored = await _store_file(file, user.org_id)
    if stored or remove_file:
        _remove_file(doc.file_path)
        doc.file_path, doc.file_name = stored if stored else (None, None)
    db.commit()
    return _out(db, user, doc)


@router.post("/{doc_id}/renew", response_model=DocumentOut, status_code=201)
async def renew_document(
    doc_id: int,
    issue_date: str | None = Form(None),
    expiry_date: str | None = Form(None),
    notes: str | None = Form(None),
    file: UploadFile | None = File(None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Registra a renovação: cria o documento novo e arquiva o antigo (que fica no histórico)."""
    old = get_owned(db, Document, doc_id, user.org_id, "Documento")
    if old.archived:
        raise HTTPException(409, "Este documento já foi renovado.")
    issue = _parse_date(issue_date, "emissão")
    expiry = _resolve_dates(old.type, issue, _parse_date(expiry_date, "validade"))
    if expiry <= old.expiry_date:
        raise HTTPException(422, "A nova validade precisa ser posterior à validade atual.")
    stored = await _store_file(file, user.org_id)
    new = Document(
        org_id=user.org_id, type_id=old.type_id, employee_id=old.employee_id, issue_date=issue,
        expiry_date=expiry, notes=(notes or "").strip() or None,
        file_path=stored[0] if stored else None, file_name=stored[1] if stored else None,
    )
    old.archived = True
    db.add(new)
    db.commit()
    return _out(db, user, new)


@router.get("/{doc_id}/file")
def download_file(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = get_owned(db, Document, doc_id, user.org_id, "Documento")
    path = (settings.data_dir / doc.file_path).resolve() if doc.file_path else None
    if not path or not path.is_file() or settings.data_dir not in path.parents:
        raise HTTPException(404, "Este documento não tem arquivo anexado.")
    return FileResponse(path, filename=doc.file_name or path.name)


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: int, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    """Exclusão definitiva (apaga o anexo). Só administradores; para trocar um documento, use "renovar"."""
    doc = get_owned(db, Document, doc_id, user.org_id, "Documento")
    _remove_file(doc.file_path)
    db.delete(doc)
    db.commit()

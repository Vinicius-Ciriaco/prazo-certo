from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import admin_user, current_user
from ..models import Document, DocumentType, User
from ..schemas import DocTypeIn, DocTypeOut
from ..services import get_owned

router = APIRouter(prefix="/api/document-types", tags=["tipos de documento"])


def _usage(db: Session, org_id: int) -> Counter[int]:
    rows = db.execute(
        select(Document.type_id, func.count())
        .where(Document.org_id == org_id, Document.archived.is_(False))
        .group_by(Document.type_id)
    )
    return Counter(dict(rows.all()))


def _out(t: DocumentType, usage: Counter[int]) -> DocTypeOut:
    item = DocTypeOut.model_validate(t)
    item.in_use = usage[t.id]
    return item


@router.get("", response_model=list[DocTypeOut])
def list_types(user: User = Depends(current_user), db: Session = Depends(get_db)):
    usage = _usage(db, user.org_id)
    types = db.scalars(
        select(DocumentType).where(DocumentType.org_id == user.org_id).order_by(DocumentType.category, DocumentType.name)
    )
    return [_out(t, usage) for t in types]


def _save(db: Session, t: DocumentType) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe um tipo de documento com este nome.") from None


@router.post("", response_model=DocTypeOut, status_code=201)
def create_type(data: DocTypeIn, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    t = DocumentType(org_id=user.org_id, **data.model_dump())
    db.add(t)
    _save(db, t)
    return _out(t, Counter())


@router.put("/{type_id}", response_model=DocTypeOut)
def update_type(type_id: int, data: DocTypeIn, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    t = get_owned(db, DocumentType, type_id, user.org_id, "Tipo de documento")
    usage = _usage(db, user.org_id)
    if data.category != t.category and usage[t.id]:
        raise HTTPException(409, "Não é possível mudar a categoria de um tipo que já tem documentos.")
    for k, v in data.model_dump().items():
        setattr(t, k, v)
    _save(db, t)
    return _out(t, usage)


@router.delete("/{type_id}", status_code=204)
def delete_type(type_id: int, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    t = get_owned(db, DocumentType, type_id, user.org_id, "Tipo de documento")
    used = db.scalar(select(func.count()).select_from(Document).where(Document.type_id == t.id))
    if used:
        raise HTTPException(409, "Este tipo tem documentos cadastrados (inclusive no histórico) e não pode ser excluído.")
    db.delete(t)
    db.commit()

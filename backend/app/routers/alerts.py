from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import alerts
from ..config import settings
from ..db import get_db
from ..deps import admin_user, current_user
from ..models import AlertLog, User
from ..schemas import AlertLogOut, AlertRunOut, DocumentOut
from ..services import as_utc, document_out, today, warning_days

router = APIRouter(prefix="/api/alerts", tags=["alertas"])

SKIPPED = "marco já ultrapassado"


@router.get("/log", response_model=list[AlertLogOut])
def alert_log(limit: int = 100, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(AlertLog)
        .where(AlertLog.org_id == user.org_id, (AlertLog.detail.is_(None)) | (AlertLog.detail != SKIPPED))
        .order_by(AlertLog.sent_at.desc(), AlertLog.id.desc())
        .limit(min(limit, 500))
    ).unique()
    out = []
    for r in rows:
        who = r.document.employee.name if r.document.employee else "Empresa"
        out.append(AlertLogOut(
            id=r.id, document_id=r.document_id, document_label=f"{r.document.type.name} — {who}",
            threshold_days=r.threshold_days, days_left=r.days_left, recipients=r.recipients,
            status=r.status, detail=r.detail, sent_at=as_utc(r.sent_at),
        ))
    return out


@router.get("/preview", response_model=list[DocumentOut])
def preview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """O que entraria no próximo e-mail se a rotina rodasse agora."""
    ref, warn = today(), warning_days(user.org)
    return [document_out(p.document, ref, warn) for p in alerts.pending_for_org(db, user.org, ref)]


@router.post("/run", response_model=AlertRunOut)
def run_now(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    r = alerts.run_alerts(db, ref=today(), org_id=user.org_id)
    return AlertRunOut(
        organizations=r.organizations, documents_alerted=r.documents_alerted, emails=r.emails,
        mode="smtp" if settings.smtp_configured else "simulado", errors=r.errors,
    )

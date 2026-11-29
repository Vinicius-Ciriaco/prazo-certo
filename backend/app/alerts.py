"""Rotina de alertas: um e-mail-resumo por empresa com o que vence ou já venceu.

* Cada documento recebe no máximo um aviso por marco (ex.: 30, 15, 7 e 0 dias), registrado em AlertLog.
* Sem SMTP configurado, o e-mail é gravado em data/outbox/*.eml ("modo simulação") — útil para demonstração.
* Roda todo dia no horário configurado e também ao iniciar o servidor (se o PC estava desligado no
  horário, os avisos não se perdem; o registro impede duplicidade).
"""
from __future__ import annotations

import html
import logging
import smtplib
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import domain
from .config import settings
from .models import AlertLog, Document, Organization

log = logging.getLogger("prazocerto.alerts")


@dataclass
class PendingAlert:
    document: Document
    days_left: int
    threshold: int
    to_register: list[int]

    @property
    def label(self) -> str:
        who = self.document.employee.name if self.document.employee else "Empresa"
        return f"{self.document.type.name} — {who}"


@dataclass
class RunResult:
    organizations: int = 0
    documents_alerted: int = 0
    emails: int = 0
    errors: list[str] | None = None

    def __post_init__(self):
        self.errors = self.errors or []


def pending_for_org(db: Session, org: Organization, ref: date) -> list[PendingAlert]:
    thresholds = org.alert_day_list
    docs = db.scalars(
        select(Document).where(Document.org_id == org.id, Document.archived.is_(False))
    ).unique()
    sent_rows = db.execute(
        select(AlertLog.document_id, AlertLog.threshold_days).where(AlertLog.org_id == org.id)
    ).all()
    sent: dict[int, set[int]] = {}
    for doc_id, t in sent_rows:
        sent.setdefault(doc_id, set()).add(t)

    pending = []
    for doc in docs:
        left = domain.days_left(doc.expiry_date, ref)
        threshold, to_register = domain.due_threshold(left, thresholds, sent.get(doc.id, set()))
        if threshold is not None:
            pending.append(PendingAlert(doc, left, threshold, to_register))
    return sorted(pending, key=lambda p: p.days_left)


def _describe(left: int) -> str:
    if left < 0:
        return f"vencido há {-left} dia(s)"
    if left == 0:
        return "vence HOJE"
    return f"vence em {left} dia(s)"


def build_email(org: Organization, items: list[PendingAlert], ref: date) -> EmailMessage:
    expired = sum(1 for i in items if i.days_left < 0)
    msg = EmailMessage()
    msg["Subject"] = f"[PrazoCerto] {len(items)} documento(s) exigem atenção" + (f" — {expired} vencido(s)" if expired else "")
    msg["From"] = settings.smtp_from or "prazocerto@localhost"
    msg["To"] = ", ".join(org.alert_email_list)

    lines = [f"Olá! Resumo de {ref:%d/%m/%Y} para {org.name}:", ""]
    rows = []
    for i in items:
        lines.append(f"- {i.label}: {_describe(i.days_left)} (validade {i.document.expiry_date:%d/%m/%Y})")
        color = "#b03a2e" if i.days_left < 0 else "#b26a00"
        rows.append(
            f"<tr><td style='padding:6px 10px'>{html.escape(i.document.type.name)}</td>"
            f"<td style='padding:6px 10px'>{html.escape(i.document.employee.name if i.document.employee else 'Empresa')}</td>"
            f"<td style='padding:6px 10px'>{i.document.expiry_date:%d/%m/%Y}</td>"
            f"<td style='padding:6px 10px;color:{color};font-weight:bold'>{_describe(i.days_left)}</td></tr>"
        )
    lines += ["", "Acesse o PrazoCerto para renovar e anexar os novos documentos."]
    msg.set_content("\n".join(lines))
    msg.add_alternative(
        f"""<div style="font-family:Arial,sans-serif;color:#1d2733">
<h2 style="color:#1f3a5f;margin:0 0 8px">PrazoCerto</h2>
<p>Resumo de {ref:%d/%m/%Y} para <b>{html.escape(org.name)}</b>:</p>
<table style="border-collapse:collapse;font-size:14px" border="1" bordercolor="#d5dce6">
<tr style="background:#eaf1fa"><th style="padding:6px 10px">Documento</th><th style="padding:6px 10px">Colaborador</th>
<th style="padding:6px 10px">Validade</th><th style="padding:6px 10px">Situação</th></tr>
{''.join(rows)}
</table>
<p style="color:#5a6b7d;font-size:12px">Você recebe este aviso por estar na lista de alertas da empresa.</p>
</div>""",
        subtype="html",
    )
    return msg


def deliver(msg: EmailMessage) -> str:
    """Envia por SMTP ou grava em outbox. Retorna o status registrado."""
    if not settings.smtp_configured:
        settings.outbox_dir.mkdir(parents=True, exist_ok=True)
        # uuid evita colisão: o relógio do Windows pode repetir o mesmo microssegundo
        path = settings.outbox_dir / f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}.eml"
        path.write_bytes(bytes(msg))
        return "simulado"
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        if settings.smtp_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)
    return "enviado"


def run_alerts(db: Session, ref: date | None = None, org_id: int | None = None) -> RunResult:
    ref = ref or date.today()
    result = RunResult()
    stmt = select(Organization)
    if org_id is not None:
        stmt = stmt.where(Organization.id == org_id)
    for org in db.scalars(stmt):
        result.organizations += 1
        items = pending_for_org(db, org, ref)
        if not items:
            continue
        recipients = org.alert_email_list
        if not recipients:
            # não registra: assim que alguém cadastrar um e-mail, os avisos pendentes saem
            result.errors.append(f"{org.name}: nenhum e-mail de alerta configurado.")
            continue
        try:
            status, detail = deliver(build_email(org, items, ref)), None
            result.emails += 1
        except (OSError, smtplib.SMTPException) as exc:
            # não registra: o aviso será tentado de novo na próxima execução
            log.exception("Falha ao enviar alertas da organização %s", org.id)
            result.errors.append(f"{org.name}: {exc}")
            continue
        for item in items:
            for t in item.to_register:
                db.add(AlertLog(
                    org_id=org.id, document_id=item.document.id, threshold_days=t,
                    days_left=item.days_left, recipients=", ".join(recipients),
                    status=status, detail=detail if t == item.threshold else "marco já ultrapassado",
                ))
            result.documents_alerted += 1
        db.commit()
    return result

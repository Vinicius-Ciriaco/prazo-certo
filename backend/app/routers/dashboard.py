from __future__ import annotations

import io
from datetime import datetime

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import domain
from ..db import get_db
from ..deps import current_user
from ..models import Employee, User
from ..schemas import DashboardOut, Totals, TypeBreakdown
from ..services import active_documents, document_out, today, warning_days
from .documents import filter_documents

router = APIRouter(prefix="/api", tags=["painel e relatórios"])

STATUS_LABEL = {domain.VENCIDO: "Vencido", domain.VENCENDO: "Vencendo", domain.EM_DIA: "Em dia"}
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def neutralize_formula(cell) -> None:
    """Injeção de fórmula (CSV/Excel injection): um texto digitado como "=HYPERLINK(...)" viraria
    fórmula executável ao abrir a planilha. Forçamos o tipo texto para ser exibido literalmente."""
    if isinstance(cell.value, str) and cell.value.startswith(FORMULA_START):
        cell.data_type = "s"
STATUS_FILL = {domain.VENCIDO: "F8D7DA", domain.VENCENDO: "FFF3CD", domain.EM_DIA: "D1E7DD"}


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ref, warn = today(), warning_days(user.org)
    docs = [document_out(d, ref, warn) for d in active_documents(db, user.org_id)]
    counts = {domain.VENCIDO: 0, domain.VENCENDO: 0, domain.EM_DIA: 0}
    by_type: dict[int, TypeBreakdown] = {}
    irregular: set[int] = set()
    for d in docs:
        counts[d.status] += 1
        row = by_type.setdefault(d.type.id, TypeBreakdown(type_id=d.type.id, name=d.type.name, vencido=0, vencendo=0, em_dia=0))
        setattr(row, d.status, getattr(row, d.status) + 1)
        if d.status == domain.VENCIDO and d.employee:
            irregular.add(d.employee.id)

    urgent = sorted((d for d in docs if d.status != domain.EM_DIA), key=lambda d: d.days_left)
    employees_total = len(db.scalars(select(Employee.id).where(Employee.org_id == user.org_id, Employee.active.is_(True))).all())
    return DashboardOut(
        today=ref,
        warning_days=warn,
        totals=Totals(total=len(docs), **counts),
        upcoming=urgent[:10],
        by_type=sorted(by_type.values(), key=lambda r: (-r.vencido, -r.vencendo, r.name)),
        employees_total=employees_total,
        employees_irregular=len(irregular),
    )


@router.get("/reports/documents.xlsx")
def export_excel(
    status: str | None = None,
    type_id: int | None = None,
    employee_id: int | None = None,
    category: str | None = None,
    q: str | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Planilha para auditoria/fiscalização, com os mesmos filtros da tela de documentos."""
    docs = filter_documents(db, user, status=status, type_id=type_id, employee_id=employee_id, category=category, q=q)
    wb = Workbook()
    ws = wb.active
    ws.title = "Documentos"
    ws.append([f"{user.org.name} — situação dos documentos em {today():%d/%m/%Y}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    header = ["Situação", "Dias restantes", "Documento", "Categoria", "Colaborador", "Emissão", "Validade", "Arquivo", "Observações"]
    ws.append(header)
    for cell in ws[3]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")

    for d in docs:
        ws.append([
            STATUS_LABEL[d.status], d.days_left, d.type.name, d.type.category.capitalize(),
            d.employee.name if d.employee else "— (empresa)",
            d.issue_date.strftime("%d/%m/%Y") if d.issue_date else "",
            d.expiry_date.strftime("%d/%m/%Y"), "Sim" if d.has_file else "Não", d.notes or "",
        ])
        for cell in ws[ws.max_row]:
            neutralize_formula(cell)
        ws.cell(row=ws.max_row, column=1).fill = PatternFill("solid", fgColor=STATUS_FILL[d.status])

    widths = [12, 15, 34, 14, 28, 12, 12, 9, 40]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:I{max(ws.max_row, 3)}"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    name = f"prazocerto_documentos_{datetime.now():%Y%m%d}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )

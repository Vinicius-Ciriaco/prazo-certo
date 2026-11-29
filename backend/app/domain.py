"""Regras de negócio puras (sem banco): datas, situação e marcos de alerta."""
from __future__ import annotations

import calendar
from datetime import date

VENCIDO = "vencido"
VENCENDO = "vencendo"
EM_DIA = "em_dia"


def add_months(d: date, months: int) -> date:
    """Soma meses mantendo o dia; se o mês não tiver o dia (31/02), usa o último dia do mês."""
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def days_left(expiry: date, today: date) -> int:
    return (expiry - today).days


def status_for(expiry: date, today: date, warning_days: int) -> str:
    """Vencido: data já passou. Vencendo: dentro da janela do maior marco de aviso. Em dia: o resto."""
    left = days_left(expiry, today)
    if left < 0:
        return VENCIDO
    if left <= warning_days:
        return VENCENDO
    return EM_DIA


def due_threshold(left: int, thresholds: list[int], already_sent: set[int]) -> tuple[int | None, list[int]]:
    """Decide qual marco de aviso disparar agora.

    Devolve (marco_a_avisar, marcos_a_registrar). Se um documento é cadastrado já com 5 dias restantes,
    os marcos 30, 15 e 7 foram todos cruzados: avisamos uma vez só (pelo menor, o mais urgente) e
    registramos todos, para que nenhum deles dispare depois.
    """
    crossed = [t for t in thresholds if left <= t]
    pending = [t for t in crossed if t not in already_sent]
    if not pending:
        return None, []
    return min(crossed), pending

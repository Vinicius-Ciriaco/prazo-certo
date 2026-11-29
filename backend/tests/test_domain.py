from datetime import date

from app import domain


def test_add_months_handles_short_months_and_leap_years():
    assert domain.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert domain.add_months(date(2027, 2, 28), 12) == date(2028, 2, 28)
    assert domain.add_months(date(2028, 2, 29), 12) == date(2029, 2, 28)
    assert domain.add_months(date(2026, 11, 15), 24) == date(2028, 11, 15)
    assert domain.add_months(date(2026, 12, 10), 1) == date(2027, 1, 10)


def test_status_boundaries():
    today = date(2026, 6, 1)
    assert domain.status_for(date(2026, 5, 31), today, 30) == domain.VENCIDO
    assert domain.status_for(date(2026, 6, 1), today, 30) == domain.VENCENDO  # vence hoje
    assert domain.status_for(date(2026, 7, 1), today, 30) == domain.VENCENDO  # exatamente 30 dias
    assert domain.status_for(date(2026, 7, 2), today, 30) == domain.EM_DIA


def test_due_threshold_fires_once_per_milestone():
    t = [30, 15, 7, 0]
    assert domain.due_threshold(40, t, set()) == (None, [])
    assert domain.due_threshold(30, t, set()) == (30, [30])
    assert domain.due_threshold(20, t, {30}) == (None, [])
    assert domain.due_threshold(15, t, {30}) == (15, [15])


def test_due_threshold_collapses_crossed_milestones():
    # cadastrado com 5 dias restantes: um aviso só, e 30/15/7 ficam registrados
    assert domain.due_threshold(5, [30, 15, 7, 0], set()) == (7, [30, 15, 7])
    # já vencido e nunca avisado
    assert domain.due_threshold(-3, [30, 15, 7, 0], set()) == (0, [30, 15, 7, 0])

"""Tipos de documento sugeridos ao criar uma empresa.

As validades são pontos de partida comuns e PODEM variar (ex.: periodicidade do ASO depende do PCMSO,
validade do AVCB depende do município/risco). O usuário ajusta tudo em "Tipos de documento".
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from .models import DocumentType

DEFAULT_TYPES: list[tuple[str, str, int | None, str]] = [
    # (nome, categoria, validade em meses, descrição)
    ("ASO periódico", "colaborador", 12, "Atestado de Saúde Ocupacional. Periodicidade definida no PCMSO."),
    ("NR-35 (trabalho em altura)", "colaborador", 24, "Reciclagem bienal."),
    ("NR-10 (eletricidade)", "colaborador", 24, "Reciclagem bienal."),
    ("NR-33 (espaço confinado)", "colaborador", 12, "Reciclagem anual."),
    ("NR-11 (empilhadeira)", "colaborador", None, "Defina conforme o programa de treinamento da empresa."),
    ("CNH", "colaborador", None, "Informe a data de validade impressa no documento."),
    ("Alvará de funcionamento", "empresa", 12, "Prazo varia por município."),
    ("AVCB / CLCB (bombeiros)", "empresa", None, "Validade varia por estado e área/risco da edificação."),
    ("Licença sanitária", "empresa", 12, "Prazo varia por município."),
    ("Certificado digital A1", "empresa", 12, "Certificado A1 costuma valer 12 meses."),
    ("PGR (Programa de Gerenciamento de Riscos)", "empresa", 24, "Revisão periódica do inventário de riscos."),
]


def seed_document_types(db: Session, org_id: int) -> None:
    for name, category, months, desc in DEFAULT_TYPES:
        db.add(DocumentType(org_id=org_id, name=name, category=category, validity_months=months, description=desc))

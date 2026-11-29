"""Gera as imagens do README a partir da empresa de demonstração (dados fictícios).

Pré-requisitos (uma vez):  .venv\\Scripts\\pip install playwright
Uso: com o servidor rodando (iniciar.bat) e os dados de demonstração criados (scripts/demo_data.py):
    .venv\\Scripts\\python scripts\\capturar_telas.py
Usa o Microsoft Edge já instalado no Windows (não baixa navegador).
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.demo_data import DEMO_EMAIL, DEMO_PASSWORD  # noqa: E402

BASE = "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parents[2] / "docs" / "screenshots"

PAGES = [
    ("painel", "/"),
    ("documentos", "/documentos"),
    ("colaboradores", "/colaboradores"),
    ("alertas", "/alertas"),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5, locale="pt-BR")

        page.goto(BASE)
        page.wait_for_selector("input[type=email]")
        page.screenshot(path=OUT / "login.png")

        page.fill("input[type=email]", DEMO_EMAIL)
        page.fill("input[type=password]", DEMO_PASSWORD)
        page.click("button.btn-primary")
        page.wait_for_selector(".kpis")

        for name, path in PAGES:
            page.goto(BASE + path)
            page.wait_for_load_state("networkidle")
            page.screenshot(path=OUT / f"{name}.png")

        # formulário de renovação aberto sobre a lista de vencidos
        page.goto(BASE + "/documentos?status=vencido")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Renovar").first.click()
        page.wait_for_selector(".modal")
        page.screenshot(path=OUT / "renovacao.png")

        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(BASE + "/")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=OUT / "celular.png")
        browser.close()
    print(f"Imagens salvas em {OUT}")


if __name__ == "__main__":
    main()

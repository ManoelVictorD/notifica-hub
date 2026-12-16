"""Elevação onda 8 (16/12/2026): guarda anti-innerHTML dinâmico na demo e
anti-monolito de UI (arquivo de código de UI >800 linhas reprova).
Pausa de design: nenhum arquivo de interface foi alterado nesta onda.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DEMO = RAIZ / "demo"


def _arquivos_ui() -> list[Path]:
    return [p for p in sorted(DEMO.rglob("*")) if p.is_file() and p.suffix in (".js", ".html")]


def test_sem_innerhtml_dinamico_na_demo() -> None:
    for arquivo in _arquivos_ui():
        codigo = arquivo.read_text(encoding="utf-8")
        assert not re.search(r"\.(innerHTML|outerHTML)\s*\+?=", codigo), arquivo
        assert not re.search(r"document\.write\s*\(", codigo), arquivo


def test_sem_monolito_de_ui_na_demo() -> None:
    for arquivo in _arquivos_ui():
        linhas = len(arquivo.read_text(encoding="utf-8").splitlines())
        assert linhas <= 800, arquivo


def test_frescor_demo_data_dentro_da_revisao_declarada() -> None:
    """Frescor (A87): demo-data.json declara atualizado_em/proxima_revisao_em;
    vencida a revisão, a suíte reprova até a demo ser revisada."""
    import json
    from datetime import date

    dados = json.loads((DEMO / "demo-data.json").read_text(encoding="utf-8"))
    hoje = date.today().isoformat()
    assert dados["meta"]["atualizado_em"] <= hoje
    assert dados["meta"]["proxima_revisao_em"] >= hoje

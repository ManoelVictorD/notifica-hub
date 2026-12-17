"""Testes da demo estática (A6/A7/A39) — o que vai para o GitHub Pages."""

from __future__ import annotations

import json
import re
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent / "demo"


def test_demo_data_valido():
    data = json.loads((DEMO / "demo-data.json").read_text(encoding="utf-8"))
    assert data["estatisticas"]["total"] > 0
    assert set(data["estatisticas"]["por_status"]) == {"queued", "sending", "sent", "retry", "dead"}
    assert set(data["estatisticas"]["por_canal"]) == {"email", "whatsapp", "telegram"}
    assert data["auditoria"]["integra"] is True
    assert len(data["mensagens"]) >= 1
    assert len(data["fila"]) >= 1


def test_demo_sem_recurso_externo_e_sem_console():
    html = (DEMO / "index.html").read_text(encoding="utf-8")
    js = (DEMO / "app.js").read_text(encoding="utf-8")
    css = (DEMO / "styles.css").read_text(encoding="utf-8")
    # Nenhum http:// fora localhost (A6 permite http://127.0.0.1 local).
    http_ocorrencias = re.findall(r"http://[^\s\"'<>]+", html)
    assert all(
        u.startswith("http://127.0.0.1") or u.startswith("http://localhost")
        for u in http_ocorrencias
    ), f"http:// fora de localhost: {http_ocorrencias}"
    assert "http://" not in js
    # As únicas URLs https no HTML são o link do repositório e o exemplo
    # de curl (SEU-SERVIDOR) — nenhum recurso externo é carregado.
    urls = set(re.findall(r"https://[^\s\"'<>]+", html))
    assert urls <= {
        "https://github.com/ManoelVictorD/notifica-hub",
        "https://github.com/ManoelVictorD/notifica-hub.git",
        "https://SEU-SERVIDOR/v1/enviar",
    }, f"URLs https inesperadas: {urls}"
    assert re.search(r'<script[^>]+src="http', html) is None
    assert re.search(r'<link[^>]+href="http', html) is None
    assert "console." not in js
    assert "console." not in html
    assert "frame-ancestors" not in html  # diretiva só por header (A39)
    assert "Content-Security-Policy" in html
    assert 'rel="icon"' in html  # sem favicon o navegador pede /favicon.ico (404 no console)
    frame_buster = (DEMO / "frame-buster.js").read_text(encoding="utf-8")
    assert "window.top" in frame_buster  # frame-buster externo (sem inline)
    assert "<script>" not in html  # nenhum script inline (CSP script-src 'self')
    assert "#3B0764" in css  # violeta-escuro (identidade própria)
    assert "#F5F3FF" in css  # lilás-claro
    assert "#047857" in css  # verde (tom AA, axe 17/12)
    assert "#0A1628" not in css  # nunca a paleta da Armadaine
    assert "#00D4B8" not in css
    assert "#FFB020" not in css


def test_security_txt_existe():
    path = DEMO / ".well-known" / "security.txt"
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "Contact:" in text
    assert "Expires:" in text
    assert "pt" in text.lower()

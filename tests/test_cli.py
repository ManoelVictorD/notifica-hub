"""Testes da CLI (`python -m notifica_hub <comando>`).

Regressão (11/12): o `__main__.py` antigo subia o servidor direto e
ignorava os argumentos — `python -m notifica_hub estatisticas` travava
o CI subindo o uvicorn em vez de imprimir as estatísticas. Estes
testes rodam o módulo de verdade, com timeout, e reprovam se o
comando não terminar.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 20


def _env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["NOTIFICA_API_KEY"] = "chave-de-teste-1234567890abcdef"
    env["NOTIFICA_DB_PATH"] = str(tmp_path / "cli-test.db")
    env["NOTIFICA_WORKER_MODE"] = "sync"
    # Garante que o pacote do repo seja importável no subprocesso.
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return env


def _run_cli(tmp_path: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "notifica_hub", *argv],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        env=_env(tmp_path),
        cwd=REPO_ROOT,
    )


def test_cli_estatisticas_termina(tmp_path: Path) -> None:
    result = _run_cli(tmp_path, "estatisticas")
    assert result.returncode == 0, result.stderr
    assert "total: 0" in result.stdout
    assert "auditoria: íntegra" in result.stdout


def test_cli_verificar_auditoria_termina(tmp_path: Path) -> None:
    result = _run_cli(tmp_path, "verificar-auditoria")
    assert result.returncode == 0, result.stderr
    assert '"ok": true' in result.stdout


def test_modulo_despacha_para_a_cli(tmp_path: Path) -> None:
    """`python -m notifica_hub --help` é a CLI, não o servidor."""
    result = _run_cli(tmp_path, "--help")
    assert result.returncode == 0, result.stderr
    assert "servidor" in result.stdout
    assert "estatisticas" in result.stdout


@pytest.mark.parametrize("comando", ["estatisticas", "verificar-auditoria"])
def test_cli_nao_sobe_servidor(tmp_path: Path, comando: str) -> None:
    """Nenhum comando que não seja `servidor` pode subir o uvicorn."""
    result = _run_cli(tmp_path, comando)
    assert "Uvicorn running" not in result.stdout
    assert "Uvicorn running" not in result.stderr

"""Alvo de fuzzing (A46) — Atheris sobre as entradas não confiáveis.

Fuzza três superfícies que processam dado externo:
1. render() de modelo Jinja2 (variável e modelo vindos do chamador);
2. validate_recipient_for_channel() (destinatário vindo do chamador);
3. a canonicalização JSON da auditoria (hash chain).

Uso local: pip install atheris && python fuzz/fuzz_target.py fuzz/corpus -max_total_time=60
Uso no CI: .github/workflows/fuzz.yml (corrida curta de 60 s).
"""

from __future__ import annotations

import sys

import atheris

sys.path.insert(0, "src")

from notifica_hub import audit as audit_log  # noqa: E402
from notifica_hub.channels.base import validate_recipient_for_channel  # noqa: E402
from notifica_hub.templates import TemplateError, render  # noqa: E402


def test_one_input(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    choice = fdp.ConsumeIntInRange(0, 2)
    text = fdp.ConsumeUnicodeNoSurrogates(200)
    channel = fdp.ConsumeUnicodeNoSurrogates(20)
    if choice == 0:
        # Modelo + variáveis arbitrárias: nunca pode travar nem executar código.
        variables = {"nome": text[:50], "empresa": text[:50]}
        try:
            render(text, variables)
        except TemplateError:
            pass  # modelo recusado sem executar codigo: desfecho esperado
        except Exception as exc:  # noqa: BLE001 — qualquer outra exceção é bug
            raise AssertionError(f"render() levantou {type(exc).__name__}: {exc}") from exc
    elif choice == 1:
        try:
            validate_recipient_for_channel(
                channel if channel in ("email", "whatsapp", "telegram") else "email", text
            )
        except Exception as exc:  # noqa: BLE001
            raise AssertionError(f"validate levantou {type(exc).__name__}: {exc}") from exc
    else:
        # Canonicalização: sempre produz string determinística.
        payload = {"ts": 1.0, "actor": text, "action": "teste", "message_id": None, "details": {}}
        first = audit_log._canonical(payload)
        second = audit_log._canonical(payload)
        if first != second:
            raise AssertionError("canonicalização não determinística")


def main() -> None:
    atheris.Setup(sys.argv, test_one_input, enable_python_coverage=True)
    atheris.Fuzz()


if __name__ == "__main__":
    main()

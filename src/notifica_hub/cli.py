"""CLI do notifica-hub — demonstração local sem servidor externo.

Comandos:
- servidor ......... sobe a API em http://127.0.0.1:8000
- enviar ........... enfileira e entrega um envio (modo sync, sem servidor)
- estatisticas ..... mostra contagens por status/canal e a DLQ
- verificar-auditoria  confere a hash chain da trilha de auditoria
"""

from __future__ import annotations

import argparse
import json
import sys

from . import audit as audit_log
from .channels import build_channels
from .config import load_settings
from .queue import Queue
from .store import Store


def _build() -> tuple[Queue, Store]:
    settings = load_settings()
    store = Store(settings.db_path)
    channels = build_channels(settings)
    queue = Queue(store, channels, settings)
    return queue, store


def cmd_enviar(args: argparse.Namespace) -> int:
    queue, _store = _build()
    message, created = queue.enqueue(
        channel=args.canal,
        recipient=args.para,
        subject=args.assunto,
        body=args.corpo,
        template=None,
        variables={},
        idempotency_key=args.chave,
    )
    final = queue.process_message(message["id"]) or message
    print(
        json.dumps(
            {
                "id": final["id"],
                "canal": final["channel"],
                "status": final["status"],
                "tentativas": final["attempts"],
                "erro": final["last_error"],
                "criada_agora": created,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if final["status"] == "sent" else 1


def cmd_estatisticas(_args: argparse.Namespace) -> int:
    _queue, store = _build()
    total = store.count_messages()
    print(f"total: {total}")
    for status in ("queued", "sending", "sent", "retry", "dead"):
        print(f"  {status}: {store.count_messages(status=status)}")
    for channel in ("email", "whatsapp", "telegram"):
        print(f"  {channel}: {store.count_messages(channel=channel)}")
    chain = audit_log.verify_chain(store)
    print(f"auditoria: {'íntegra' if chain['ok'] else 'QUEBRADA'} ({chain['checked']} entradas)")
    return 0


def cmd_verificar_auditoria(_args: argparse.Namespace) -> int:
    _queue, store = _build()
    result = audit_log.verify_chain(store)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


def cmd_servidor(_args: argparse.Namespace) -> int:
    from .app import main

    main()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="notifica-hub",
        description="Uma API, todos os canais: e-mail, WhatsApp e Telegram.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p_servidor = sub.add_parser("servidor", help="sobe a API em http://127.0.0.1:8000")
    p_servidor.set_defaults(func=cmd_servidor)

    p_enviar = sub.add_parser("enviar", help="enfileira e entrega um envio (modo sync)")
    p_enviar.add_argument("--canal", required=True, choices=["email", "whatsapp", "telegram"])
    p_enviar.add_argument("--para", required=True, help="destinatário (e-mail, +55..., chat_id)")
    p_enviar.add_argument("--assunto", default=None)
    p_enviar.add_argument("--corpo", required=True)
    p_enviar.add_argument("--chave", default=None, help="chave de idempotência")
    p_enviar.set_defaults(func=cmd_enviar)

    p_stats = sub.add_parser("estatisticas", help="contagens por status/canal e DLQ")
    p_stats.set_defaults(func=cmd_estatisticas)

    p_audit = sub.add_parser("verificar-auditoria", help="confere a hash chain da auditoria")
    p_audit.set_defaults(func=cmd_verificar_auditoria)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

"""Rotas da API — tudo em /v1, autenticado por X-API-Key (exceto / e /health).

Erros nunca vazam detalhe interno (A8): o cliente recebe mensagem genérica
+ código; o detalhe fica no log do servidor.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import audit as audit_log
from ..auth import RateLimiter, make_api_key_dependency
from ..channels.base import validate_recipient_for_channel
from ..config import OPERATOR, Settings
from ..queue import Queue
from ..store import Store
from ..templates import TemplateError, render, validate_template_syntax
from .schemas import (
    AuditEntryOut,
    HealthOut,
    MessageOut,
    SendRequest,
    StatsOut,
    TemplateCreate,
    TemplateOut,
)

logger = logging.getLogger("notifica_hub.api")
VERSION = "1.0.0"


class Context:
    """Objetos compartilhados pelas rotas (injetados em app.py)."""

    def __init__(
        self, settings: Settings, store: Store, queue: Queue, limiter: RateLimiter
    ) -> None:
        self.settings = settings
        self.store = store
        self.queue = queue
        self.limiter = limiter


def _message_out(row: dict) -> MessageOut:
    return MessageOut(
        id=row["id"],
        channel=row["channel"],
        recipient=row["recipient"],
        subject=row["subject"],
        template=row["template"],
        status=row["status"],
        attempts=int(row["attempts"]),
        max_retries=int(row["max_retries"]),
        last_error=row["last_error"],
        provider_message_id=row["provider_message_id"],
        created_at=float(row["created_at"]),
        updated_at=float(row["updated_at"]),
        sent_at=float(row["sent_at"]) if row["sent_at"] is not None else None,
    )


def build_router(ctx: Context) -> APIRouter:
    router = APIRouter()
    require_key = make_api_key_dependency(ctx.settings.api_key_hash)

    def rate_limited(key_hash: str = Depends(require_key)) -> str:
        allowed, retry_after = ctx.limiter.allow(key_hash)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="limite de requisições atingido",
                headers={"Retry-After": str(int(retry_after) + 1)},
            )
        return key_hash

    authed = Depends(rate_limited)

    @router.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "nome": "notifica-hub",
            "versao": VERSION,
            "descricao": "Uma API, todos os canais: e-mail, WhatsApp e Telegram.",
            "documentacao": "/openapi.json",
            "saude": "/health",
        }

    @router.get("/health", response_model=HealthOut, include_in_schema=False)
    def health() -> HealthOut:
        return HealthOut(
            status="ok",
            version=VERSION,
            worker_mode=ctx.settings.worker_mode,
            channels_configured={
                channel: ctx.settings.channel_configured(channel)
                for channel in ("email", "whatsapp", "telegram")
            },
        )

    @router.post("/v1/enviar", response_model=MessageOut, status_code=202)
    def enviar(payload: SendRequest, _key: str = authed) -> MessageOut:
        # 1. Destinatário válido para o canal (A9) — antes de enfileirar.
        recipient_error = validate_recipient_for_channel(payload.channel, payload.to)
        if recipient_error:
            raise HTTPException(status_code=422, detail=recipient_error)
        # 2. Canal configurado? Se não, 409 com mensagem clara (nunca some).
        if not ctx.settings.channel_configured(payload.channel):
            raise HTTPException(
                status_code=409,
                detail=f"canal {payload.channel} não configurado no servidor",
            )
        # 3. Corpo: direto ou renderizado do modelo (variável ausente = 422).
        subject = payload.subject
        body = payload.body
        if payload.template:
            template = ctx.store.get_template(payload.template)
            if template is None:
                raise HTTPException(status_code=404, detail="modelo não encontrado")
            if template["channel"] != payload.channel:
                raise HTTPException(
                    status_code=422,
                    detail=f"o modelo '{payload.template}' é do canal {template['channel']}",
                )
            try:
                subject = render(template["subject_template"], payload.variables) or None
                body = render(template["body_template"], payload.variables)
            except TemplateError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        if body is None:  # garantido pelo schema; defesa em profundidade
            raise HTTPException(status_code=422, detail="corpo da mensagem ausente")
        # 4. Idempotência (A22): mesma chave, mesma mensagem — sem reenvio.
        try:
            message, _created = ctx.queue.enqueue(
                channel=payload.channel,
                recipient=payload.to,
                subject=subject,
                body=body,
                template=payload.template,
                variables=payload.variables,
                idempotency_key=payload.idempotency_key,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return _message_out(message)

    @router.get("/v1/mensagens", response_model=list[MessageOut])
    def listar_mensagens(
        status: str | None = Query(default=None),
        channel: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _key: str = authed,
    ) -> list[MessageOut]:
        if status and status not in {"queued", "sending", "sent", "retry", "dead"}:
            raise HTTPException(status_code=422, detail="status inválido")
        if channel and channel not in {"email", "whatsapp", "telegram"}:
            raise HTTPException(status_code=422, detail="canal inválido")
        rows = ctx.store.list_messages(status=status, channel=channel, limit=limit, offset=offset)
        return [_message_out(row) for row in rows]

    @router.get("/v1/mensagens/{message_id}", response_model=MessageOut)
    def obter_mensagem(message_id: str, _key: str = authed) -> MessageOut:
        row = ctx.store.get_message(message_id)
        if row is None:
            raise HTTPException(status_code=404, detail="mensagem não encontrada")
        return _message_out(row)

    @router.get("/v1/dlq", response_model=list[MessageOut])
    def listar_dlq(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _key: str = authed,
    ) -> list[MessageOut]:
        rows = ctx.store.list_messages(status="dead", limit=limit, offset=offset)
        return [_message_out(row) for row in rows]

    @router.post("/v1/dlq/{message_id}/reprocessar", response_model=MessageOut)
    def reprocessar_dlq(message_id: str, _key: str = authed) -> MessageOut:
        row = ctx.queue.reprocess_dead(message_id)
        if row is None:
            raise HTTPException(
                status_code=404, detail="mensagem não encontrada ou não está na DLQ"
            )
        return _message_out(row)

    @router.get("/v1/auditoria", response_model=list[AuditEntryOut])
    def listar_auditoria(
        action: str | None = Query(default=None),
        message_id: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _key: str = authed,
    ) -> list[AuditEntryOut]:
        import json

        rows = audit_log.list_entries(
            ctx.store, action=action, message_id=message_id, limit=limit, offset=offset
        )
        return [
            AuditEntryOut(
                id=int(row["id"]),
                ts=float(row["ts"]),
                actor=row["actor"],
                action=row["action"],
                message_id=row["message_id"],
                details=json.loads(row["details_json"]),
                prev_hash=row["prev_hash"],
                entry_hash=row["entry_hash"],
            )
            for row in rows
        ]

    @router.get("/v1/auditoria/verificar")
    def verificar_auditoria(_key: str = authed) -> dict:
        return audit_log.verify_chain(ctx.store)

    @router.get("/v1/estatisticas", response_model=StatsOut)
    def estatisticas(_key: str = authed) -> StatsOut:
        by_status = {
            status: ctx.store.count_messages(status=status)
            for status in ("queued", "sending", "sent", "retry", "dead")
        }
        by_channel = {
            channel: ctx.store.count_messages(channel=channel)
            for channel in ("email", "whatsapp", "telegram")
        }
        chain = audit_log.verify_chain(ctx.store)
        audit_count = ctx.store.count_audit()
        return StatsOut(
            total=ctx.store.count_messages(),
            by_status=by_status,
            by_channel=by_channel,
            dlq=by_status["dead"],
            audit_entries=audit_count,
            chain_ok=bool(chain["ok"]),
            channels_configured={
                channel: ctx.settings.channel_configured(channel)
                for channel in ("email", "whatsapp", "telegram")
            },
        )

    @router.get("/v1/templates", response_model=list[TemplateOut])
    def listar_templates(_key: str = authed) -> list[TemplateOut]:
        return [
            TemplateOut(
                name=row["name"],
                channel=row["channel"],
                subject_template=row["subject_template"],
                body_template=row["body_template"],
                created_at=float(row["created_at"]),
                updated_at=float(row["updated_at"]),
            )
            for row in ctx.store.list_templates()
        ]

    @router.post("/v1/templates", response_model=TemplateOut, status_code=201)
    def criar_template(payload: TemplateCreate, _key: str = authed) -> TemplateOut:
        try:
            validate_template_syntax(payload.subject_template)
            validate_template_syntax(payload.body_template)
        except TemplateError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        row = ctx.store.upsert_template(
            name=payload.name,
            channel=payload.channel,
            subject_template=payload.subject_template,
            body_template=payload.body_template,
        )
        audit_log.record(
            ctx.store,
            actor=OPERATOR,
            action="modelo-criado",
            details={"name": payload.name, "channel": payload.channel},
        )
        return TemplateOut(
            name=row["name"],
            channel=row["channel"],
            subject_template=row["subject_template"],
            body_template=row["body_template"],
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
        )

    @router.delete("/v1/templates/{name}", status_code=204)
    def apagar_template(name: str, _key: str = authed) -> None:
        if not ctx.store.delete_template(name):
            raise HTTPException(status_code=404, detail="modelo não encontrado")
        audit_log.record(
            ctx.store,
            actor=OPERATOR,
            action="modelo-apagado",
            details={"name": name},
        )

    return router

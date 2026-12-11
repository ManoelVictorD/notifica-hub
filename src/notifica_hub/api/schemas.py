"""Esquemas da API — validação de entrada com Pydantic (A9).

Toda entrada externa é validada antes de qualquer uso: tipo, formato, tamanho
máximo e valores permitidos. Nada do cliente é aceito sem checar (B9).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Channel = Literal["email", "whatsapp", "telegram"]

NAME_RE = r"^[a-z0-9][a-z0-9_-]{0,63}$"
MAX_BODY_CHARS = 10_000
MAX_SUBJECT_CHARS = 200


class SendRequest(BaseModel):
    """Pedido de envio. Ou `template` (com `variables`), ou `body` direto."""

    channel: Channel
    to: str = Field(min_length=1, max_length=254)
    template: str | None = Field(default=None, pattern=NAME_RE)
    subject: str | None = Field(default=None, max_length=MAX_SUBJECT_CHARS)
    body: str | None = Field(default=None, max_length=MAX_BODY_CHARS)
    variables: dict[str, str] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def _template_or_body(self) -> SendRequest:
        if self.template and self.body is not None:
            raise ValueError("use `template` ou `body`, nunca os dois")
        if not self.template and not self.body:
            raise ValueError("informe `template` ou `body`")
        if self.template and self.subject is not None:
            raise ValueError("com `template`, o assunto vem do modelo — não envie `subject`")
        if self.channel in {"whatsapp", "telegram"} and self.subject is not None:
            raise ValueError("`subject` só faz sentido para o canal e-mail")
        return self

    @field_validator("variables")
    @classmethod
    def _variables_limits(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 50:
            raise ValueError("no máximo 50 variáveis")
        for key, item in value.items():
            if len(key) > 64:
                raise ValueError("nome de variável com mais de 64 caracteres")
            if len(item) > 2_000:
                raise ValueError(f"variável '{key}' com mais de 2000 caracteres")
        return value


class TemplateCreate(BaseModel):
    name: str = Field(pattern=NAME_RE)
    channel: Channel
    subject_template: str = Field(default="", max_length=MAX_SUBJECT_CHARS)
    body_template: str = Field(min_length=1, max_length=MAX_BODY_CHARS)


class MessageOut(BaseModel):
    id: str
    channel: Channel
    recipient: str
    subject: str | None
    template: str | None
    status: str
    attempts: int
    max_retries: int
    last_error: str | None
    provider_message_id: str | None
    created_at: float
    updated_at: float
    sent_at: float | None


class AuditEntryOut(BaseModel):
    id: int
    ts: float
    actor: str
    action: str
    message_id: str | None
    details: dict
    prev_hash: str
    entry_hash: str


class StatsOut(BaseModel):
    total: int
    by_status: dict[str, int]
    by_channel: dict[str, int]
    dlq: int
    audit_entries: int
    chain_ok: bool
    channels_configured: dict[str, bool]


class TemplateOut(BaseModel):
    name: str
    channel: Channel
    subject_template: str
    body_template: str
    created_at: float
    updated_at: float


class HealthOut(BaseModel):
    status: str
    version: str
    worker_mode: str
    channels_configured: dict[str, bool]

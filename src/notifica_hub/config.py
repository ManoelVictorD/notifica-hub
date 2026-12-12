"""Configuração do notifica-hub — tudo por variável de ambiente (B5).

Fail-closed: em produção, sem NOTIFICA_API_KEY a aplicação se recusa a subir.
Nenhum segredo tem valor padrão utilizável; nenhum segredo vai para log (A11).
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Toda a configuração, lida do ambiente (ou de .env em desenvolvimento)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: str = Field(default="dev", alias="NOTIFICA_ENV")
    api_key: str = Field(default="", alias="NOTIFICA_API_KEY")
    db_path: str = Field(default="data/notifica.db", alias="NOTIFICA_DB_PATH")
    worker_mode: str = Field(default="background", alias="NOTIFICA_WORKER_MODE")
    rate_limit_per_minute: int = Field(default=60, alias="NOTIFICA_RATE_LIMIT_PER_MINUTE")
    max_retries: int = Field(default=3, alias="NOTIFICA_MAX_RETRIES")
    retry_base_seconds: int = Field(default=30, alias="NOTIFICA_RETRY_BASE_SECONDS")
    max_body_bytes: int = Field(default=262144, alias="NOTIFICA_MAX_BODY_BYTES")
    docs_enabled: bool = Field(default=False, alias="NOTIFICA_DOCS")

    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from: str = Field(default="notifica-hub@exemplo.com.br", alias="SMTP_FROM")
    smtp_tls: bool = Field(default=True, alias="SMTP_TLS")

    whatsapp_provider_url: str = Field(default="", alias="WHATSAPP_PROVIDER_URL")
    whatsapp_token: str = Field(default="", alias="WHATSAPP_TOKEN")
    whatsapp_instance: str = Field(default="", alias="WHATSAPP_INSTANCE")

    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")

    @field_validator("env")
    @classmethod
    def _valid_env(cls, value: str) -> str:
        if value not in {"dev", "prod"}:
            raise ValueError("NOTIFICA_ENV deve ser 'dev' ou 'prod'")
        return value

    @field_validator("worker_mode")
    @classmethod
    def _valid_worker_mode(cls, value: str) -> str:
        if value not in {"background", "sync", "off"}:
            raise ValueError("NOTIFICA_WORKER_MODE deve ser 'background', 'sync' ou 'off'")
        return value

    @field_validator("rate_limit_per_minute", "max_retries", "max_body_bytes")
    @classmethod
    def _positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("o valor deve ser maior que zero")
        return value

    @field_validator("rate_limit_per_minute")
    @classmethod
    def _rate_limit_cap(cls, value: int) -> int:
        if value > 100_000:
            raise ValueError("NOTIFICA_RATE_LIMIT_PER_MINUTE acima do teto")
        return value

    @field_validator("max_retries")
    @classmethod
    def _max_retries_cap(cls, value: int) -> int:
        if value > 20:
            raise ValueError("NOTIFICA_MAX_RETRIES acima do teto (20)")
        return value

    @field_validator("max_body_bytes")
    @classmethod
    def _max_body_cap(cls, value: int) -> int:
        if value > 10_485_760:
            raise ValueError("NOTIFICA_MAX_BODY_BYTES acima do teto (10 MiB)")
        return value

    @field_validator("whatsapp_provider_url")
    @classmethod
    def _whatsapp_https(cls, value: str) -> str:
        # Bearer nunca em claro: provedor WhatsApp só por https (A6).
        if value and not value.startswith("https://"):
            raise ValueError("WHATSAPP_PROVIDER_URL deve ser https://")
        return value

    @field_validator("retry_base_seconds")
    @classmethod
    def _non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("o valor não pode ser negativo")
        return value

    # -- segredos: só o hash fica em memória depois da inicialização --------

    @property
    def api_key_hash(self) -> str:
        """SHA-256 da chave de API. O valor em claro nunca é guardado nem logado."""
        return hashlib.sha256(self.api_key.encode("utf-8")).hexdigest()

    def validate_for_startup(self) -> None:
        """Fail-closed (A10/A22): em prod, sem chave a API não sobe."""
        if self.env == "prod" and not self.api_key:
            raise RuntimeError(
                "NOTIFICA_API_KEY não definida e NOTIFICA_ENV=prod — "
                "a API se recusa a subir sem chave (fail-closed)."
            )
        if self.api_key and len(self.api_key) < 16:
            raise RuntimeError("NOTIFICA_API_KEY deve ter ao menos 16 caracteres.")
        if self.retry_base_seconds > 3600:
            raise RuntimeError("NOTIFICA_RETRY_BASE_SECONDS acima do teto (3600).")
        if self.env == "prod" and self.smtp_host and not self.smtp_tls:
            raise RuntimeError(
                "SMTP_TLS=false em produção faria login SMTP em claro — recusado."
            )

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def whatsapp_configured(self) -> bool:
        return bool(self.whatsapp_provider_url and self.whatsapp_token)

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token)

    def channel_configured(self, channel: str) -> bool:
        return {
            "email": self.email_configured,
            "whatsapp": self.whatsapp_configured,
            "telegram": self.telegram_configured,
        }[channel]

    @property
    def db_file(self) -> Path:
        return Path(self.db_path)


def load_settings() -> Settings:
    """Carrega as configurações e aplica a validação fail-closed."""
    settings = Settings()
    settings.validate_for_startup()
    return settings


def mask_recipient(recipient: str) -> str:
    """Mascara o destinatário para logs e auditoria (A11/B6/LGPD).

    E-mail: mostra só o domínio (ex.: ***@exemplo.com). Telefone/chat:
    mostra só os 4 últimos caracteres.
    """
    if not recipient:
        return "***"
    if "@" in recipient:
        _, domain = recipient.rsplit("@", 1)
        return f"***@{domain}"
    if len(recipient) <= 4:
        return "***"
    return "***" + recipient[-4:]


def mask_secret(value: str) -> str:
    """Nunca exibir segredo: mostra só que existe (ou não)."""
    return "***definido***" if value else "***ausente***"


# Nome do operador que aparece nos registros de auditoria.
OPERATOR = os.environ.get("NOTIFICA_OPERATOR", "operador")

"""Autenticação por API key (B1 adaptado — API sem conta de usuário).

A chave vive só em variável de ambiente. Em memória fica só o SHA-256 dela;
a comparação usa hmac.compare_digest (tempo constante). Sem chave configurada
em dev, a API sobe com uma chave de desenvolvimento explícita e avisa no log;
em prod, sem chave, não sobe (ver config.validate_for_startup).

O cabeçalho é X-API-Key. Sem ele, ou com chave errada: 401, sem detalhe (A8).
"""

from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import Header, HTTPException

DEV_API_KEY = "dev-apenas-local-troque-em-producao"


def hash_key(plain: str) -> str:
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def verify_key(presented: str | None, expected_hash: str) -> bool:
    """Comparação em tempo constante. Chave ausente ou vazia nunca passa."""
    if not presented:
        return False
    return hmac.compare_digest(hash_key(presented), expected_hash)


def make_api_key_dependency(expected_hash: str):
    """Cria a dependência do FastAPI com o hash esperado fixado (closure)."""

    def require_api_key(
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> str:
        if not verify_key(x_api_key, expected_hash):
            raise HTTPException(status_code=401, detail="não autorizado")
        # Devolve o hash da chave apresentada (não a chave): serve para
        # identificar o chamador no rate limiting sem guardar segredo.
        return hash_key(x_api_key or "")

    return require_api_key


class RateLimiter:
    """Token bucket por chave de API (B8): rajadas curtas passam, abuso leva 429.

    Em memória, por instância. Para multi-instância, o limite por instância
    continua valendo (documentado no THREAT-MODEL.md).
    """

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self._buckets: dict[str, dict[str, float]] = {}

    def allow(self, key_hash: str) -> tuple[bool, float]:
        """Retorna (permitido, segundos até o próximo token)."""
        now = time.monotonic()
        bucket = self._buckets.get(key_hash)
        if bucket is None:
            bucket = {"tokens": float(self.per_minute), "updated": now}
            self._buckets[key_hash] = bucket
        elapsed = now - bucket["updated"]
        bucket["tokens"] = min(
            float(self.per_minute), bucket["tokens"] + elapsed * (self.per_minute / 60.0)
        )
        bucket["updated"] = now
        if bucket["tokens"] >= 1.0:
            bucket["tokens"] -= 1.0
            return True, 0.0
        retry_after = (1.0 - bucket["tokens"]) * (60.0 / self.per_minute)
        return False, max(retry_after, 0.1)

    def reset(self) -> None:
        self._buckets.clear()

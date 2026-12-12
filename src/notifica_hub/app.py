"""Aplicação FastAPI — fábrica, middlewares e ciclo de vida.

Middlewares (ordem de execução: o último adicionado roda primeiro):
- Limite de payload (A20): Content-Length acima do teto vira 413.
- Headers de segurança (A7): CSP restritiva, nosniff, frame deny, etc.
  O /docs (quando ligado) não recebe CSP — o Swagger UI precisa de assets
  externos; sem isso a doc quebra. A doc é desligada por padrão.
- Log de requisição sem dado sensível (A11): método, caminho, status, tempo.

Erro 500 genérico (A8): nunca vaza stack trace nem caminho interno.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .api.routes import VERSION, Context, build_router
from .auth import RateLimiter
from .channels import build_channels
from .config import Settings, load_settings
from .queue import Queue
from .store import Store

logger = logging.getLogger("notifica_hub")


def _security_headers(path: str) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    }
    # CSP só onde não quebra a doc interativa (desligada por padrão).
    if not path.startswith(("/docs", "/redoc")):
        headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
    return headers


def create_app(
    settings: Settings | None = None,
    store: Store | None = None,
    queue: Queue | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    store = store or Store(settings.db_path)
    channels = build_channels(settings)
    queue = queue or Queue(store, channels, settings)
    limiter = RateLimiter(settings.rate_limit_per_minute)
    ctx = Context(settings, store, queue, limiter)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        queue.start()
        logger.info("notifica-hub %s iniciado (worker=%s)", VERSION, settings.worker_mode)
        yield
        queue.stop()
        store.close()

    app = FastAPI(
        title="notifica-hub",
        description=(
            "Uma API, todos os canais: e-mail, WhatsApp e Telegram — com fila, "
            "retentativas, DLQ e auditoria imutável. Em pt-BR."
        ),
        version=VERSION,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def limit_body_and_headers(request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) < 0:
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "Content-Length inválido", "error_id": request_id},
                        headers=_security_headers(request.url.path),
                    )
                if int(content_length) > settings.max_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "payload maior que o limite", "error_id": request_id},
                        headers=_security_headers(request.url.path),
                    )
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={"detail": "Content-Length inválido", "error_id": request_id},
                    headers=_security_headers(request.url.path),
                )
        # Corpo chunked (sem Content-Length) também tem teto: lê em
        # streaming contando bytes e corta acima do limite (A20).
        if request.method in {"POST", "PUT", "PATCH"}:
            body = b""
            async for chunk in request.stream():
                body += chunk
                if len(body) > settings.max_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "payload maior que o limite", "error_id": request_id},
                        headers=_security_headers(request.url.path),
                    )

            # Reinjeta o corpo lido: o BaseHTTPMiddleware repassa o
            # cache _body para o handler (sem isso o corpo some e a
            # validação devolve 422).
            request._body = body  # noqa: SLF001
        started = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "erro interno [id=%s] %s %s", request_id, request.method, request.url.path
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "erro interno", "error_id": request_id},
                headers=_security_headers(request.url.path),
            )
        for key, value in _security_headers(request.url.path).items():
            response.headers[key] = value
        response.headers["X-Request-Id"] = request_id
        logger.info(
            "%s %s -> %s (%.0fms) [id=%s]",
            request.method,
            request.url.path,
            response.status_code,
            (time.monotonic() - started) * 1000,
            request_id,
        )
        return response

    app.include_router(build_router(ctx))
    app.state.notifica_settings = settings
    app.state.notifica_store = store
    app.state.notifica_queue = queue
    return app


def main() -> None:
    """Ponto de entrada do servidor: `python -m notifica_hub`."""
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    load_settings()  # valida fail-closed antes de subir (prod sem chave não sobe)
    uvicorn.run(
        "notifica_hub.app:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
        log_level="info",
    )

"""Fila de envio — retentativas com backoff exponencial + DLQ (A22).

Máquina de estados (ver store.VALID_STATUSES):
  queued -> sending -> sent
  queued -> sending -> retry (aguarda backoff) -> sending -> ...
  retry  -> sending -> dead   (quando as tentativas se esgotam — a DLQ)
  dead   -> queued            (reprocessamento manual pela API)

- Idempotência (A22): a mesma idempotency_key nunca gera dois envios.
- Backoff: 2^tentativa * base, com teto de 1 hora. Em testes, a base é 0.
- O worker roda numa thread daemon; no modo "sync" a entrega é inline
  (usado nos testes); no modo "off" nada é processado (só enfileira).
- Falha fechada: se o canal não está configurado, a tentativa falha com erro
  claro e vai para retentativa/DLQ — a mensagem nunca some em silêncio.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from . import audit as audit_log
from .channels.base import Channel
from .config import OPERATOR, Settings
from .store import Store

MAX_BACKOFF_SECONDS = 3600


def backoff_seconds(attempt: int, base: int) -> float:
    """Backoff exponencial com teto: base * 2^tentativa, no máximo 1 hora."""
    # attempt adulterado no banco não pode estourar o cálculo (A10).
    attempt = max(0, min(int(attempt), 30))
    base = max(0, min(int(base), MAX_BACKOFF_SECONDS))
    return min(float(base) * (2**attempt), float(MAX_BACKOFF_SECONDS))


class Queue:
    def __init__(
        self,
        store: Store,
        channels: dict[str, Channel],
        settings: Settings,
    ) -> None:
        self.store = store
        self.channels = channels
        self.settings = settings
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- ciclo de vida ------------------------------------------------------

    def start(self) -> None:
        """Inicia o worker em segundo plano (modo background)."""
        if self.settings.worker_mode != "background":
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="notifica-hub-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                processed = self.process_due(limit=10)
            except Exception:  # o worker nunca morre por erro de uma mensagem
                processed = 0
            if processed == 0:
                self._stop.wait(timeout=1.0)

    # -- enqueue ------------------------------------------------------------

    def enqueue(
        self,
        *,
        channel: str,
        recipient: str,
        subject: str | None,
        body: str,
        template: str | None,
        variables: dict[str, str],
        idempotency_key: str | None,
    ) -> tuple[dict[str, Any], bool]:
        """Enfileira. Retorna (mensagem, criada_agora).

        Se a idempotency_key já existir, devolve a mensagem existente sem
        criar outra nem reenviar (A22).
        """
        if idempotency_key:
            existing = self.store.get_by_idempotency_key(idempotency_key)
            if existing is not None:
                # Contrato A22: mesma chave devolve a ORIGINAL (mesmo
                # com corpo diferente) sem reenviar — testado em
                # test_api/test_adversarial.
                return existing, False
        try:
            message = self.store.create_message(
                channel=channel,
                recipient=recipient,
                subject=subject,
                body=body,
                template=template,
                variables=variables,
                idempotency_key=idempotency_key,
                max_retries=self.settings.max_retries,
            )
        except ValueError:
            # Corrida de uso único (ESP-11, 29/12/2026): outra chamada
            # com a mesma chave venceu a inserção entre a conferência e
            # a gravação, e a restrição única recusou esta. Devolve a
            # mensagem vencedora sem criar outra nem reenviar.
            if idempotency_key:
                vencedora = self.store.get_by_idempotency_key(idempotency_key)
                if vencedora is not None:
                    return vencedora, False
            raise
        audit_log.record(
            self.store,
            actor=OPERATOR,
            action="enfileirado",
            message_id=message["id"],
            details=audit_log.message_audit_details(message),
        )
        if self.settings.worker_mode == "sync":
            self._drain_sync(message["id"])
            message = self.store.get_message(message["id"]) or message
        return message, True

    def _drain_sync(self, message_id: str) -> None:
        """Modo sync: processa a mensagem até o estado terminal (sent/dead),
        respeitando o backoff — só continua enquanto a próxima tentativa já
        venceu (base 0 nos testes = imediato; base > 0 = para após a 1ª falha)."""
        while True:
            current = self.store.get_message(message_id)
            if current is None or current["status"] not in {"queued", "retry"}:
                return
            next_attempt = current.get("next_attempt_at")
            if (
                current["status"] == "retry"
                and next_attempt is not None
                and next_attempt > time.time()
            ):
                return
            self.process_message(message_id)

    # -- processamento ------------------------------------------------------

    def process_due(self, limit: int = 10) -> int:
        """Processa as mensagens com prazo vencido. Retorna quantas processou."""
        self.store.recover_stale_sending()
        now = time.time()
        due = self.store.due_messages(now, limit=limit)
        for message in due:
            self.process_message(message["id"])
        return len(due)

    def process_message(self, message_id: str) -> dict[str, Any] | None:
        """Uma tentativa de entrega, com a transição de estado registrada."""
        with self._lock:
            message = self.store.get_message(message_id)
            if message is None or message["status"] not in {"queued", "retry"}:
                return message
            self.store.update_message(message_id, status="sending")
            channel = self.channels[message["channel"]]
            try:
                result = channel.send(
                    recipient=message["recipient"],
                    subject=message["subject"],
                    body=message["body"],
                )
            except Exception as exc:  # canal que levanta não trava a fila
                from .channels.base import SendResult

                result = SendResult(ok=False, error=f"exceção do canal: {type(exc).__name__}")
            attempts = int(message["attempts"]) + 1
            if result.ok:
                self.store.update_message(
                    message_id,
                    status="sent",
                    attempts=attempts,
                    sent_at=time.time(),
                    provider_message_id=result.provider_message_id,
                    last_error=None,
                )
                audit_log.record(
                    self.store,
                    actor=OPERATOR,
                    action="enviado",
                    message_id=message_id,
                    details={
                        **audit_log.message_audit_details(message),
                        "attempts": attempts,
                    },
                )
            elif attempts > int(message["max_retries"]):
                self.store.update_message(
                    message_id, status="dead", attempts=attempts, last_error=result.error
                )
                audit_log.record(
                    self.store,
                    actor=OPERATOR,
                    action="dlq",
                    message_id=message_id,
                    details={
                        **audit_log.message_audit_details(message),
                        "attempts": attempts,
                        "error": result.error,
                    },
                )
            else:
                next_attempt = time.time() + backoff_seconds(
                    attempts, self.settings.retry_base_seconds
                )
                self.store.update_message(
                    message_id,
                    status="retry",
                    attempts=attempts,
                    next_attempt_at=next_attempt,
                    last_error=result.error,
                )
                audit_log.record(
                    self.store,
                    actor=OPERATOR,
                    action="retentativa",
                    message_id=message_id,
                    details={
                        **audit_log.message_audit_details(message),
                        "attempts": attempts,
                        "error": result.error,
                    },
                )
            return self.store.get_message(message_id)

    def reprocess_dead(self, message_id: str) -> dict[str, Any] | None:
        """Tira uma mensagem da DLQ e a coloca de volta na fila (A22)."""
        with self._lock:
            message = self.store.get_message(message_id)
            if message is None or message["status"] != "dead":
                return None
            self.store.update_message(
                message_id,
                status="queued",
                attempts=0,
                next_attempt_at=time.time(),
                last_error=None,
            )
            audit_log.record(
                self.store,
                actor=OPERATOR,
                action="reprocessado",
                message_id=message_id,
                details=audit_log.message_audit_details(message),
            )
        # Fora do lock: o drain adquire o lock em process_message
        # (threading.Lock não é reentrante — segurar aqui seria deadlock).
        if self.settings.worker_mode == "sync":
            self._drain_sync(message_id)
        return self.store.get_message(message_id)

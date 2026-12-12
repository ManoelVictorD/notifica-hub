"""Trilha de auditoria imutável (B6) — append-only com hash chain.

Cada entrada guarda o hash da entrada anterior; o hash da entrada é o SHA-256
do JSON canônico (campos ordenados) da entrada + hash anterior. Alterar ou
apagar qualquer entrada quebra a cadeia — a verificação detecta.

A auditoria guarda só METADADOS (canal, modelo, destinatário mascarado,
status). Nunca o corpo da mensagem nem segredos (A11/LGPD).
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from .config import mask_recipient
from .store import Store

GENESIS_HASH = "0" * 64


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _entry_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    return hashlib.sha256((prev_hash + _canonical(payload)).encode("utf-8")).hexdigest()


def record(
    store: Store,
    *,
    actor: str,
    action: str,
    message_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Acrescenta uma entrada à trilha. A trilha nunca é editada nem apagada."""
    with store.lock:
        return _record_locked(store, actor=actor, action=action,
                              message_id=message_id, details=details)


def _record_locked(store, *, actor, action, message_id=None, details=None):
    last = store.conn.execute("SELECT entry_hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = last[0] if last else GENESIS_HASH
    ts = time.time()
    payload = {
        "ts": ts,
        "actor": actor,
        "action": action,
        "message_id": message_id,
        "details": details or {},
    }
    entry_hash = _entry_hash(prev_hash, payload)
    cursor = store.conn.execute(
        "INSERT INTO audit (ts, actor, action, message_id, details_json, prev_hash, entry_hash) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ts, actor, action, message_id, _canonical(details or {}), prev_hash, entry_hash),
    )
    store.conn.commit()
    row = store.conn.execute("SELECT * FROM audit WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return dict(row)


def list_entries(
    store: Store,
    *,
    action: str | None = None,
    message_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    with store.lock:
        return _list_entries_locked(store, action=action,
                                    message_id=message_id, limit=limit,
                                    offset=offset)


def _list_entries_locked(store, *, action=None, message_id=None, limit=50, offset=0):
    query = "SELECT * FROM audit WHERE 1=1"
    params: list[Any] = []
    if action:
        query += " AND action = ?"
        params.append(action)
    if message_id:
        query += " AND message_id = ?"
        params.append(message_id)
    query += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    rows = store.conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def verify_chain(store: Store) -> dict[str, Any]:
    """Recomputa a cadeia inteira. Retorna onde quebrou, se quebrou."""
    with store.lock:
        return _verify_chain_locked(store)


def _verify_chain_locked(store):
    rows = store.conn.execute("SELECT * FROM audit ORDER BY id ASC").fetchall()
    prev_hash = GENESIS_HASH
    checked = 0
    for row in rows:
        payload = {
            "ts": row["ts"],
            "actor": row["actor"],
            "action": row["action"],
            "message_id": row["message_id"],
            "details": json.loads(row["details_json"]),
        }
        if row["prev_hash"] != prev_hash:
            return {
                "ok": False,
                "checked": checked,
                "broken_at_id": row["id"],
                "reason": "prev_hash não confere com a entrada anterior",
            }
        expected = _entry_hash(prev_hash, payload)
        if row["entry_hash"] != expected:
            return {
                "ok": False,
                "checked": checked,
                "broken_at_id": row["id"],
                "reason": "entry_hash não confere com o conteúdo registrado",
            }
        prev_hash = row["entry_hash"]
        checked += 1
    return {"ok": True, "checked": checked, "broken_at_id": None, "reason": None}


def message_audit_details(message: dict[str, Any]) -> dict[str, Any]:
    """Metadados de uma mensagem para a auditoria — sem corpo, sem segredo."""
    return {
        "channel": message["channel"],
        "recipient": mask_recipient(message["recipient"]),
        "template": message.get("template"),
        "status": message["status"],
        "attempts": message["attempts"],
    }

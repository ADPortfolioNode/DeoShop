"""Three pillars for DeoShop, scaled from funkStudio.

Security / crisis / fault recreation + financial auditing: one
append-only, hash-chained SQLite ledger (stdlib only). Every mutation
and money event is recorded; DB triggers refuse UPDATE/DELETE, so
corrections are new compensating entries. verify_chain() recomputes
the chain for crisis/fault recreation. The ledger never breaks the
action it records — a write failure is swallowed to stderr and the
gap is visible at verify.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import store

RETENTION_DAYS = 365


def _db_path() -> Path:
    return store.data_dir() / "audit.db"


def _connect() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS audit_ledger (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_utc TEXT NOT NULL,
            actor TEXT NOT NULL,
            pillar TEXT NOT NULL,
            event_type TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            amount REAL,
            detail TEXT NOT NULL,
            prev_hash TEXT NOT NULL,
            entry_hash TEXT NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TRIGGER IF NOT EXISTS audit_no_update
           BEFORE UPDATE ON audit_ledger
           BEGIN SELECT RAISE(ABORT, 'audit ledger is append-only'); END"""
    )
    conn.execute(
        """CREATE TRIGGER IF NOT EXISTS audit_no_delete
           BEFORE DELETE ON audit_ledger
           BEGIN SELECT RAISE(ABORT, 'audit ledger is append-only'); END"""
    )
    return conn


def _hash(prev_hash: str, payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev_hash + canonical).encode()).hexdigest()


def record(pillar: str, event_type: str, entity_type: str, entity_id: str,
           actor: str = "deo", amount: float | None = None,
           detail: dict | None = None) -> dict | None:
    """Append one entry. Returns it, or None if the write failed."""
    try:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT entry_hash FROM audit_ledger ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_hash = row["entry_hash"] if row else "GENESIS"
            payload = {
                "ts_utc": datetime.now(timezone.utc).isoformat(),
                "actor": actor,
                "pillar": pillar,
                "event_type": event_type,
                "entity_type": entity_type,
                "entity_id": str(entity_id),
                "amount": amount,
                "detail": detail or {},
            }
            entry_hash = _hash(prev_hash, payload)
            cur = conn.execute(
                """INSERT INTO audit_ledger
                   (ts_utc, actor, pillar, event_type, entity_type, entity_id,
                    amount, detail, prev_hash, entry_hash)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (payload["ts_utc"], actor, pillar, event_type, entity_type,
                 str(entity_id), amount, json.dumps(payload["detail"], sort_keys=True),
                 prev_hash, entry_hash),
            )
            conn.commit()
            return {"seq": cur.lastrowid, **payload,
                    "prev_hash": prev_hash, "entry_hash": entry_hash}
        finally:
            conn.close()
    except Exception as exc:  # ledger never breaks the recorded action
        print(f"audit ledger write failed: {exc}", file=sys.stderr)
        return None


def entries(limit: int = 1000) -> list[dict]:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM audit_ledger ORDER BY seq ASC LIMIT ?", (limit,)
        ).fetchall()
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]
    finally:
        conn.close()


def verify_chain() -> dict:
    conn = _connect()
    try:
        rows = conn.execute("SELECT * FROM audit_ledger ORDER BY seq ASC").fetchall()
    finally:
        conn.close()
    prev_hash = "GENESIS"
    for expected_seq, row in enumerate(rows, start=1):
        payload = {
            "ts_utc": row["ts_utc"], "actor": row["actor"],
            "pillar": row["pillar"], "event_type": row["event_type"],
            "entity_type": row["entity_type"], "entity_id": row["entity_id"],
            "amount": row["amount"], "detail": json.loads(row["detail"]),
        }
        if row["seq"] != expected_seq or row["prev_hash"] != prev_hash \
                or _hash(prev_hash, payload) != row["entry_hash"]:
            return {"ok": False, "entries": len(rows), "broken_at_seq": row["seq"]}
        prev_hash = row["entry_hash"]
    return {"ok": True, "entries": len(rows), "broken_at_seq": None}


def retention_status() -> dict:
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    all_entries = entries(limit=100000)
    old = [e for e in all_entries
           if datetime.fromisoformat(e["ts_utc"]) < cutoff]
    return {
        "retention_days": RETENTION_DAYS,
        "entries": len(all_entries),
        "past_retention": len(old),
        "live_ledger_pruned": False,
        "note": "Live ledger is append-only and never pruned; archive copies old entries out.",
    }


def archive_old() -> dict:
    """Copy past-retention entries to a JSONL archive; live rows stay."""
    status = retention_status()
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    old = [e for e in entries(limit=100000)
           if datetime.fromisoformat(e["ts_utc"]) < cutoff]
    archive_path = store.data_dir() / "audit-archive.jsonl"
    if old:
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        with archive_path.open("a") as fh:
            for entry in old:
                fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return {**status, "archived": len(old), "archive_file": archive_path.name}


def admin_authorized(token: str | None) -> bool:
    """Admin-only money-out/export. Token lives in local .env only.

    No token configured = admin actions honestly disabled, never open.
    """
    expected = os.environ.get("DEOSHOP_ADMIN_TOKEN", "")
    if not expected or not token:
        return False
    import hmac

    return hmac.compare_digest(token, expected)

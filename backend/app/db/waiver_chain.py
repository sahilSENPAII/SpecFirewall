"""Append-only, hash-chained waiver audit log."""

from datetime import UTC, datetime, timedelta
import hashlib
import json
import uuid

import psycopg

from app.db.models_audit import WaiverAuditEntry

GENESIS_HASH = "0" * 64
WAIVER_CHAIN_LOCK_KEY = 0x5350454346574149


def compute_entry_hash(
    prev_hash: str,
    waiver_id: str,
    run_id: str,
    adr_page_id: str,
    approver_account_id: str,
    reason: str,
    created_at: datetime,
) -> str:
    payload = json.dumps(
        {
            "waiver_id": waiver_id,
            "run_id": run_id,
            "adr_page_id": adr_page_id,
            "approver_account_id": approver_account_id,
            "reason": reason,
            "created_at": created_at.astimezone(UTC).isoformat(timespec="microseconds"),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256((prev_hash + payload).encode()).hexdigest()


def append_waiver(
    conn: psycopg.Connection,
    run_id: str,
    adr_page_id: str,
    approver_account_id: str,
    reason: str,
) -> WaiverAuditEntry:
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (WAIVER_CHAIN_LOCK_KEY,))
        head = conn.execute(
            "SELECT entry_hash, created_at FROM waiver_audit_log"
            " ORDER BY created_at DESC, waiver_id DESC LIMIT 1"
        ).fetchone()
        prev_hash = head[0] if head else GENESIS_HASH
        created_at = datetime.now(UTC)
        if head:
            # Keep chain order equal to created_at order even if the clock steps back.
            created_at = max(created_at, head[1] + timedelta(microseconds=1))
        waiver_id = str(uuid.uuid4())
        entry_hash = compute_entry_hash(
            prev_hash, waiver_id, run_id, adr_page_id, approver_account_id, reason, created_at
        )
        conn.execute(
            "INSERT INTO waiver_audit_log (waiver_id, run_id, adr_page_id, approver_account_id,"
            " reason, prev_hash, entry_hash, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (waiver_id, run_id, adr_page_id, approver_account_id, reason, prev_hash, entry_hash, created_at),
        )
    return WaiverAuditEntry(
        waiver_id=waiver_id,
        run_id=run_id,
        adr_page_id=adr_page_id,
        approver_account_id=approver_account_id,
        reason=reason,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
        created_at=created_at.isoformat(),
    )


def verify_chain(conn: psycopg.Connection) -> tuple[bool, str | None]:
    rows = conn.execute(
        "SELECT waiver_id, run_id, adr_page_id, approver_account_id, reason, prev_hash,"
        " entry_hash, created_at FROM waiver_audit_log ORDER BY created_at, waiver_id"
    ).fetchall()
    expected_prev = GENESIS_HASH
    for waiver_id, run_id, adr_page_id, approver_account_id, reason, prev_hash, entry_hash, created_at in rows:
        recomputed = compute_entry_hash(
            prev_hash, str(waiver_id), str(run_id), adr_page_id, approver_account_id, reason, created_at
        )
        if prev_hash != expected_prev or recomputed != entry_hash:
            return False, str(waiver_id)
        expected_prev = entry_hash
    return True, None

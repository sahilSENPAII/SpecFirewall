from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
import os
import uuid

import pytest

from app.db.waiver_chain import GENESIS_HASH, append_waiver, compute_entry_hash, verify_chain

FIELDS = {
    "prev_hash": GENESIS_HASH,
    "waiver_id": "w1",
    "run_id": "r1",
    "adr_page_id": "adr-1",
    "approver_account_id": "acct-1",
    "reason": "approved exception",
    "created_at": datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
}


def test_compute_entry_hash_is_deterministic_and_covers_every_field():
    base = compute_entry_hash(**FIELDS)
    assert base == compute_entry_hash(**FIELDS)
    assert len(base) == 64
    changed = {name: "x" for name in FIELDS if name != "created_at"}
    changed["created_at"] = FIELDS["created_at"] + timedelta(microseconds=1)
    for name, value in changed.items():
        assert compute_entry_hash(**{**FIELDS, name: value}) != base, name


class FakeConn:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, query, params=None):
        return self

    def fetchall(self):
        return self.rows


def build_rows(count):
    rows, prev = [], GENESIS_HASH
    for i in range(count):
        fields = {**FIELDS, "prev_hash": prev, "waiver_id": f"w{i}", "created_at": FIELDS["created_at"] + timedelta(seconds=i)}
        entry_hash = compute_entry_hash(**fields)
        rows.append([fields["waiver_id"], fields["run_id"], fields["adr_page_id"], fields["approver_account_id"],
                     fields["reason"], prev, entry_hash, fields["created_at"]])
        prev = entry_hash
    return rows


def test_verify_chain_accepts_valid_chain():
    assert verify_chain(FakeConn(build_rows(3))) == (True, None)


def test_verify_chain_detects_tampered_row():
    rows = build_rows(3)
    rows[1][4] = "edited reason"
    assert verify_chain(FakeConn(rows)) == (False, "w1")


def test_verify_chain_detects_broken_prev_hash_link():
    rows = build_rows(3)
    rows[2][5] = "f" * 64
    rows[2][6] = compute_entry_hash("f" * 64, *rows[2][:5], rows[2][7])
    assert verify_chain(FakeConn(rows)) == (False, "w2")


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_concurrent_appends_keep_chain_valid():
    import psycopg

    url = os.environ["DATABASE_URL"]
    run_id = str(uuid.uuid4())
    with psycopg.connect(url, autocommit=True) as conn:
        for migration in sorted((Path(__file__).parents[1] / "migrations").glob("*.sql")):
            conn.execute(migration.read_text())
        conn.execute(
            "INSERT INTO verification_runs (run_id, source, jira_issue_key, status, tier2_status, latency_ms)"
            " VALUES (%s, 'judge_sim', 'SF-1', 'BLOCKED', 'OK', 0)",
            (run_id,),
        )

    def append(i):
        with psycopg.connect(url, autocommit=True) as conn:
            return append_waiver(conn, run_id, "adr-1", "acct-1", f"waiver {i}")

    with ThreadPoolExecutor(max_workers=10) as pool:
        entries = list(pool.map(append, range(10)))

    assert len({entry["entry_hash"] for entry in entries}) == 10
    by_seq = sorted(entries, key=lambda entry: entry["seq"])
    assert all(later["prev_hash"] == earlier["entry_hash"] for earlier, later in zip(by_seq, by_seq[1:]))
    with psycopg.connect(url) as conn:
        assert verify_chain(conn) == (True, None)

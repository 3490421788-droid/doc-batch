from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS batches (
                    batch_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    template_filename TEXT NOT NULL,
                    table_filename TEXT NOT NULL,
                    template_path TEXT NOT NULL,
                    table_path TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    config_hash TEXT NOT NULL,
                    preview_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS orders (
                    order_no TEXT PRIMARY KEY,
                    batch_id TEXT NOT NULL,
                    config_hash TEXT NOT NULL,
                    plan_type TEXT NOT NULL,
                    amount_fen INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    short_code TEXT NOT NULL,
                    payment_short_link TEXT NOT NULL,
                    payment_proof TEXT,
                    trade_no TEXT,
                    caller_agent TEXT NOT NULL DEFAULT 'web-console',
                    created_at TEXT NOT NULL,
                    paid_at TEXT,
                    expires_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS payment_events (
                    event_id TEXT PRIMARY KEY,
                    order_no TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    raw_payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_orders_batch_status
                    ON orders(batch_id, status);
                """
            )

    def save_batch(
        self,
        *,
        batch_id: str,
        created_at: str,
        template_filename: str,
        table_filename: str,
        template_path: str,
        table_path: str,
        config: dict[str, Any],
        config_hash: str,
        preview: dict[str, Any],
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO batches (
                    batch_id, created_at, template_filename, table_filename,
                    template_path, table_path, config_json, config_hash, preview_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    created_at,
                    template_filename,
                    table_filename,
                    template_path,
                    table_path,
                    json.dumps(config, ensure_ascii=False),
                    config_hash,
                    json.dumps(preview, ensure_ascii=False),
                ),
            )

    def get_batch(self, batch_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM batches WHERE batch_id = ?", (batch_id,)
            ).fetchone()
            if not row:
                return None
            return {
                "batch_id": row["batch_id"],
                "created_at": row["created_at"],
                "template_filename": row["template_filename"],
                "table_filename": row["table_filename"],
                "template_path": row["template_path"],
                "table_path": row["table_path"],
                "config": json.loads(row["config_json"]),
                "config_hash": row["config_hash"],
                "preview": json.loads(row["preview_json"]),
            }

    def create_order(self, order: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO orders (
                    order_no, batch_id, config_hash, plan_type, amount_fen,
                    status, provider, short_code, payment_short_link,
                    payment_proof, trade_no, caller_agent, created_at, paid_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order["order_no"],
                    order["batch_id"],
                    order["config_hash"],
                    order["plan_type"],
                    order["amount_fen"],
                    order["status"],
                    order["provider"],
                    order["short_code"],
                    order["payment_short_link"],
                    order.get("payment_proof"),
                    order.get("trade_no"),
                    order.get("caller_agent", "web-console"),
                    order["created_at"],
                    order.get("paid_at"),
                    order["expires_at"],
                ),
            )

    def get_order(self, order_no: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM orders WHERE order_no = ?", (order_no,)
            ).fetchone()
            return dict(row) if row else None

    def get_order_by_short_code(self, short_code: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM orders WHERE short_code = ? ORDER BY created_at DESC LIMIT 1",
                (short_code,),
            ).fetchone()
            return dict(row) if row else None

    def get_latest_pending_order(
        self, batch_id: str, config_hash: str, plan_type: str
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM orders
                WHERE batch_id = ? AND config_hash = ? AND plan_type = ? AND status = 'pending'
                ORDER BY created_at DESC LIMIT 1
                """,
                (batch_id, config_hash, plan_type),
            ).fetchone()
            return dict(row) if row else None

    def get_paid_order_for_batch(
        self, batch_id: str, config_hash: str | None = None
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            if config_hash:
                row = conn.execute(
                    """
                    SELECT * FROM orders
                    WHERE batch_id = ? AND config_hash = ? AND status = 'paid'
                    ORDER BY paid_at DESC LIMIT 1
                    """,
                    (batch_id, config_hash),
                ).fetchone()
                if row:
                    return dict(row)
            row = conn.execute(
                """
                SELECT * FROM orders
                WHERE batch_id = ? AND plan_type = 'monthly_pass' AND status = 'paid'
                ORDER BY paid_at DESC LIMIT 1
                """,
                (batch_id,),
            ).fetchone()
            return dict(row) if row else None

    def mark_order_paid(
        self,
        *,
        order_no: str,
        trade_no: str,
        payment_proof: str,
        event_id: str,
        provider: str,
        raw_payload: dict[str, Any],
    ) -> tuple[bool, dict[str, Any] | None]:
        """Idempotently transitions an order to paid and records the payment event."""
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT * FROM orders WHERE order_no = ?", (order_no,)
            ).fetchone()
            if not existing:
                return False, None
            if existing["status"] == "paid":
                return False, dict(existing)

            paid_at = utc_now_iso()
            conn.execute(
                """
                UPDATE orders
                SET status = 'paid', trade_no = ?, payment_proof = ?, paid_at = ?
                WHERE order_no = ? AND status != 'paid'
                """,
                (trade_no, payment_proof, paid_at, order_no),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO payment_events (
                    event_id, order_no, provider, raw_payload, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    order_no,
                    provider,
                    json.dumps(raw_payload, ensure_ascii=False),
                    paid_at,
                ),
            )
            updated = conn.execute(
                "SELECT * FROM orders WHERE order_no = ?", (order_no,)
            ).fetchone()
            return True, dict(updated) if updated else None

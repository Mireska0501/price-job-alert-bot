"""SQLite state: previous price/stock per product URL + alert history."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class StateStore:
    """Small SQLite store. Safe to use as a context manager."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                url TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                price REAL NOT NULL,
                in_stock INTEGER NOT NULL,
                last_seen TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                old_value TEXT,
                new_value TEXT,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    def get_product(self, url: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM products WHERE url = ?", (url,)
        ).fetchone()
        if row is None:
            return None
        return {
            "url": row["url"],
            "title": row["title"],
            "price": row["price"],
            "in_stock": bool(row["in_stock"]),
            "last_seen": row["last_seen"],
        }

    def upsert_product(self, product: dict) -> None:
        self.conn.execute(
            """
            INSERT INTO products (url, title, price, in_stock, last_seen)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                title=excluded.title, price=excluded.price,
                in_stock=excluded.in_stock, last_seen=excluded.last_seen
            """,
            (
                product["url"],
                product["title"],
                product["price"],
                int(bool(product["in_stock"])),
                _utcnow(),
            ),
        )
        self.conn.commit()

    def record_alert(self, alert: dict) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO alerts (url, alert_type, old_value, new_value,
                                message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                alert["url"],
                alert["type"],
                None if alert.get("old") is None else str(alert["old"]),
                None if alert.get("new") is None else str(alert["new"]),
                alert["message"],
                _utcnow(),
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def list_alerts(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            {
                "id": r["id"],
                "url": r["url"],
                "type": r["alert_type"],
                "old": r["old_value"],
                "new": r["new_value"],
                "message": r["message"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "StateStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

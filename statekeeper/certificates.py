"""Persistent storage for Cert Sentinel certificate scan events."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class CertificateEventStore:
    def __init__(self, path: str = "statekeeper.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row

        self.db.execute("""
            CREATE TABLE IF NOT EXISTS certificate_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                domain TEXT NOT NULL,
                status TEXT NOT NULL,
                checked_at TEXT NOT NULL,
                valid_to TEXT,
                days_remaining INTEGER,
                risk_level TEXT NOT NULL,
                risk_score REAL,
                issuer TEXT,
                miner_rank TEXT,
                miner_id TEXT,
                miner_name TEXT,
                signal_hash TEXT,
                cost_usd REAL,
                receipt_hash TEXT,
                verification_source TEXT NOT NULL
            )
        """)

        existing_columns = {
            row["name"] for row in self.db.execute(
                "PRAGMA table_info(certificate_events)"
            )
        }

        for column, definition in (
            ("miner_id", "TEXT"),
            ("miner_name", "TEXT"),
            ("signal_hash", "TEXT"),
        ):
            if column not in existing_columns:
                self.db.execute(
                    f"ALTER TABLE certificate_events ADD COLUMN {column} {definition}"
                )

        self.db.execute("""
            CREATE INDEX IF NOT EXISTS idx_certificate_domain_checked
            ON certificate_events (domain, checked_at)
        """)

        self.db.commit()

    def record(self, event: dict) -> bool:
        """Record an event. Return False if its event_id already exists."""

        required = (
            "event_id",
            "domain",
            "status",
            "checked_at",
            "risk_level",
            "verification_source",
        )

        for field in required:
            if not event.get(field):
                raise ValueError(f"Missing required field: {field}")

        try:
            self.db.execute("""
                INSERT INTO certificate_events (
                    event_id, domain, status, checked_at, valid_to,
                    days_remaining, risk_level, risk_score, issuer,
                    miner_rank, miner_id, miner_name, signal_hash,
                    cost_usd, receipt_hash, verification_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event["event_id"],
                event["domain"].strip().lower(),
                event["status"],
                event["checked_at"],
                event.get("valid_to"),
                event.get("days_remaining"),
                event["risk_level"],
                event.get("risk_score"),
                event.get("issuer"),
                str(event["miner_rank"]) if event.get("miner_rank") is not None else None,
                event.get("miner_id"),
                event.get("miner_name"),
                event.get("signal_hash"),
                event.get("cost_usd"),
                event.get("receipt_hash"),
                event["verification_source"],
            ))

            self.db.commit()
            return True

        except sqlite3.IntegrityError:
            self.db.rollback()
            return False

    def history(self, domain: str) -> list[dict]:
        rows = self.db.execute("""
            SELECT * FROM certificate_events
            WHERE domain = ?
            ORDER BY checked_at ASC, id ASC
        """, (domain.strip().lower(),)).fetchall()

        return [dict(row) for row in rows]

    def latest(self, domain: str) -> dict | None:
        row = self.db.execute("""
            SELECT * FROM certificate_events
            WHERE domain = ?
            ORDER BY checked_at DESC, id DESC
            LIMIT 1
        """, (domain.strip().lower(),)).fetchone()

        return dict(row) if row else None

    def latest_all(self) -> list[dict]:
        rows = self.db.execute("""
            SELECT event.*
            FROM certificate_events AS event
            INNER JOIN (
                SELECT domain, MAX(checked_at) AS latest_checked
                FROM certificate_events
                GROUP BY domain
            ) AS latest
            ON event.domain = latest.domain
            AND event.checked_at = latest.latest_checked
            WHERE event.id = (
                SELECT MAX(newer.id)
                FROM certificate_events AS newer
                WHERE newer.domain = event.domain
                AND newer.checked_at = event.checked_at
            )
            ORDER BY event.domain ASC
        """).fetchall()

        return [dict(row) for row in rows]
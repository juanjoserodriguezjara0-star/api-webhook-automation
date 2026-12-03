"""Core validation, signature verification, and persistence for order webhooks."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

MAX_BODY_BYTES = 64 * 1024
EVENT_TYPES = {"order.created", "order.updated"}
ORDER_STATUSES = {"pending", "paid", "cancelled", "delivered"}
EVENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$")
ORDER_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")


class WebhookError(Exception):
    """An expected webhook request error with an HTTP status code."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ProcessResult:
    status: str
    event_id: str


def sign_payload(secret: str | bytes, body: bytes) -> str:
    """Return a GitHub-style SHA-256 HMAC header value for raw request bytes."""
    key = secret.encode("utf-8") if isinstance(secret, str) else secret
    digest = hmac.new(key, body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(secret: str | bytes, body: bytes, signature: str | None) -> bool:
    """Verify the signature using a constant-time comparison."""
    if not signature or not signature.startswith("sha256="):
        return False
    supplied_digest = signature.removeprefix("sha256=")
    if not re.fullmatch(r"[0-9a-f]{64}", supplied_digest):
        return False
    expected = sign_payload(secret, body).removeprefix("sha256=")
    return hmac.compare_digest(expected, supplied_digest)


def _validate_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise WebhookError("The JSON body must be an object.")

    event_id = payload.get("event_id")
    event_type = payload.get("event_type")
    data = payload.get("data")

    if not isinstance(event_id, str) or not EVENT_ID_PATTERN.fullmatch(event_id):
        raise WebhookError("event_id is required and must contain 1 to 100 safe characters.")
    if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
        raise WebhookError("event_type must be order.created or order.updated.")
    if not isinstance(data, dict):
        raise WebhookError("data must be a JSON object.")

    order_id = data.get("order_id")
    if not isinstance(order_id, str) or not ORDER_ID_PATTERN.fullmatch(order_id):
        raise WebhookError("data.order_id is required and must contain 1 to 64 safe characters.")

    amount_value = data.get("amount")
    if isinstance(amount_value, bool) or not isinstance(amount_value, (int, float, Decimal, str)):
        raise WebhookError("data.amount must be a positive number.")
    try:
        amount = Decimal(str(amount_value))
    except (InvalidOperation, ValueError):
        raise WebhookError("data.amount must be a valid number.") from None
    if not amount.is_finite() or amount <= 0:
        raise WebhookError("data.amount must be greater than zero and finite.")

    currency = data.get("currency")
    if not isinstance(currency, str) or not CURRENCY_PATTERN.fullmatch(currency):
        raise WebhookError("data.currency must be a three-letter uppercase code, such as COP.")

    status = data.get("status")
    if not isinstance(status, str) or status not in ORDER_STATUSES:
        raise WebhookError("data.status must be pending, paid, cancelled, or delivered.")

    return payload


def _raise_json_type_error(value: Any) -> None:
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


class EventRepository:
    """SQLite persistence with a unique event ID for idempotent processing."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS webhook_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    event_type TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    order_status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    received_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_webhook_events_received_at "
                "ON webhook_events(received_at DESC)"
            )

    def save_if_new(self, payload: dict[str, Any]) -> bool:
        data = payload["data"]
        received_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        payload_json = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            default=lambda value: str(value) if isinstance(value, Decimal) else _raise_json_type_error(value),
        )
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO webhook_events
                    (event_id, event_type, order_id, amount, currency,
                     order_status, payload_json, received_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["event_id"],
                    payload["event_type"],
                    data["order_id"],
                    str(Decimal(str(data["amount"]))),
                    data["currency"],
                    data["status"],
                    payload_json,
                    received_at,
                ),
            )
            return cursor.rowcount == 1

    def list_events(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT event_id, event_type, order_id, amount, currency,
                       order_status, received_at
                FROM webhook_events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def summary(self) -> dict[str, Any]:
        with self._connection() as connection:
            total = connection.execute(
                "SELECT COUNT(*) AS total FROM webhook_events"
            ).fetchone()["total"]
            by_type = connection.execute(
                """
                SELECT event_type, COUNT(*) AS total
                FROM webhook_events
                GROUP BY event_type
                ORDER BY event_type
                """
            ).fetchall()
        return {"total_events": total, "by_type": {row["event_type"]: row["total"] for row in by_type}}


class WebhookProcessor:
    """Verify, validate, and store a signed webhook exactly once per event ID."""

    def __init__(self, secret: str, repository: EventRepository) -> None:
        if not isinstance(secret, str) or len(secret) < 16:
            raise ValueError("WEBHOOK_SECRET must contain at least 16 characters.")
        self.secret = secret
        self.repository = repository

    def process(self, body: bytes, signature: str | None) -> ProcessResult:
        if len(body) > MAX_BODY_BYTES:
            raise WebhookError("Request body exceeds the 64 KiB limit.", 413)
        if not verify_signature(self.secret, body, signature):
            raise WebhookError("Invalid or missing webhook signature.", 401)
        try:
            payload = json.loads(body.decode("utf-8"), parse_float=Decimal)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise WebhookError("Request body must contain valid UTF-8 JSON.", 400) from None
        validated = _validate_payload(payload)
        inserted = self.repository.save_if_new(validated)
        return ProcessResult(
            status="processed" if inserted else "duplicate",
            event_id=validated["event_id"],
        )

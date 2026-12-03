from __future__ import annotations

import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from pathlib import Path

from webhook_service import (
    EventRepository,
    WebhookError,
    WebhookProcessor,
    sign_payload,
    verify_signature,
)

SECRET = "test-secret-with-at-least-16-chars"


def make_event(event_id: str = "evt-001") -> dict:
    return {
        "event_id": event_id,
        "event_type": "order.created",
        "data": {
            "order_id": "ORD-001",
            "amount": "125000.50",
            "currency": "COP",
            "status": "paid",
        },
    }


class SignatureTests(unittest.TestCase):
    def test_valid_signature_is_accepted(self) -> None:
        body = b'{"ok":true}'
        self.assertTrue(verify_signature(SECRET, body, sign_payload(SECRET, body)))

    def test_modified_body_is_rejected(self) -> None:
        body = b'{"ok":true}'
        signature = sign_payload(SECRET, body)
        self.assertFalse(verify_signature(SECRET, b'{"ok":false}', signature))

    def test_malformed_signature_is_rejected(self) -> None:
        self.assertFalse(verify_signature(SECRET, b"body", "sha256=not-a-digest"))
        self.assertFalse(verify_signature(SECRET, b"body", None))


class WebhookProcessorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        database = Path(self.temp_dir.name) / "events.sqlite3"
        self.repository = EventRepository(database)
        self.processor = WebhookProcessor(SECRET, self.repository)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _submit(self, payload: dict, secret: str = SECRET):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        return self.processor.process(body, sign_payload(secret, body))

    def test_valid_event_is_saved(self) -> None:
        result = self._submit(make_event())
        self.assertEqual(result.status, "processed")
        self.assertEqual(result.event_id, "evt-001")
        self.assertEqual(self.repository.summary()["total_events"], 1)

    def test_duplicate_event_is_not_saved_twice(self) -> None:
        self.assertEqual(self._submit(make_event()).status, "processed")
        self.assertEqual(self._submit(make_event()).status, "duplicate")
        self.assertEqual(self.repository.summary()["total_events"], 1)


    def test_json_numeric_amount_is_supported(self) -> None:
        body = (
            b'{"event_id":"evt-numeric","event_type":"order.created",'
            b'"data":{"order_id":"ORD-002","amount":125000.50,'
            b'"currency":"COP","status":"paid"}}'
        )
        result = self.processor.process(body, sign_payload(SECRET, body))
        self.assertEqual(result.status, "processed")
        self.assertEqual(self.repository.list_events()[0]["amount"], "125000.50")

    def test_concurrent_replays_only_insert_one_event(self) -> None:
        body = json.dumps(make_event("evt-concurrent"), separators=(",", ":")).encode("utf-8")
        signature = sign_payload(SECRET, body)
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: self.processor.process(body, signature).status, range(8)))
        self.assertEqual(results.count("processed"), 1)
        self.assertEqual(results.count("duplicate"), 7)
        self.assertEqual(self.repository.summary()["total_events"], 1)

    def test_invalid_signature_returns_401(self) -> None:
        body = json.dumps(make_event()).encode()
        with self.assertRaises(WebhookError) as context:
            self.processor.process(body, sign_payload("different-secret-value", body))
        self.assertEqual(context.exception.status_code, 401)

    def test_invalid_json_returns_400(self) -> None:
        body = b"not json"
        with self.assertRaises(WebhookError) as context:
            self.processor.process(body, sign_payload(SECRET, body))
        self.assertEqual(context.exception.status_code, 400)

    def test_non_object_json_is_rejected(self) -> None:
        body = b"[]"
        with self.assertRaises(WebhookError) as context:
            self.processor.process(body, sign_payload(SECRET, body))
        self.assertEqual(context.exception.status_code, 422)

    def test_unknown_event_type_is_rejected(self) -> None:
        event = make_event()
        event["event_type"] = "customer.deleted"
        with self.assertRaises(WebhookError):
            self._submit(event)
        self.assertEqual(self.repository.summary()["total_events"], 0)

    def test_zero_or_negative_amount_is_rejected(self) -> None:
        for amount in ("0", "-10", "NaN", "Infinity"):
            event = make_event()
            event["data"]["amount"] = amount
            with self.subTest(amount=amount), self.assertRaises(WebhookError):
                self._submit(event)

    def test_boolean_amount_is_rejected(self) -> None:
        event = make_event()
        event["data"]["amount"] = True
        with self.assertRaises(WebhookError):
            self._submit(event)


    def test_unhashable_event_type_and_status_are_rejected_cleanly(self) -> None:
        event = make_event()
        event["event_type"] = ["order.created"]
        with self.assertRaises(WebhookError):
            self._submit(event)

        event = make_event()
        event["data"]["status"] = {"value": "paid"}
        with self.assertRaises(WebhookError):
            self._submit(event)

    def test_invalid_currency_is_rejected(self) -> None:
        event = make_event()
        event["data"]["currency"] = "cop"
        with self.assertRaises(WebhookError):
            self._submit(event)

    def test_event_id_is_required(self) -> None:
        event = make_event()
        event["event_id"] = "contains spaces"
        with self.assertRaises(WebhookError):
            self._submit(event)

    def test_large_body_is_rejected(self) -> None:
        body = b" " * (64 * 1024 + 1)
        with self.assertRaises(WebhookError) as context:
            self.processor.process(body, sign_payload(SECRET, body))
        self.assertEqual(context.exception.status_code, 413)

    def test_constructor_rejects_short_secret(self) -> None:
        with self.assertRaises(ValueError):
            WebhookProcessor("short", self.repository)

    def test_events_are_listed_newest_first(self) -> None:
        self._submit(make_event("evt-001"))
        self._submit(make_event("evt-002"))
        ids = [event["event_id"] for event in self.repository.list_events()]
        self.assertEqual(ids, ["evt-002", "evt-001"])


if __name__ == "__main__":
    unittest.main()

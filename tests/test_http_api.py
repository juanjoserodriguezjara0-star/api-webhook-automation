from __future__ import annotations

import json
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import create_server
from webhook_service import sign_payload

SECRET = "test-secret-with-at-least-16-chars"


def event(event_id: str = "evt-api-001") -> dict:
    return {
        "event_id": event_id,
        "event_type": "order.created",
        "data": {
            "order_id": "ORD-API-001",
            "amount": "78000.00",
            "currency": "COP",
            "status": "paid",
        },
    }


class HttpApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.server = create_server("127.0.0.1", 0, SECRET, f"{cls.temp_dir.name}/api.sqlite3")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.temp_dir.cleanup()

    def _request(self, path: str, method: str = "GET", body: bytes | None = None, signature: str | None = None):
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if signature is not None:
            headers["X-Signature-256"] = signature
        request = Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def test_health_route(self) -> None:
        status, payload = self._request("/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")

    def test_webhook_accepts_signed_event(self) -> None:
        body = json.dumps(event(), separators=(",", ":")).encode()
        status, payload = self._request("/webhooks/orders", "POST", body, sign_payload(SECRET, body))
        self.assertEqual(status, 201)
        self.assertEqual(payload["status"], "processed")

    def test_webhook_returns_duplicate_for_replayed_event(self) -> None:
        body = json.dumps(event("evt-api-duplicate"), separators=(",", ":")).encode()
        signature = sign_payload(SECRET, body)
        first_status, _ = self._request("/webhooks/orders", "POST", body, signature)
        second_status, payload = self._request("/webhooks/orders", "POST", body, signature)
        self.assertEqual(first_status, 201)
        self.assertEqual(second_status, 200)
        self.assertEqual(payload["status"], "duplicate")

    def test_webhook_rejects_bad_signature(self) -> None:
        body = json.dumps(event("evt-bad-signature")).encode()
        status, payload = self._request("/webhooks/orders", "POST", body, "sha256=" + "0" * 64)
        self.assertEqual(status, 401)
        self.assertIn("signature", payload["error"].lower())

    def test_events_endpoint_returns_saved_events(self) -> None:
        body = json.dumps(event("evt-api-list"), separators=(",", ":")).encode()
        self._request("/webhooks/orders", "POST", body, sign_payload(SECRET, body))
        status, payload = self._request("/api/events?limit=10")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(payload["summary"]["total_events"], 1)
        self.assertIn("events", payload)

    def test_events_limit_is_validated(self) -> None:
        status, payload = self._request("/api/events?limit=1000")
        self.assertEqual(status, 400)
        self.assertIn("limit", payload["error"])

    def test_unknown_route_returns_404(self) -> None:
        status, _ = self._request("/not-a-route")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()

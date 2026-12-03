"""Minimal REST API and signed webhook receiver using Python's standard library."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from webhook_service import EventRepository, WebhookError, WebhookProcessor


def build_handler(secret: str, database_path: str):
    repository = EventRepository(database_path)
    processor = WebhookProcessor(secret, repository)

    class ApiHandler(BaseHTTPRequestHandler):
        server_version = "PortfolioWebhookAPI/1.0"

        def _send_json(self, status_code: int, payload: dict) -> None:
            encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            parsed = urlsplit(self.path)
            if parsed.path == "/health":
                self._send_json(200, {"status": "ok", "service": "portfolio-webhook-api"})
                return
            if parsed.path == "/api/events":
                query = parse_qs(parsed.query)
                try:
                    limit = int(query.get("limit", ["20"])[0])
                except ValueError:
                    self._send_json(400, {"error": "limit must be an integer between 1 and 100."})
                    return
                if not 1 <= limit <= 100:
                    self._send_json(400, {"error": "limit must be an integer between 1 and 100."})
                    return
                self._send_json(200, {"events": repository.list_events(limit), "summary": repository.summary()})
                return
            self._send_json(404, {"error": "Route not found."})

        def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            if urlsplit(self.path).path != "/webhooks/orders":
                self._send_json(404, {"error": "Route not found."})
                return
            content_length = self.headers.get("Content-Length")
            if content_length is None:
                self._send_json(411, {"error": "Content-Length header is required."})
                return
            try:
                body_size = int(content_length)
            except ValueError:
                self._send_json(400, {"error": "Content-Length must be an integer."})
                return
            if body_size < 0 or body_size > 64 * 1024:
                self._send_json(413, {"error": "Request body exceeds the 64 KiB limit."})
                return
            body = self.rfile.read(body_size)
            if len(body) != body_size:
                self._send_json(400, {"error": "Request body is incomplete."})
                return
            try:
                result = processor.process(body, self.headers.get("X-Signature-256"))
            except WebhookError as error:
                self._send_json(error.status_code, {"error": str(error)})
                return
            status_code = 201 if result.status == "processed" else 200
            self._send_json(status_code, {"status": result.status, "event_id": result.event_id})

        def log_message(self, format_string: str, *args) -> None:
            # Keep logs useful while avoiding dumping request bodies or signatures.
            super().log_message(format_string, *args)

    return ApiHandler


def create_server(host: str, port: int, secret: str, database_path: str) -> ThreadingHTTPServer:
    handler = build_handler(secret, database_path)
    return ThreadingHTTPServer((host, port), handler)

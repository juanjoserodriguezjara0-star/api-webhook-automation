"""Start the local API/webhook server."""

from __future__ import annotations

import os

from app import create_server


def main() -> None:
    secret = os.environ.get("WEBHOOK_SECRET", "")
    if len(secret) < 16:
        raise SystemExit(
            "Set WEBHOOK_SECRET to a value with at least 16 characters before starting the server."
        )
    host = os.environ.get("HOST", "127.0.0.1")
    try:
        port = int(os.environ.get("PORT", "8000"))
    except ValueError:
        raise SystemExit("PORT must be an integer.") from None
    if not 1 <= port <= 65535:
        raise SystemExit("PORT must be between 1 and 65535.")
    database_path = os.environ.get("DATABASE_PATH", "data/events.sqlite3")
    server = create_server(host, port, secret, database_path)
    print(f"API ready at http://{host}:{port}")
    print("Webhook endpoint: POST /webhooks/orders")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

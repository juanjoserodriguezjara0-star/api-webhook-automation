"""Send a signed fictional order event to the local webhook server."""

from __future__ import annotations

import json
import os
import secrets
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from webhook_service import sign_payload


def main() -> int:
    secret = os.environ.get("WEBHOOK_SECRET", "")
    if len(secret) < 16:
        print("Set WEBHOOK_SECRET to a value with at least 16 characters.", file=sys.stderr)
        return 2

    url = os.environ.get("WEBHOOK_URL", "http://127.0.0.1:8000/webhooks/orders")
    event = {
        "event_id": f"demo-{secrets.token_hex(6)}",
        "event_type": "order.created",
        "data": {
            "order_id": f"DEMO-{secrets.token_hex(3).upper()}",
            "amount": "129900.00",
            "currency": "COP",
            "status": "paid",
        },
    }
    body = json.dumps(event, separators=(",", ":")).encode("utf-8")
    request = Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature-256": sign_payload(secret, body),
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=5) as response:
            print(f"HTTP {response.status}")
            print(response.read().decode("utf-8"))
            return 0
    except HTTPError as error:
        print(f"HTTP {error.code}: {error.read().decode('utf-8', errors='replace')}", file=sys.stderr)
        return 1
    except (URLError, TimeoutError) as error:
        print(f"Could not reach webhook server: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

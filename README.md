# API & Webhook Automation — v1.0.0

A Python portfolio project demonstrating how to receive notifications from other applications through **webhooks**, verify their authenticity, validate their data, persist events, and expose the stored information through an HTTP API.

The demo simulates order events from an online store. It uses no real accounts, credentials, or customer data.

## Related portfolio projects

- [CSV Sales Data Cleanup v4.1.1](https://github.com/juanjoserodriguezjara0-star/CSV-Sales-Data-Cleanup-) — conservative CSV cleaning and validation.
- [Sales Report Automation v1.2.1](https://github.com/juanjoserodriguezjara0-star/Sales-Report-Automation) — automated sales reporting.

## What it demonstrates

- Handling HTTP `POST` requests and exposing `GET` endpoints.
- HMAC-SHA256 signature verification against the original request body.
- Payload validation before persistence.
- Idempotency: a unique event ID prevents the same notification from being processed twice.
- SQLite persistence and event/summary queries.
- Explicit HTTP error handling (`400`, `401`, `404`, `411`, `413`, and `422`).
- Unit and integration tests using `unittest`.
- 26 unit and integration tests, with automated execution through GitHub Actions.

## Requirements

- Python 3.10 or newer.
- No third-party packages. The project uses Python's standard library.

## Run locally

Set a development secret with at least 16 characters.

PowerShell:

```powershell
$env:WEBHOOK_SECRET = "demo-secret-change-this-value"
python server.py
```

The service listens at `http://127.0.0.1:8000` by default.

Open a second terminal, set the same secret, and send a signed fictional event:

```powershell
$env:WEBHOOK_SECRET = "demo-secret-change-this-value"
python send_demo_event.py
```

The sender creates a new event ID each time. To test duplicate protection, replay the exact same body and signature twice: the first response is `201 processed` and the replay is `200 duplicate`.

## Endpoints

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Checks service availability. |
| `POST` | `/webhooks/orders` | Receives a signed order event. |
| `GET` | `/api/events` | Lists stored events and a summary. |

Example query: `http://127.0.0.1:8000/api/events?limit=20`. The `limit` parameter accepts values from 1 to 100.

## Webhook payload

See `examples/order_created.json`.

The sender must include the `X-Signature-256` header in the format `sha256=<hex HMAC-SHA256>`. The signature is calculated from the exact HTTP request body bytes using the shared secret.

Accepted rules:

- `event_id`: unique ID containing 1–100 safe characters.
- `event_type`: `order.created` or `order.updated`.
- `data.order_id`: order ID containing 1–64 safe characters.
- `data.amount`: positive, finite number.
- `data.currency`: three uppercase letters, such as `COP`.
- `data.status`: `pending`, `paid`, `cancelled`, or `delivered`.
- Maximum request body: 64 KiB.

## Tests

Run from the project root:

```bash
python -m unittest discover -s tests -v
```

The test suite requires no internet connection or external service.

## Persistence

Events are stored in `data/events.sqlite3` by default. Set `DATABASE_PATH` to use another path.

## Security and scope

- Do not commit secrets. Configure `WEBHOOK_SECRET` as an environment variable.
- The server binds to `127.0.0.1` by default. The `/api/events` endpoint has no authentication and is intended for local demonstration only. Do not expose this service directly to the public internet or use real customer/commercial data.
- A production deployment would need authentication/authorization for read endpoints, HTTPS behind a reverse proxy, secret rotation, rate limiting, observability, backups, and data-retention rules.
- This example verifies event authenticity and structure; it does not confirm a payment with a payment provider or replace checks against the source system.
- Duplicate detection uses `event_id`; it does not deduplicate separate event IDs for the same order.
- No distributed queue or downstream job retry system is included. SQLite is suitable for this local demo, not a highly available production design.

See `docs/ARQUITECTURA_Y_SEGURIDAD.md` for the design and trade-offs.

# Changelog

## 1.0.0 - 2026-12-03

- Initial portfolio release.
- Signed order webhook receiver with HMAC-SHA256 verification.
- Payload validation and 64 KiB request size limit.
- SQLite persistence with unique event IDs for idempotent processing.
- REST endpoints for health, event listing, and event summary.
- Demo event sender, sample payload, architecture notes, and unit/integration tests.

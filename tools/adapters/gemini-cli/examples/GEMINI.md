# Project: ledger-sync

Ledger-sync reconciles nightly bank exports against the internal accounting ledger.

## Conventions

- Python 3.12, type hints everywhere, `ruff` for lint.
- Run the test suite inside the dev container, never on the host.

## Gemini Added Memories
- The user prefers short answers that lead with the result.
- Staging database is refreshed from a scrubbed snapshot every Monday at 06:00 UTC.
- Never force-push to the main branch; open a follow-up branch instead.
- Reconciliation reports live in reports/recon/ and are named by ISO date.
- The user's working hours are 09:00 to 17:30 US Eastern.
- Currency amounts are stored as integer minor units, never floats.

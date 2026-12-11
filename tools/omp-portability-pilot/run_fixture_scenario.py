"""Run the v0.6.1 portability fixture's documented five-step exchange sequence."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from adapter import FMPExchangeAdapter


def _expect(report: Any, **expected: int) -> dict[str, Any]:
    actual = asdict(report)
    for field, value in expected.items():
        observed = actual[field]
        if observed != value:
            raise AssertionError(f"expected {field}={value}, got {observed}; report={actual}")
    if actual["errors"]:
        raise AssertionError(f"adapter reported errors: {actual['errors']}")
    return actual


def run(fixture_root: Path) -> dict[str, Any]:
    adapter = FMPExchangeAdapter()
    try:
        outputs = {
            "first_history_import": _expect(
                adapter.import_bundle(fixture_root / "case-01-history"), imported=3
            ),
            "duplicate_history_import": _expect(
                adapter.import_bundle(fixture_root / "case-01-history"), skipped_duplicate=3
            ),
            "apply_tombstones": _expect(
                adapter.import_bundle(fixture_root / "case-02-forgets"), tombstones_applied=2
            ),
            "replay_after_tombstones": _expect(
                adapter.import_bundle(fixture_root / "case-01-history"),
                skipped_forgotten=2,
                skipped_duplicate=1,
            ),
            "same_identifier_different_origin": _expect(
                adapter.import_bundle(fixture_root / "case-03-other-origin"), imported=1
            ),
        }
        records = adapter.export_inline(selection="history")["memories"]
        identities = sorted((r["origin"], r["identifier"], r["rev"]) for r in records)
        expected = sorted(
            [
                (
                    "store:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    "11111111-1111-4111-8111-111111111111",
                    "rev-b",
                ),
                (
                    "store:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                    "22222222-2222-4222-8222-222222222222",
                    "rev-d",
                ),
            ]
        )
        if identities != expected:
            raise AssertionError(f"unexpected final identities: {identities!r}")
        return {"status": "PASS", "steps": outputs, "final_identities": identities}
    finally:
        adapter.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fixture-root",
        type=Path,
        default=Path(__file__).parent / "v061_rebuild",
    )
    args = parser.parse_args()
    print(json.dumps(run(args.fixture_root), indent=2))


if __name__ == "__main__":
    main()

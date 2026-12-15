"""Run the FMP adapter against Ben's conformance, fuzz, and local fixture scenarios."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from adapter import FMPExchangeAdapter
from omp_eval.conformance import run_conformance_suite, run_fuzz_suite
from run_fixture_scenario import run as run_fixture


def run(bundle_count: int = 50, seed: int = 1337) -> dict[str, Any]:
    conformance = run_conformance_suite(FMPExchangeAdapter, store_name="FMPExchangeAdapter")
    fuzz = run_fuzz_suite(FMPExchangeAdapter, seed=seed, bundle_count=bundle_count)
    fixture = run_fixture(Path(__file__).parent / "v061_rebuild")
    result = {
        "conformance": {
            "passed": conformance.passed,
            "failed": conformance.failed,
            "na": conformance.na,
            "summary_by_profile": conformance.summary_by_profile,
            "failures": [
                {"check_id": c.check_id, "name": c.name, "detail": c.detail}
                for c in conformance.checks
                if c.status == "FAIL"
            ],
        },
        "fuzz": fuzz,
        "fixture_scenario": fixture,
    }
    if result["conformance"]["failed"] or not fuzz.get("all_passed") or fixture["status"] != "PASS":
        raise AssertionError(json.dumps(result, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-count", type=int, default=50)
    parser.add_argument("--seed", type=int, default=1337)
    args = parser.parse_args()
    print(json.dumps(run(bundle_count=args.bundle_count, seed=args.seed), indent=2))


if __name__ == "__main__":
    main()

"""Exercise MacPaw Portable Memory's OMP adapter against the rebuilt OMP fixtures.

Run with the independent SDK checkout on PYTHONPATH, for example:
PYTHONPATH=portable-memory-review:omp-sprint/tools/omp-portability-pilot \
  python omp-sprint/tools/omp-portability-pilot/run_portable_memory_interop.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from portable_memory.adapters.omp import OMPAdapter
from portable_memory.validator import BundleValidator


FIXTURE_ROOT = Path(__file__).parent / "v061_rebuild"


def _read_memories(directory: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (directory / "memories.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _normal_form(memories: list[dict[str, Any]], default_origin: str) -> list[str]:
    normalized = []
    for memory in memories:
        value = dict(memory)
        if value.get("origin") == default_origin:
            value.pop("origin")
        normalized.append(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
    return sorted(normalized)


def _roundtrip(case_name: str) -> dict[str, Any]:
    source = FIXTURE_ROOT / case_name
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    original = _read_memories(source)
    with tempfile.TemporaryDirectory(prefix="omp-portable-memory-") as tmp:
        root = Path(tmp)
        imported = OMPAdapter.from_omp(source, root / "pm-bundle")
        validation = BundleValidator().validate(root / "pm-bundle")
        exported = OMPAdapter.to_omp(root / "pm-bundle", root / "omp-roundtrip")
        returned = _read_memories(root / "omp-roundtrip")
        roundtrip_manifest = json.loads((root / "omp-roundtrip" / "manifest.json").read_text(encoding="utf-8"))

    input_keys = {
        (memory.get("origin", manifest["origin"]), memory["identifier"], memory.get("rev"))
        for memory in original
    }
    returned_keys = {
        (
            memory.get("origin", roundtrip_manifest["origin"]),
            memory["identifier"],
            memory.get("rev"),
        )
        for memory in returned
    }
    return {
        "case": case_name,
        "imported_as_foreign": imported.foreign,
        "native_records": imported.native,
        "tombstones": imported.tombstones,
        "warnings": imported.warnings,
        "portable_bundle_valid": validation.ok,
        "portable_bundle_issues": validation.issues,
        "input_count": len(original),
        "returned_count": len(returned),
        "missing_identities": sorted(input_keys - returned_keys),
        "extra_identities": sorted(returned_keys - input_keys),
        "objects_equal_after_origin_normalization": _normal_form(original, manifest["origin"])
        == _normal_form(returned, manifest["origin"]),
        "portable_memory_export_origin": exported.origin,
    }


def run() -> dict[str, Any]:
    history = _roundtrip("case-01-history")
    other_origin = _roundtrip("case-03-other-origin")
    tombstone_bundle = FIXTURE_ROOT / "case-02-forgets"
    try:
        with tempfile.TemporaryDirectory(prefix="omp-portable-memory-tombstone-") as tmp:
            OMPAdapter.from_omp(tombstone_bundle, Path(tmp) / "pm-bundle")
        tombstone_stream_result = {"accepted": True, "error": None}
    except Exception as exc:  # report this adapter's public input behavior verbatim
        tombstone_stream_result = {"accepted": False, "error": f"{type(exc).__name__}: {exc}"}
    return {
        "sdk": "MacPaw portable-memory main (independent Python SDK)",
        "history_result": history,
        "single_record_other_origin_result": other_origin,
        "separate_tombstone_file_result": tombstone_stream_result,
        "summary": "history revision loss and separate tombstone-file incompatibility observed; single-record other-origin round-trip preserved",
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))

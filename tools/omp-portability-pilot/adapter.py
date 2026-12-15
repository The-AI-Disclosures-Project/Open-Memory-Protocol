"""FMP-backed storage core for the OMP v0.6 exchange pilot.

This is intentionally a local adapter candidate for Ben's omp-eval ExchangeCapable
interface. The OMP objects are preserved in FMP inference metadata; FMP v0.1 itself
does not define OMP origins, revisions, or tombstones.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from fmp.schema import CreatedBy, InferenceUpload, MemoryType
from fmp.store import SQLiteStore
from omp_eval.adapter import ImportReport
from omp_eval.interchange import read_bundle, write_bundle
from omp_eval.schema import (
    is_valid_uuid_lower,
    utc_now_iso,
    validate_memory_object,
    validate_tombstone,
)


_OMP_KEY = "omp.portability_pilot"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS omp_exchange_records (
  origin TEXT NOT NULL, identifier TEXT NOT NULL, rev TEXT NOT NULL,
  fmp_id TEXT NOT NULL UNIQUE, record_json TEXT NOT NULL,
  PRIMARY KEY (origin, identifier, rev)
);
CREATE TABLE IF NOT EXISTS omp_exchange_tombstones (
  origin TEXT NOT NULL, identifier TEXT NOT NULL, rev TEXT NOT NULL DEFAULT '*',
  tombstone_json TEXT NOT NULL,
  PRIMARY KEY (origin, identifier, rev)
);
"""


class FMPExchangeAdapter:
    """Store OMP exchange records inside an FMP SQLiteStore.

    Constructor accepts an optional path to an FMP SQLite database and an optional
    stable origin. Inline export defaults to SPEC flat format.
    """

    def __init__(self, path: str | Path = ":memory:", origin: str | None = None) -> None:
        self.store = SQLiteStore(path)
        self.origin = origin or f"store:{uuid.uuid4()}"
        self.store._conn.executescript(_SCHEMA)

    def close(self) -> None:
        self.store._conn.close()

    def import_inline(self, payload: dict[str, Any]) -> ImportReport:
        report = ImportReport()
        manifest = payload.get("manifest") or {
            key: value for key, value in payload.items() if key not in {"memories", "tombstones"}
        }
        default_origin = manifest.get("origin")
        if not isinstance(default_origin, str) or not default_origin:
            report.errors.append("manifest.origin is required")
            return report
        conn = self.store._conn
        incoming_by_origin: dict[str, set[str]] = {}
        for raw in payload.get("memories", []):
            incoming_origin = raw.get("origin", default_origin)
            if isinstance(incoming_origin, str) and isinstance(raw.get("identifier"), str):
                incoming_by_origin.setdefault(incoming_origin, set()).add(raw["identifier"])
        for raw in payload.get("tombstones", []):
            tomb = dict(raw)
            origin = tomb.get("origin", default_origin)
            identifier = tomb.get("identifier")
            if not origin or not identifier:
                report.errors.append("tombstone requires origin and identifier")
                continue
            tomb_errors = validate_tombstone(tomb)
            if tomb_errors:
                report.errors.extend(tomb_errors)
                continue
            rev = tomb.get("rev", "*")
            conn.execute(
                "INSERT OR REPLACE INTO omp_exchange_tombstones VALUES (?,?,?,?)",
                (origin, identifier, rev, json.dumps(tomb, sort_keys=True)),
            )
            rows = conn.execute(
                "SELECT fmp_id, rev FROM omp_exchange_records WHERE origin=? AND identifier=?",
                (origin, identifier),
            ).fetchall()
            for row in rows:
                if rev == "*" or row["rev"] == rev:
                    self.store.delete(MemoryType.inference, row["fmp_id"])
                    conn.execute(
                        "DELETE FROM omp_exchange_records WHERE origin=? AND identifier=? AND rev=?",
                        (origin, identifier, row["rev"]),
                    )
            report.tombstones_applied += 1

        for raw in payload.get("memories", []):
            record = dict(raw)
            origin = record.pop("origin", default_origin)
            identifier, rev = record.get("identifier"), record.get("rev")
            if not origin or not identifier or not rev:
                report.errors.append("memory requires identifier and rev; origin comes from manifest or record")
                continue
            if not is_valid_uuid_lower(identifier):
                report.errors.append(f"{identifier!r}: identifier must be a lowercase RFC 9562 UUID")
                continue
            validation_errors = validate_memory_object(record, profile="minimal")
            if validation_errors:
                report.errors.extend(validation_errors)
                continue
            if conn.execute(
                "SELECT 1 FROM omp_exchange_tombstones WHERE origin=? AND identifier=? AND (rev='*' OR rev=?)",
                (origin, identifier, rev),
            ).fetchone():
                report.skipped_forgotten += 1
                continue
            existing = conn.execute(
                "SELECT record_json FROM omp_exchange_records WHERE origin=? AND identifier=? AND rev=?",
                (origin, identifier, rev),
            ).fetchone()
            if existing:
                if json.loads(existing["record_json"]) == record:
                    report.skipped_duplicate += 1
                else:
                    # Same protocol identity with different bytes/fields is not a duplicate.
                    # Preserve the receiver's existing copy and surface the conflict.
                    report.errors.append(f"conflicting payload for {origin}/{identifier}/{rev}; existing revision preserved")
                    if json.loads(existing["record_json"]).get("checksum") != record.get("checksum"):
                        report.rejected_checksum_mismatch += 1
                continue
            body = record.get("body")
            if not isinstance(body, str):
                report.errors.append(f"{identifier}/{rev}: pilot currently stores text/plain body strings only")
                continue
            # Preserve unresolved links and make their status explicit for downstream consumers.
            known_ids = incoming_by_origin.get(origin, set()) | {
                row[0]
                for row in conn.execute(
                    "SELECT identifier FROM omp_exchange_records WHERE origin=?", (origin,)
                ).fetchall()
            }
            for link in record.get("links", []):
                if not isinstance(link, dict):
                    continue
                unresolved_memory_link = (
                    link.get("type", "memory") == "memory"
                    and link.get("target") not in known_ids
                    and link.get("target") != identifier
                )
                if unresolved_memory_link:
                    link["dangling"] = True
                if link.get("dangling") is True:
                    report.dangling_links_kept += 1
            upload = InferenceUpload(
                content=body,
                date=record.get("updated_at") or record.get("created_at") or "1970-01-01T00:00:00Z",
                created_by=CreatedBy(kind="memory_provider", name="OMP portability pilot"),
                metadata={_OMP_KEY: {"origin": origin, "record": record}},
            )
            fmp_id = self.store.upload_inferences([upload])[0]
            conn.execute(
                "INSERT INTO omp_exchange_records VALUES (?,?,?,?,?)",
                (origin, identifier, rev, fmp_id, json.dumps(record, sort_keys=True)),
            )
            report.imported += 1
        return report

    def export_inline(
        self,
        *,
        selection: str = "snapshot",
        intent: str = "copy",
        format_style: str = "spec_flat",
    ) -> dict[str, Any]:
        if selection not in {"history", "snapshot", "selection"}:
            raise ValueError("selection must be 'history', 'snapshot', or 'selection'")
        if format_style not in {"spec_flat", "runtime_nested"}:
            raise ValueError("format_style must be 'spec_flat' or 'runtime_nested'")
        conn = self.store._conn
        rows = conn.execute(
            "SELECT origin, identifier, rev, record_json FROM omp_exchange_records ORDER BY origin, identifier, rev"
        ).fetchall()
        records = [json.loads(r["record_json"]) | {"origin": r["origin"]} for r in rows]
        if selection == "snapshot":
            # Retain only records not named as superseded by another stored revision.
            superseded = {
                (r.get("origin"), r.get("identifier"), rev)
                for r in records
                for rev in list(r.get("ancestors", [])) + [
                    link.get("rev") for link in r.get("links", [])
                    if link.get("rel") == "supersedes" and link.get("target") == r.get("identifier")
                ]
            }
            records = [r for r in records if (r["origin"], r["identifier"], r["rev"]) not in superseded]
        tombstones = [
            json.loads(r["tombstone_json"]) | {"origin": r["origin"]}
            for r in conn.execute("SELECT * FROM omp_exchange_tombstones ORDER BY origin, identifier, rev")
        ]
        manifest = {
            "protocol_version": "0.6", "origin": self.origin,
            "exported_at": utc_now_iso(), "profiles": ["minimal"],
            "selection": selection, "intent": intent,
        }
        if format_style == "runtime_nested":
            return {"manifest": manifest, "memories": records, "tombstones": tombstones}
        return {**manifest, "tombstones": tombstones, "memories": records}

    def import_bundle(self, src: Path) -> ImportReport:
        parsed = read_bundle(Path(src))
        return self.import_inline(
            {"manifest": parsed.manifest, "tombstones": parsed.tombstones, "memories": parsed.memories}
        )

    def export_bundle(
        self,
        dest: Path,
        *,
        archive: str | None = None,
        selection: str = "snapshot",
        intent: str = "copy",
    ) -> Path:
        dest = Path(dest)
        if archive not in {None, "zip", "tar"}:
            raise ValueError("archive must be None, 'zip', or 'tar'")
        payload = self.export_inline(selection=selection, intent=intent)
        return write_bundle(
            dest,
            origin=payload["origin"],
            tombstones=payload["tombstones"],
            memories=payload["memories"],
            selection=selection,
            intent=intent,
            profiles=payload.get("profiles"),
            archive=archive,
        )

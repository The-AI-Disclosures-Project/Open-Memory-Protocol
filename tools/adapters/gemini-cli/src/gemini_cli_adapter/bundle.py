# SPDX-License-Identifier: Apache-2.0
"""OMP v0.6 export in bundle form (SPEC 4.1): manifest.json plus memories.jsonl."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "0.6"
MEDIA_TYPE = "text/markdown"


def timestamp(epoch: float) -> str:
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc).isoformat()


def epoch(ts: str) -> float:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


def checksum(identifier: str, created_at: str, media_type: str, body: str) -> str:
    """SPEC 1.2 recipe: each covered field + "\\n", then the body bytes."""
    h = hashlib.sha256()
    for part in (identifier, created_at, media_type):
        h.update(part.encode("utf-8") + b"\n")
    h.update(body.encode("utf-8"))
    return "sha256:" + h.hexdigest()


def origin(store_dir: Path, name: str) -> str:
    """`origin` is minted once per store (4.1) and kept beside it."""
    p = store_dir / name
    if p.is_file():
        return p.read_text(encoding="utf-8").strip()
    value = f"store:{uuid.uuid4()}"
    p.write_text(value + "\n", encoding="utf-8")
    return value


def write(records: list[dict[str, Any]], out: Path, origin: str, origin_name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    jsonl = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    (out / "memories.jsonl").write_text(jsonl, encoding="utf-8")
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "origin": origin,
        "origin_name": origin_name,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profiles": ["minimal"],
        "selection": "snapshot",
        "intent": "copy",
        "media_types": [MEDIA_TYPE],
        "files": [
            {
                "path": "memories.jsonl",
                "kind": "memories",
                "count": len(records),
                "checksum": "sha256:" + hashlib.sha256(jsonl.encode()).hexdigest(),
            }
        ],
    }
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (out / "manifest.json").write_text(text, encoding="utf-8")


def load_records(export: Path) -> list[dict[str, Any]]:
    """Memory objects from a bundle directory or an inline-form JSON file (4.1)."""
    if export.is_file():
        return list(json.loads(export.read_text(encoding="utf-8")).get("memories", []))
    manifest = json.loads((export / "manifest.json").read_text(encoding="utf-8"))
    recs = []
    for entry in manifest.get("files", []):
        if entry.get("kind") != "memories":
            continue
        with (export / entry["path"]).open(encoding="utf-8") as f:
            recs += [json.loads(line) for line in f if line.strip()]
    return recs

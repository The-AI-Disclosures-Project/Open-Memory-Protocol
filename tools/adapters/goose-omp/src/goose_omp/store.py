"""A local Open Memory Protocol store: one append-only JSON Lines log of
memory revisions and tombstones (SPEC.md v0.6.1, RUNTIME.md v0.1 Part 3).

Nothing is ever erased. `forget` writes a tombstone that seals what it
covers: a sealed revision is never recalled, looked up or exported again,
and an older copy can't bring it back, but its line stays in the log. This
is a deliberate difference from RUNTIME 3.4, which erases content; see the
README."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "0.6.1"
FORGET_REASONS = ("user_request", "legal", "retention_expiry", "error")
REMEMBER_FIELDS = {
    "body", "media_type", "body_encoding", "title", "tags", "path", "valid_from", "valid_until",
    "links", "evidence", "identifier", "origin", "supersedes", "space", "session_id",
    "provenance_hint", "idempotency_key",
}
SYSTEM_FIELDS = {
    "rev", "ancestors", "scope", "access", "provenance", "checksum", "created_at", "updated_at",
    "consent", "risk", "protocol_version", "version", "weight",
}
ANCESTORS_KEPT = 32
WORD = re.compile(r"[a-z0-9]+")


def default_store_path() -> Path:
    configured = os.environ.get("GOOSE_OMP_STORE")
    if configured:
        return Path(configured)
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "goose-omp" / "store.jsonl"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def mint_rev(identifier: str, parents: list[str], body: str) -> str:
    """A hash over the revision and its parents (SPEC 3.3.1)."""
    digest = hashlib.sha256("\n".join([identifier, *sorted(parents), body]).encode()).hexdigest()
    return digest[:16]


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _parents(memory: dict[str, Any]) -> list[str]:
    return [
        link["rev"]
        for link in memory.get("links") or []
        if link.get("rel") == "supersedes" and link.get("target") == memory["identifier"] and isinstance(link.get("rev"), str)
    ]


@dataclass
class Store:
    path: Path
    origin: str = ""
    revisions: list[dict[str, Any]] = field(default_factory=list)
    tombstones: list[dict[str, Any]] = field(default_factory=list)
    idempotency: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def open(cls, path: Path | None = None) -> "Store":
        store = cls(path or default_store_path())
        if store.path.exists():
            for line in store.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    store._apply(json.loads(line))
        if not store.origin:
            store._append({"kind": "origin", "origin": f"store:{uuid.uuid4()}"})
        return store

    def _apply(self, entry: dict[str, Any]) -> None:
        kind = entry.get("kind")
        if kind == "origin":
            self.origin = entry["origin"]
        elif kind == "memory":
            self.revisions.append(entry["memory"])
        elif kind == "tombstone":
            self.tombstones.append(entry["tombstone"])
        elif kind == "idempotency":
            self.idempotency[entry["key"]] = entry["response"]

    def _append(self, entry: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._apply(entry)

    def append_memory(self, memory: dict[str, Any]) -> None:
        self._append({"kind": "memory", "memory": memory})

    # Identity and lifecycle

    def _origin_of(self, memory: dict[str, Any]) -> str:
        return memory.get("origin", self.origin)

    def _versions(self, identifier: str, origin: str) -> list[dict[str, Any]]:
        return [m for m in self.revisions if m["identifier"] == identifier and self._origin_of(m) == origin]

    def is_sealed(self, memory: dict[str, Any]) -> bool:
        origin = self._origin_of(memory)
        return any(
            t["identifier"] == memory["identifier"]
            and t.get("origin", self.origin) == origin
            and t.get("rev") in (None, memory["rev"])
            for t in self.tombstones
        )

    def _retired(self, identifier: str, origin: str) -> bool:
        return any(
            t["identifier"] == identifier and t.get("origin", self.origin) == origin and "rev" not in t
            for t in self.tombstones
        )

    def heads(self, identifier: str, origin: str | None = None) -> list[dict[str, Any]]:
        versions = self._versions(identifier, origin or self.origin)
        superseded = {rev for m in versions for rev in [*_parents(m), *(m.get("ancestors") or [])]}
        return [m for m in versions if m["rev"] not in superseded]

    def current(self) -> list[dict[str, Any]]:
        """Every head nothing seals: what recall and the digest may serve."""
        seen: set[tuple[str, str]] = set()
        result = []
        for memory in self.revisions:
            key = (self._origin_of(memory), memory["identifier"])
            if key in seen:
                continue
            seen.add(key)
            result.extend(m for m in self.heads(key[1], key[0]) if not self.is_sealed(m))
        return result

    def conflict_id(self, identifier: str, origin: str) -> str | None:
        heads = [m for m in self.heads(identifier, origin) if not self.is_sealed(m)]
        if len(heads) < 2:
            return None
        return "conflict:" + hashlib.sha256(" ".join(sorted(m["rev"] for m in heads)).encode()).hexdigest()[:12]

    # Runtime calls (RUNTIME Part 4)

    def remember(self, request: dict[str, Any], *, author: dict[str, Any], human: str | None = None) -> dict[str, Any]:
        key = request.get("idempotency_key")
        if isinstance(key, str) and key in self.idempotency:
            return self.idempotency[key]
        response = self._remember(request, author=author, human=human)
        if isinstance(key, str):
            self._append({"kind": "idempotency", "key": key, "response": response, "at": now_iso()})
        return response

    def _remember(self, request: dict[str, Any], *, author: dict[str, Any], human: str | None) -> dict[str, Any]:
        body = request.get("body")
        if not isinstance(body, str) or not body:
            return {"receipt": {"outcome": "rejected", "reason": "invalid"}}
        ignored = sorted(k for k in request if k in SYSTEM_FIELDS or (k not in REMEMBER_FIELDS and not k.startswith(".")))
        identifier = request.get("identifier")
        supersedes = request.get("supersedes")
        if (identifier is None) != (supersedes is None):
            return {"receipt": {"outcome": "rejected", "reason": "invalid"}}

        provenance = [
            {"id": hint["id"], "kind": "human", "contribution": hint["contribution"], "at": now_iso()}
            for hint in request.get("provenance_hint") or []
            if isinstance(hint, dict) and hint.get("id") == human and hint.get("contribution") in ("instructed", "approved", "edited")
        ]
        if len(provenance) != len(request.get("provenance_hint") or []):
            ignored.append("provenance_hint")
        provenance.append({**author, "contribution": "authored", "at": now_iso()})

        memory: dict[str, Any] = {
            "identifier": identifier or str(uuid.uuid4()),
            "protocol_version": PROTOCOL_VERSION,
            "media_type": request.get("media_type") or "text/plain",
            "created_at": now_iso(),
            "body": body,
        }
        for name in ("body_encoding", "title", "tags", "path", "valid_from", "valid_until", "evidence"):
            if name in request:
                memory[name] = request[name]
        links = [l for l in request.get("links") or [] if not (l.get("rel") == "supersedes" and l.get("target") == identifier)]

        outcome = "created"
        heads: list[str] = []
        if identifier is not None:
            origin = request.get("origin", self.origin)
            versions = self._versions(identifier, origin)
            if not versions:
                return {"receipt": {"outcome": "rejected", "reason": "unknown_identifier"}}
            if self._retired(identifier, origin):
                return {"receipt": {"outcome": "rejected", "reason": "forgotten"}}
            held = {m["rev"] for m in versions}
            if not isinstance(supersedes, list) or not supersedes or any(rev not in held for rev in supersedes):
                return {"receipt": {"outcome": "rejected", "reason": "invalid"}}
            if origin != self.origin:
                memory["origin"] = origin
            links = [{"rel": "supersedes", "target": identifier, "rev": rev} for rev in supersedes] + links
            memory["ancestors"] = self._ancestors(versions, supersedes)
            memory["created_at"] = min(m["created_at"] for m in versions)
            memory["updated_at"] = now_iso()
            remaining = [m["rev"] for m in self.heads(identifier, origin) if m["rev"] not in supersedes]
            outcome = "branched" if remaining else "updated"
            heads = remaining
        if links:
            memory["links"] = links
        memory["provenance"] = provenance
        memory.update({k: v for k, v in request.items() if k.startswith(".")})
        if "session_id" in request:
            memory[".goose_omp.session_id"] = request["session_id"]
        memory["rev"] = mint_rev(memory["identifier"], supersedes or [], body + memory["updated_at" if "updated_at" in memory else "created_at"])
        self._append({"kind": "memory", "memory": memory})

        receipt: dict[str, Any] = {"outcome": outcome}
        if outcome == "branched":
            receipt["heads"] = [memory["rev"], *heads]
            receipt["conflict"] = self.conflict_id(memory["identifier"], self._origin_of(memory))
        if ignored:
            receipt["ignored"] = sorted(set(ignored))
        return {"identifier": memory["identifier"], "rev": memory["rev"], "receipt": receipt}

    def _ancestors(self, versions: list[dict[str, Any]], parents: list[str]) -> list[str]:
        by_rev = {m["rev"]: m for m in versions}
        order, queue = [], list(parents)
        while queue and len(order) < ANCESTORS_KEPT:
            rev = queue.pop(0)
            if rev in order:
                continue
            order.append(rev)
            if rev in by_rev:
                queue.extend(_parents(by_rev[rev]))
        return order

    def recall(self, request: dict[str, Any]) -> dict[str, Any]:
        query = request.get("query")
        if not isinstance(query, str) or not query.strip():
            return {"results": []}
        words = set(WORD.findall(query.lower()))
        valid_at = _time(request.get("valid_at")) or datetime.now(timezone.utc)
        tags = set(request.get("tags") or [])
        limit = max(1, min(int(request.get("limit") or 5), 50))
        scored = []
        for memory in self.current():
            if not _valid(memory, valid_at):
                continue
            if tags and not tags <= set(memory.get("tags") or []):
                continue
            if request.get("path_prefix") and not str(memory.get("path", "")).startswith(request["path_prefix"]):
                continue
            created = _time(memory.get("created_at"))
            if request.get("created_after") and created and created <= _time(request["created_after"]):
                continue
            if request.get("created_before") and created and created >= _time(request["created_before"]):
                continue
            text = set(WORD.findall(" ".join([memory["body"], memory.get("title", ""), *(memory.get("tags") or [])]).lower()))
            overlap = len(words & text)
            if overlap:
                scored.append((overlap / len(words), memory.get("updated_at", memory["created_at"]), memory))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        results = []
        for score, _, memory in scored[:limit]:
            entry: dict[str, Any] = {"memory": runtime_view(memory), "score": round(score, 3)}
            conflict = self.conflict_id(memory["identifier"], self._origin_of(memory))
            if conflict:
                entry["conflict"] = conflict
            results.append(entry)
        return {"results": results}

    def lookup(self, request: dict[str, Any]) -> dict[str, Any]:
        identifier = request.get("identifier")
        origin = request.get("origin", self.origin)
        if not isinstance(identifier, str):
            return {"error": "not_found"}
        if "rev" in request:
            found = [m for m in self._versions(identifier, origin) if m["rev"] == request["rev"]]
        else:
            found = self.heads(identifier, origin)
        found = [m for m in found if not self.is_sealed(m)]
        if not found:
            return {"error": "not_found"}
        conflict = self.conflict_id(identifier, origin)
        return {"results": [{"memory": runtime_view(m), **({"conflict": conflict} if conflict and "rev" not in request else {})} for m in found]}

    def forget(self, request: dict[str, Any], *, by: dict[str, Any]) -> dict[str, Any]:
        """Seals, never erases: see the module docstring."""
        identifier = request.get("identifier")
        origin = request.get("origin", self.origin)
        if request.get("reason") not in FORGET_REASONS:
            return {"receipt": {"outcome": "rejected", "reason": "invalid"}}
        versions = self._versions(identifier, origin) if isinstance(identifier, str) else []
        if not versions:
            return {"receipt": {"outcome": "rejected", "reason": "not_found"}}
        if "rev" in request and request["rev"] not in {m["rev"] for m in versions}:
            return {"receipt": {"outcome": "rejected", "reason": "invalid"}}
        tombstone = {"identifier": identifier, "forgotten_at": now_iso(), "reason": request["reason"]}
        if "rev" in request:
            tombstone["rev"] = request["rev"]
        if origin != self.origin:
            tombstone["origin"] = origin
        tombstone["provenance"] = [{**by, "contribution": "forgot", "at": tombstone["forgotten_at"]}]
        self._append({"kind": "tombstone", "tombstone": tombstone})
        return {"receipt": {"outcome": "forgotten"}}

    # Exchange (SPEC Part 4)

    def export(self) -> dict[str, Any]:
        memories = [{**m, "origin": self._origin_of(m)} if "origin" in m else m for m in self.revisions if not self.is_sealed(m)]
        per_identifier: dict[tuple[str, str], int] = {}
        for m in memories:
            key = (self._origin_of(m), m["identifier"])
            per_identifier[key] = per_identifier.get(key, 0) + 1
        return {
            "protocol_version": PROTOCOL_VERSION,
            "profiles": ["minimal"],
            "origin": self.origin,
            "origin_name": "goose-omp",
            "exported_at": now_iso(),
            "selection": "history" if any(n > 1 for n in per_identifier.values()) else "snapshot",
            "intent": "copy",
            "media_types": sorted({m["media_type"] for m in memories}),
            "tombstones": list(self.tombstones),
            "memories": memories,
        }

    def import_export(self, export: dict[str, Any]) -> list[dict[str, Any]]:
        if "manifest" in export:
            manifest, tombstones, memories = export["manifest"], export.get("tombstones") or [], export.get("memories") or []
        else:
            manifest, tombstones, memories = export, export.get("tombstones") or [], export.get("memories") or []
        source = manifest.get("origin")
        receipt = []
        for tombstone in tombstones:
            entry = {k: v for k, v in tombstone.items() if k not in ("body", "title", "tags", "links", "path")}
            entry.setdefault("origin", source)
            if entry["origin"] == self.origin:
                entry.pop("origin")
            if entry in self.tombstones:
                receipt.append({"identifier": entry["identifier"], "outcome": "unchanged"})
                continue
            self._append({"kind": "tombstone", "tombstone": entry})
            receipt.append({"identifier": entry["identifier"], "outcome": "forgotten"})
        for obj in memories:
            origin = obj.get("origin", source)
            memory = {k: v for k, v in obj.items() if k != "origin"}
            if origin != self.origin:
                memory["origin"] = origin
            if not isinstance(memory.get("identifier"), str) or not isinstance(memory.get("body"), str):
                receipt.append({"identifier": obj.get("identifier"), "outcome": "rejected", "reason": "invalid"})
                continue
            memory.setdefault("rev", mint_rev(memory["identifier"], _parents(memory), memory["body"]))
            memory.setdefault("media_type", "text/plain")
            memory.setdefault("created_at", manifest.get("exported_at") or now_iso())
            entry = {"identifier": memory["identifier"], "rev": memory["rev"]}
            if self.is_sealed(memory) or self._retired(memory["identifier"], origin):
                receipt.append({**entry, "outcome": "omitted"})
            elif any(m["rev"] == memory["rev"] for m in self._versions(memory["identifier"], origin)):
                receipt.append({**entry, "outcome": "unchanged"})
            else:
                memory["provenance"] = [*(memory.get("provenance") or []), {"id": self.origin, "kind": "system", "contribution": "imported", "at": now_iso()}]
                self._append({"kind": "memory", "memory": memory})
                receipt.append({**entry, "outcome": "accepted"})
        return receipt


def _valid(memory: dict[str, Any], at: datetime) -> bool:
    start, end = _time(memory.get("valid_from")), _time(memory.get("valid_until"))
    return (start is None or start <= at) and (end is None or at < end)


def runtime_view(memory: dict[str, Any]) -> dict[str, Any]:
    """The harness shape of RUNTIME 4.0: never checksum, scope or access."""
    return {k: v for k, v in memory.items() if k not in ("checksum", "scope", "access") and not k.startswith(".")}


def model_view(memory: dict[str, Any]) -> dict[str, Any]:
    """The model projection of RUNTIME Part 1."""
    keep = ("identifier", "body", "title", "tags", "valid_from", "valid_until", "stub")
    view = {k: memory[k] for k in keep if k in memory}
    if memory.get("media_type", "text/plain") != "text/plain":
        view["media_type"] = memory["media_type"]
    return view

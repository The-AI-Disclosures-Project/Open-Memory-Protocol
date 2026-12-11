"""Canonical checksum and dot-prefixed extension helpers (SPEC.md 1.2, RUNTIME.md 5.2 Rule 5, I-21).

Implements:
- RFC 8785-style deterministic JSON canonicalization for the ``{scope, access}`` envelope
- SHA-256 checksum over:
    identifier + '\\n'
    [version + '\\n']
    created_at + '\\n'
    [updated_at + '\\n']
    media_type + '\\n'
    canonical_json(minting_origin_scope_access_envelope) + '\\n'
    body_bytes
  where ``access.imported`` takes precedence over local ``scope``/``access`` so that
  the minting origin's checksum verifies unchanged across every hop (RUNTIME.md 5.2 Rule 5).
- Preservation of unknown dot-prefixed extension fields (SPEC.md 1.2, RUNTIME.md 1.2, I-21).
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import re
from collections.abc import Mapping
from typing import Any

_EXTENSION_KEY_RE = re.compile(r"^[a-zA-Z0-9_-]+\.[a-zA-Z0-9_.-]+$")

# Standard SPEC.md 1.2 + RUNTIME.md 1.1 / 4.1 / 5.2 top-level keys (never treated as extensions).
STANDARD_MEMORY_FIELDS: frozenset[str] = frozenset(
    {
        "identifier",
        "origin",
        "rev",
        "ancestors",
        "path",
        "title",
        "protocol_version",
        "media_type",
        "stub",
        "body_uri",
        "body_encoding",
        "tags",
        "scope",
        "access",
        "created_at",
        "valid_from",
        "valid_until",
        "version",
        "updated_at",
        "checksum",
        "provenance",
        "provenance_hint",
        "evidence",
        "links",
        "weight",
        "consent",
        "risk",
        "auditable",
        "body",
        # Runtime request routing fields sometimes carried in staged envelopes:
        "supersedes",
        "space",
        "session_id",
        "idempotency_key",
    }
)


def canonical_json(value: Any) -> str:
    """Serialize a JSON-compatible Python value in RFC 8785 (JCS) canonical form."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError("Canonical JSON does not support NaN or Infinity")
        if value == 0.0:
            return "0"
        if value.is_integer() and abs(value) < 1e16:
            return str(int(value))
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(item) for item in value) + "]"
    if isinstance(value, Mapping):
        # RFC 8785 sorts keys by UTF-16 code unit order.
        items = sorted(
            value.items(),
            key=lambda kv: kv[0].encode("utf-16-be"),
        )
        parts = [f"{json.dumps(k, ensure_ascii=False)}:{canonical_json(v)}" for k, v in items]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"Unsupported type for canonical JSON: {type(value).__name__}")


def _format_version(version: float | str) -> str:
    if isinstance(version, bool):
        raise TypeError("Memory 'version' cannot be a boolean")
    if isinstance(version, int):
        return str(version)
    if isinstance(version, float):
        if version.is_integer():
            return str(int(version))
        return repr(version)
    if isinstance(version, str):
        return version
    raise ValueError(f"Unsupported version type: {type(version).__name__}")


def extract_minting_access_envelope(memory: Mapping[str, Any]) -> dict[str, Any]:
    """Extract the minting origin's ``{scope, access}`` envelope per RUNTIME.md 5.2 Rule 5.

    If ``access.imported`` is present, the memory was imported from another origin and
    ``access.imported`` holds the minting origin's original ``{scope, owner, promotion, acl}``.
    Otherwise, the memory's top-level ``scope`` and ``access`` (excluding ``imported``) are used.
    When both are absent, returns ``{}``.
    """
    access_obj = memory.get("access")
    if isinstance(access_obj, Mapping) and isinstance(access_obj.get("imported"), Mapping):
        imported = access_obj["imported"]
        envelope: dict[str, Any] = {}
        if "scope" in imported and imported["scope"] is not None:
            envelope["scope"] = imported["scope"]
        minted_access = {
            k: v for k, v in imported.items() if k != "scope" and v is not None
        }
        if minted_access:
            envelope["access"] = minted_access
        return envelope

    envelope = {}
    if "scope" in memory and memory["scope"] is not None:
        envelope["scope"] = memory["scope"]
    if isinstance(access_obj, Mapping):
        minted_access = {
            k: v for k, v in access_obj.items() if k != "imported" and v is not None
        }
        if minted_access:
            envelope["access"] = minted_access
    return envelope


def compute_checksum(
    memory: Mapping[str, Any],
    *,
    include_access_envelope: bool = True,
) -> str:
    """Compute ``sha256:<hex>`` checksum per SPEC.md 1.2 and RUNTIME.md 5.2 Rule 5."""
    parts: list[bytes] = []

    identifier = memory["identifier"]
    parts.append(identifier.encode("utf-8") + b"\n")

    if "version" in memory and memory["version"] is not None:
        parts.append(_format_version(memory["version"]).encode("utf-8") + b"\n")

    created_at = memory["created_at"]
    parts.append(created_at.encode("utf-8") + b"\n")

    if "updated_at" in memory and memory["updated_at"] is not None:
        parts.append(memory["updated_at"].encode("utf-8") + b"\n")

    media_type = memory.get("media_type") or "text/plain"
    parts.append(media_type.encode("utf-8") + b"\n")

    if include_access_envelope:
        envelope = extract_minting_access_envelope(memory)
        parts.append(canonical_json(envelope).encode("utf-8") + b"\n")

    body = memory.get("body", "")
    if not isinstance(body, str):
        raise TypeError("Memory 'body' must be a UTF-8 string")

    body_encoding = memory.get("body_encoding")
    is_stub = bool(memory.get("stub", False))
    if body_encoding == "base64" and not is_stub:
        body_bytes = base64.b64decode(body.encode("ascii"))
    else:
        body_bytes = body.encode("utf-8")
    parts.append(body_bytes)

    digest = hashlib.sha256(b"".join(parts)).hexdigest()
    return f"sha256:{digest}"


def verify_checksum(
    memory: Mapping[str, Any],
    *,
    include_access_envelope: bool = True,
) -> bool:
    """Verify a memory object's ``checksum`` field (supports ``sha256``)."""
    claimed = memory.get("checksum")
    if not isinstance(claimed, str) or not claimed.startswith("sha256:"):
        return False
    try:
        expected = compute_checksum(memory, include_access_envelope=include_access_envelope)
    except (KeyError, ValueError, TypeError):
        return False
    return claimed == expected


def is_extension_field(key: str) -> bool:
    """True when ``key`` is an unknown dot-prefixed extension field (I-21)."""
    if key in STANDARD_MEMORY_FIELDS:
        return False
    # Never treat dotted access.* forgery attempts as extension fields!
    if key.startswith("access."):
        return False
    return bool(_EXTENSION_KEY_RE.match(key))


def extract_extension_fields(memory: Mapping[str, Any]) -> dict[str, Any]:
    """Deep-copy all dot-prefixed extension fields from a memory mapping."""
    return {
        k: copy.deepcopy(v)
        for k, v in memory.items()
        if is_extension_field(k)
    }

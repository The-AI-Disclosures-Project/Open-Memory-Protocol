"""Pull Context and Import Gate contracts for the OMP Relate-at-the-edge hub.

Plugs into the hub before ``relate pull`` (``resolve_pull_context``) and after
``relate push`` staging -> shared memory (``validate_staged_push``).

Enforces:
  (a) Trust boundary (RUNTIME.md 1.2)
  (b) Narrow-only write-back & access.imported preservation (RUNTIME.md 5.2 Rule 1)
  (c) Tombstone-first processing & anti-resurrection (SPEC.md 3.3.4, RUNTIME.md 3.4)
  (d) Immutability & concurrent revision detection (RUNTIME.md 3.2)
  (e) Transitive scope ceiling & dangling unreadable evidence (RUNTIME.md 5.2 Rule 3)
  (f) Promotion gate without silent downgrade (RUNTIME.md 5.3)
  (g) Round-trip checksum & dot-prefixed extension preservation (RUNTIME.md 5.2 Rule 5, I-21)
  (h) Shared-space secrets guard & metadata-only audit events (SPEC.md 4.4)
"""

from __future__ import annotations

import copy
import json
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Literal

from relate_hub_identity_gate.checksum import (
    compute_checksum,
    extract_extension_fields,
    verify_checksum,
)
from relate_hub_identity_gate.hub_state import (
    AuditEvent,
    ConflictRecord,
    HubState,
    Tombstone,
    Withdrawal,
)
from relate_hub_identity_gate.identity import (
    IdentityError,
    Principal,
    SelectionManifest,
    SpaceTier,
    is_narrower_or_equal,
    mint_memory_identifier,
    mint_rev,
    narrowest_space,
    parse_iso8601,
    space_tier,
    utc_now_iso,
    validate_rev,
    validate_space_name,
    validate_store_origin,
    validate_uuid_identifier,
)

SystemFieldsMode = Literal["ignore", "reject"]

# Fields reserved for the memory system (RUNTIME.md 1.2).
SYSTEM_OWNED_FIELDS: frozenset[str] = frozenset(
    {
        "scope",
        "access",
        "consent",
        "risk",
        "checksum",
        "ancestors",
        "provenance",
        "auditable",
        "protocol_version",
    }
)

VALID_PROVENANCE_HINT_CONTRIBUTIONS: frozenset[str] = frozenset(
    {"instructed", "approved", "edited"}
)

# Curated patterns for obvious credentials/tokens blocked from shared spaces (SPEC.md 4.4).
# Matched secret text is NEVER returned or logged.
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("anthropic_api_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    (
        "openai_or_stripe_key",
        re.compile(r"\b(?:sk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{20,}|rk_(?:live|test)_[A-Za-z0-9]{16,})\b"),
    ),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "pem_private_key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    ),
    (
        "bearer_jwt",
        re.compile(r"\bBearer\s+eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    ),
    (
        "credential_assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|password|passwd|private[_-]?key)"
            r"\s*[:=]\s*['\"]?[A-Za-z0-9_\-/.+=]{12,}['\"]?"
        ),
    ),
)


def detect_secrets(memory: Mapping[str, Any]) -> list[str]:
    """Scan content fields for obvious credentials/tokens; returns rule names only."""
    haystacks: list[str] = []
    for key in ("body", "title", "path"):
        val = memory.get(key)
        if isinstance(val, str):
            haystacks.append(val)
    for tag in memory.get("tags") or []:
        if isinstance(tag, str):
            haystacks.append(tag)

    combined = "\n".join(haystacks)
    matched: list[str] = []
    for rule_name, pattern in _SECRET_PATTERNS:
        if pattern.search(combined):
            matched.append(rule_name)
    return sorted(matched)


def _new_event_id() -> str:
    return f"evt-{uuid.uuid4().hex[:12]}"


def _new_conflict_id() -> str:
    return f"cnf-{uuid.uuid4().hex[:12]}"


@dataclass(frozen=True)
class PullContext:
    """Authorization and binding context produced before ``relate pull``."""

    caller: Principal
    readable_spaces: tuple[str, ...]
    pull_params: dict[str, Any]
    selection_manifest: SelectionManifest

    def to_cli_args(self) -> list[str]:
        """Format ``pull_params`` as ready-to-bind ``relate pull --param k=v`` arguments."""
        args: list[str] = []
        for key in sorted(self.pull_params.keys()):
            value = self.pull_params[key]
            if value is None:
                continue
            if isinstance(value, (list, dict, bool, int, float)):
                rendered = json.dumps(value, separators=(",", ":"), sort_keys=True)
            else:
                rendered = str(value)
            args.extend(["--param", f"{key}={rendered}"])
        return args

    def to_dict(self) -> dict[str, Any]:
        return {
            "caller": self.caller.to_dict(),
            "readable_spaces": list(self.readable_spaces),
            "pull_params": copy.deepcopy(self.pull_params),
            "selection_manifest": self.selection_manifest.to_dict(),
        }

    def to_json(self, *, indent: int | None = None) -> str:
        """Serialize PullContext as deterministic JSON for CLI binding or Web UI display."""
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


@dataclass(frozen=True)
class PullResult:
    """Simulated scoped pull payload produced for a ``PullContext``."""

    selection_manifest: SelectionManifest
    memories: list[dict[str, Any]]
    tombstones: list[dict[str, Any]]
    withdrawals: list[dict[str, Any]]
    audit_events: list[AuditEvent]

    def to_dict(self) -> dict[str, Any]:
        return {
            "selection_manifest": self.selection_manifest.to_dict(),
            "memories": copy.deepcopy(self.memories),
            "tombstones": copy.deepcopy(self.tombstones),
            "withdrawals": copy.deepcopy(self.withdrawals),
            "audit_events": [e.to_dict() for e in self.audit_events],
        }

    def to_json(self, *, indent: int | None = None) -> str:
        """Serialize PullResult as deterministic JSON for Web UI inspection."""
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def sanitize_links_and_evidence(
    memory: Mapping[str, Any],
    reader: Principal,
    hub_state: HubState,
) -> dict[str, Any]:
    """Apply RUNTIME.md 5.2 Rule 3 dangling-evidence redaction for ``reader``.

    - An ``evidence`` entry pointing to a memory ``reader`` cannot read (or forgotten/unknown
      internal memory UUID) is emitted with ``dangling: true`` and NO ``ref``.
    - A ``links`` entry pointing to a memory ``reader`` cannot read is omitted, and a
      ``derived_from`` evidence entry marked ``dangling: true`` (without ``ref``) is retained.
    """
    sanitized = copy.deepcopy(dict(memory))
    mem_origin = sanitized.get("origin") or hub_state.hub_origin

    def _can_read_memory_ref(target_id: str, ref_origin: str) -> bool | None:
        """Return True/False if target is a memory UUID, or None if external non-UUID ref."""
        try:
            validate_uuid_identifier(target_id)
        except IdentityError:
            return None

        # Check exact origin or any origin holding this UUID in hub_state
        candidate_origins = [ref_origin]
        for (orig, ident) in hub_state.revision_graph:
            if ident == target_id and orig not in candidate_origins:
                candidate_origins.append(orig)
        for tomb in hub_state.tombstones:
            if tomb.identifier == target_id and tomb.origin not in candidate_origins:
                candidate_origins.append(tomb.origin)

        for orig in candidate_origins:
            if hub_state.active_tombstone(orig, target_id) is not None:
                return False
            serving = hub_state.spaces_serving(orig, target_id)
            if serving:
                return any(hub_state.has_permission(reader, sp, "read") for sp in serving)
        return False

    new_evidence: list[Any] = []
    if "evidence" in sanitized and isinstance(sanitized["evidence"], list):
        for entry in sanitized["evidence"]:
            if isinstance(entry, str):
                can_read = _can_read_memory_ref(entry, mem_origin)
                if can_read is False:
                    new_evidence.append({"relation": "derived_from", "dangling": True})
                else:
                    new_evidence.append(entry)
            elif isinstance(entry, Mapping):
                ev = copy.deepcopy(dict(entry))
                ref = ev.get("ref")
                ref_origin = ev.get("origin") or mem_origin
                if isinstance(ref, str) and _can_read_memory_ref(ref, ref_origin) is False:
                    ev.pop("ref", None)
                    ev.pop("rev", None)
                    ev.pop("origin", None)
                    ev["dangling"] = True
                    ev.setdefault("relation", "derived_from")
                new_evidence.append(ev)

    if "links" in sanitized and isinstance(sanitized["links"], list):
        kept_links: list[dict[str, Any]] = []
        added_dangling = False
        for link in sanitized["links"]:
            if not isinstance(link, Mapping):
                continue
            rel = link.get("rel")
            target = link.get("target")
            link_type = link.get("type")
            ref_origin = link.get("origin") or mem_origin
            if rel == "supersedes":
                kept_links.append(copy.deepcopy(dict(link)))
                continue
            is_memory_link = link_type == "memory" or rel in ("derived_from", "supported_by")
            if is_memory_link and isinstance(target, str):
                can_read = _can_read_memory_ref(target, ref_origin)
                if can_read is False:
                    # Omit unreadable memory link and preserve a dangling derived_from evidence entry
                    if not added_dangling:
                        new_evidence.append({"relation": "derived_from", "dangling": True})
                        added_dangling = True
                    continue
            kept_links.append(copy.deepcopy(dict(link)))
        sanitized["links"] = kept_links

    if new_evidence or "evidence" in sanitized:
        sanitized["evidence"] = new_evidence

    return sanitized


def resolve_pull_context(
    auth_principal: Principal,
    hub_state: HubState,
    *,
    requested_spaces: Sequence[str] | None = None,
    ttl_seconds: int = 3600,
    now: str | None = None,
    edge_origin: str | None = None,
    selection_id: str | None = None,
) -> PullContext:
    """Resolve authorized spaces, ``relate pull --param`` bindings, and a ``SelectionManifest``.

    Strictly intersects ``requested_spaces`` with the caller's authorized readable spaces so
    no unreadable space can ever leak into pull parameters.
    """
    if ttl_seconds < 0:
        raise IdentityError(f"ttl_seconds must be non-negative, got {ttl_seconds}")

    pulled_at = now or utc_now_iso()
    expires_dt = parse_iso8601(pulled_at) + timedelta(seconds=ttl_seconds)
    expires_at = expires_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")

    authorized = set(hub_state.readable_spaces(auth_principal))
    if requested_spaces is not None:
        for sp in requested_spaces:
            validate_space_name(sp)
        scoped = sorted(sp for sp in set(requested_spaces) if sp in authorized)
    else:
        scoped = sorted(authorized)

    acl_versions = hub_state.acl_versions(scoped)
    manifest = SelectionManifest(
        selection_id=selection_id or mint_memory_identifier(),
        hub_origin=hub_state.hub_origin,
        caller=auth_principal.id,
        readable_spaces=tuple(scoped),
        acl_versions=acl_versions,
        pulled_at=pulled_at,
        expires_at=expires_at,
        zero_delegation=True,
        acting_for=auth_principal.acting_for,
        edge_origin=edge_origin,
    )

    pull_params: dict[str, Any] = {
        "hub_origin": hub_state.hub_origin,
        "caller_id": auth_principal.id,
        "acting_for": auth_principal.acting_for,
        "readable_spaces": list(scoped),
        "acl_versions": dict(acl_versions),
        "selection_id": manifest.selection_id,
        "pulled_at": pulled_at,
        "expires_at": expires_at,
        "exclude_forgotten": True,
        "exclude_withdrawn": True,
        "zero_delegation": True,
    }

    return PullContext(
        caller=auth_principal,
        readable_spaces=tuple(scoped),
        pull_params=pull_params,
        selection_manifest=manifest,
    )


def execute_scoped_pull(
    pull_context: PullContext,
    hub_state: HubState,
    *,
    include_withdrawals: bool = True,
    now: str | None = None,
) -> PullResult:
    """Reference hub-side pull executor for a ``PullContext``.

    - Serves ONLY current heads from ``pull_context.readable_spaces`` (re-checked against hub).
    - Excludes forgotten revisions/identifiers and withdrawn memories.
    - Redacts unreadable evidence/links per RUNTIME.md 5.2 Rule 3.
    - Emits tombstones unconditionally (RUNTIME.md 3.4); emits withdrawals when
      ``include_withdrawals=True`` (set ``False`` to reproduce the R-2 tombstone-only gap).
    """
    ts = now or pull_context.selection_manifest.pulled_at
    memories_out: list[dict[str, Any]] = []

    for space_name in pull_context.readable_spaces:
        if not hub_state.has_permission(pull_context.caller, space_name, "read"):
            continue
        head_map = hub_state.space_heads.get(space_name, {})
        for (orig, ident), heads in sorted(head_map.items()):
            if hub_state.active_withdrawal(orig, ident, space_name) is not None:
                continue
            for rev in heads:
                if hub_state.active_tombstone(orig, ident, rev) is not None:
                    continue
                mem = hub_state.memories.get((orig, ident, rev))
                if mem is None:
                    continue
                exported = sanitize_links_and_evidence(mem, pull_context.caller, hub_state)
                exported["scope"] = [space_name]
                memories_out.append(exported)

    tombstones_out = [t.to_dict() for t in hub_state.tombstones]
    withdrawals_out = [w.to_dict() for w in hub_state.withdrawals] if include_withdrawals else []

    audit = AuditEvent(
        event_id=_new_event_id(),
        at=ts,
        event_type="pull",
        caller=pull_context.caller.id,
        origin=hub_state.hub_origin,
        outcome="served",
        metadata={
            "selection_id": pull_context.selection_manifest.selection_id,
            "readable_spaces": list(pull_context.readable_spaces),
            "memory_count": len(memories_out),
            "tombstone_count": len(tombstones_out),
            "withdrawal_count": len(withdrawals_out),
        },
    )

    return PullResult(
        selection_manifest=pull_context.selection_manifest,
        memories=memories_out,
        tombstones=tombstones_out,
        withdrawals=withdrawals_out,
        audit_events=[audit],
    )


@dataclass(frozen=True)
class AdmittedMemory:
    """A staged memory that passed all import gate checks and is ready to commit."""

    memory: dict[str, Any]
    target_space: str
    outcome: Literal["created", "updated", "branched"]
    heads: tuple[str, ...]
    conflict_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "memory": copy.deepcopy(self.memory),
            "target_space": self.target_space,
            "outcome": self.outcome,
            "heads": list(self.heads),
        }
        if self.conflict_id is not None:
            data["conflict_id"] = self.conflict_id
        return data


@dataclass(frozen=True)
class PushReceipt:
    """Per-item outcome receipt returned by ``validate_staged_push``."""

    kind: Literal["memory", "tombstone", "withdrawal"]
    outcome: Literal[
        "created",
        "updated",
        "branched",
        "skipped_idempotent",
        "pending_review",
        "forgotten",
        "pending_forget",
        "withdrawn",
        "rejected",
    ]
    origin: str | None = None
    identifier: str | None = None
    rev: str | None = None
    target_space: str | None = None
    reason: str | None = None
    ignored: tuple[str, ...] = ()
    heads: tuple[str, ...] = ()
    conflict: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "kind": self.kind,
            "outcome": self.outcome,
        }
        if self.origin is not None:
            data["origin"] = self.origin
        if self.identifier is not None:
            data["identifier"] = self.identifier
        if self.rev is not None:
            data["rev"] = self.rev
        if self.target_space is not None:
            data["target_space"] = self.target_space
        if self.reason is not None:
            data["reason"] = self.reason
        if self.ignored:
            data["ignored"] = list(self.ignored)
        if self.heads:
            data["heads"] = list(self.heads)
        if self.conflict is not None:
            data["conflict"] = self.conflict
        if self.details:
            data["details"] = copy.deepcopy(self.details)
        return data


@dataclass(frozen=True)
class GateResult:
    """Result of ``validate_staged_push`` ready for the hub to commit."""

    admitted: list[AdmittedMemory]
    tombstones_applied: list[Tombstone]
    conflicts: list[ConflictRecord]
    receipts: list[PushReceipt]
    audit_events: list[AuditEvent]
    withdrawals_applied: list[Withdrawal] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "admitted": [a.to_dict() for a in self.admitted],
            "tombstones_applied": [t.to_dict() for t in self.tombstones_applied],
            "withdrawals_applied": [w.to_dict() for w in self.withdrawals_applied],
            "conflicts": [c.to_dict() for c in self.conflicts],
            "receipts": [r.to_dict() for r in self.receipts],
            "audit_events": [e.to_dict() for e in self.audit_events],
        }

    def to_json(self, *, indent: int | None = None) -> str:
        """Serialize GateResult as deterministic JSON for Web UI inspection."""
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


@dataclass(frozen=True)
class PromotionResult:
    """JSON-serializable result of ``promote_memory`` (RUNTIME.md 5.3)."""

    outcome: Literal["promoted", "branched", "pending_review", "rejected"]
    origin: str
    identifier: str
    to_space: str
    from_space: str | None = None
    rev: str | None = None
    heads: tuple[str, ...] = ()
    conflict: ConflictRecord | None = None
    resolved_conflict_ids: tuple[str, ...] = ()
    admitted: AdmittedMemory | None = None
    reason: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    audit_events: list[AuditEvent] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "outcome": self.outcome,
            "origin": self.origin,
            "identifier": self.identifier,
            "to_space": self.to_space,
            "audit_events": [e.to_dict() for e in self.audit_events],
        }
        if self.from_space is not None:
            data["from_space"] = self.from_space
        if self.rev is not None:
            data["rev"] = self.rev
        if self.heads:
            data["heads"] = list(self.heads)
        if self.conflict is not None:
            data["conflict"] = self.conflict.to_dict()
        if self.resolved_conflict_ids:
            data["resolved_conflict_ids"] = list(self.resolved_conflict_ids)
        if self.admitted is not None:
            data["admitted"] = self.admitted.to_dict()
        if self.reason is not None:
            data["reason"] = self.reason
        if self.details:
            data["details"] = copy.deepcopy(self.details)
        return data

    def to_json(self, *, indent: int | None = None) -> str:
        """Serialize PromotionResult as deterministic JSON for Web UI inspection."""
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def _check_input_scope_ceilings(
    target_space: str,
    input_ceilings: Sequence[tuple[str, Sequence[str]]],
) -> tuple[bool, str | None, list[str]]:
    """Verify ``target_space`` stays within every transitive input's authorized space ceiling.

    For each input ``(input_id, authorized_spaces)``, ``target_space`` is permitted iff
    it is narrower than or equal to at least one space currently authorized to serve that
    input (so human-promoted inputs allow downstream work in the promoted space while
    still blocking widening beyond it or lateral leakage to unrelated spaces).
    """
    validate_space_name(target_space)
    violations: list[tuple[str, str]] = []
    for input_id, auth_spaces in input_ceilings:
        if not auth_spaces:
            continue
        if not any(is_narrower_or_equal(target_space, sp) for sp in auth_spaces):
            widest = max(auth_spaces, key=lambda s: (space_tier(s), s))
            violations.append((input_id, widest))
    if not violations:
        return False, None, []
    limiting_space = narrowest_space([sp for _, sp in violations])
    limiting_inputs = sorted({inp_id for inp_id, sp in violations if sp == limiting_space})
    return True, limiting_space, limiting_inputs


def _detect_forged_fields(
    raw_mem: Mapping[str, Any],
    *,
    is_revision: bool,
    expected_origin: str,
    authentic_import: bool,
) -> list[str]:
    """Identify system-owned fields supplied by an untrusted payload (RUNTIME.md 1.2)."""
    forged: set[str] = set()

    for key in raw_mem:
        if key.startswith("access."):
            forged.add(key)

    if authentic_import:
        # Authentic cross-store import: scope/access/checksum/origin are verified exporter claims
        # archived under access.imported (never honored as hub grants), while consent/risk are
        # still untrusted runtime claims if caller attempts to assert them directly.
        for field_name in ("consent", "risk", "auditable"):
            if field_name in raw_mem:
                forged.add(field_name)
    else:
        for field_name in SYSTEM_OWNED_FIELDS:
            if field_name in raw_mem:
                forged.add(field_name)

        if "origin" in raw_mem:
            claimed_origin = raw_mem["origin"]
            if not is_revision:
                # RUNTIME.md 1.2: on create, origin is system-minted; agent-supplied origin is forged
                forged.add("origin")
            elif not isinstance(claimed_origin, str):
                forged.add("origin")
            else:
                try:
                    validate_store_origin(claimed_origin)
                except IdentityError:
                    forged.add("origin")

    # RUNTIME.md 4.1: self-targeting supersedes links inside `links` are system fields
    ident = raw_mem.get("identifier")
    for link in raw_mem.get("links") or []:
        if (
            isinstance(link, Mapping)
            and link.get("rel") == "supersedes"
            and ident is not None
            and link.get("target") == ident
        ):
            forged.add("links.supersedes")
            break

    return sorted(forged)


def _build_provenance(
    auth_principal: Principal,
    raw_mem: Mapping[str, Any],
    hub_origin: str,
    now: str,
    *,
    authentic_import: bool,
) -> tuple[list[dict[str, Any]], bool]:
    """Build authoritative provenance per RUNTIME.md 3.3.

    Returns ``(provenance_entries, ignored_hint_flag)``.
    """
    entries: list[dict[str, Any]] = []
    ignored_hint = False

    if authentic_import:
        # Keep exporter's provenance claims untouched and append local import record.
        for item in raw_mem.get("provenance") or []:
            if isinstance(item, Mapping):
                entries.append(copy.deepcopy(dict(item)))
        entries.append(
            {
                "id": hub_origin,
                "kind": "system",
                "contribution": "imported",
                "at": now,
            }
        )
        return entries, False

    allowed_humans: set[str] = set()
    if auth_principal.acting_for is not None:
        allowed_humans.add(auth_principal.acting_for)
    if auth_principal.kind == "human":
        allowed_humans.add(auth_principal.id)

    for hint in raw_mem.get("provenance_hint") or []:
        if not isinstance(hint, Mapping):
            ignored_hint = True
            continue
        hint_id = hint.get("id")
        contrib = hint.get("contribution")
        forbidden_hint_keys = {"accountable", "kind"}
        if (
            hint_id not in allowed_humans
            or contrib not in VALID_PROVENANCE_HINT_CONTRIBUTIONS
            or forbidden_hint_keys.intersection(hint.keys())
        ):
            ignored_hint = True
            continue
        entries.append(
            {
                "id": hint_id,
                "kind": "human",
                "contribution": contrib,
                "at": now,
            }
        )

    entries.append(
        {
            "id": auth_principal.id,
            "kind": auth_principal.kind,
            "contribution": "authored",
            "at": now,
        }
    )
    return entries, ignored_hint


def _extract_supersedes(raw_mem: Mapping[str, Any]) -> list[str]:
    supersedes_raw = raw_mem.get("supersedes")
    if isinstance(supersedes_raw, list):
        return [str(r) for r in supersedes_raw]
    return []


def validate_staged_push(
    auth_principal: Principal,
    staged_memories: Sequence[Mapping[str, Any]],
    staged_tombstones: Sequence[Mapping[str, Any]],
    hub_state: HubState,
    *,
    selection_manifest: SelectionManifest | None = None,
    edge_origin: str | None = None,
    system_fields_mode: SystemFieldsMode = "ignore",
    staged_withdrawals: Sequence[Mapping[str, Any]] | None = None,
    now: str | None = None,
) -> GateResult:
    """Validate staged Relate push payloads before committing to shared hub memory.

    Does NOT mutate ``hub_state`` in place (operates on an isolated working copy for
    intra-batch tombstone-first ordering and returns a ``GateResult`` that the hub can
    commit via Cypher or ``hub_state.apply_gate_result(result)``).
    """
    ts = now or utc_now_iso()
    if system_fields_mode not in ("ignore", "reject"):
        raise IdentityError(f"system_fields_mode must be 'ignore' or 'reject', got {system_fields_mode!r}")

    # Validate SelectionManifest caller binding if supplied (zero delegation!).
    if selection_manifest is not None:
        if selection_manifest.caller != auth_principal.id:
            raise IdentityError(
                f"SelectionManifest caller {selection_manifest.caller!r} does not match "
                f"authenticated principal {auth_principal.id!r} (zero_delegation violation)"
            )
        if selection_manifest.hub_origin != hub_state.hub_origin:
            raise IdentityError(
                f"SelectionManifest hub_origin {selection_manifest.hub_origin!r} does not match "
                f"hub {hub_state.hub_origin!r}"
            )

    working = copy.deepcopy(hub_state)
    working.ensure_private_space(auth_principal)

    admitted: list[AdmittedMemory] = []
    tombstones_applied: list[Tombstone] = []
    withdrawals_applied: list[Withdrawal] = []
    conflicts: list[ConflictRecord] = []
    receipts: list[PushReceipt] = []
    audit_events: list[AuditEvent] = []

    default_new_origin = edge_origin or (
        selection_manifest.edge_origin if selection_manifest and selection_manifest.edge_origin else hub_state.hub_origin
    )

    # ------------------------------------------------------------------
    # Phase 1: Tombstone-first processing (SPEC.md 3.3.4, RUNTIME.md 3.4)
    # ------------------------------------------------------------------
    for raw_tomb in staged_tombstones:
        try:
            tomb = Tombstone.from_dict(raw_tomb, default_origin=hub_state.hub_origin)
        except (IdentityError, KeyError, TypeError) as exc:
            receipts.append(
                PushReceipt(
                    kind="tombstone",
                    outcome="rejected",
                    origin=raw_tomb.get("origin") if isinstance(raw_tomb, Mapping) else None,
                    identifier=raw_tomb.get("identifier") if isinstance(raw_tomb, Mapping) else None,
                    rev=raw_tomb.get("rev") if isinstance(raw_tomb, Mapping) else None,
                    reason="invalid",
                    details={"error": str(exc)},
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="tombstone",
                    caller=auth_principal.id,
                    origin=raw_tomb.get("origin") if isinstance(raw_tomb, Mapping) else None,
                    identifier=raw_tomb.get("identifier") if isinstance(raw_tomb, Mapping) else None,
                    rev=raw_tomb.get("rev") if isinstance(raw_tomb, Mapping) else None,
                    outcome="rejected",
                    reason="invalid",
                )
            )
            continue

        # Attach system-authored forget provenance (RUNTIME.md 4.4)
        stamped_tomb = Tombstone(
            origin=tomb.origin,
            identifier=tomb.identifier,
            rev=tomb.rev,
            checksum=tomb.checksum,
            forgotten_at=tomb.forgotten_at or ts,
            reason=tomb.reason or "user_request",
            provenance=(
                {
                    "id": auth_principal.id,
                    "kind": auth_principal.kind,
                    "contribution": "forgot",
                    "at": ts,
                },
            ),
        )

        # Already forgotten -> idempotent
        if working.active_tombstone(stamped_tomb.origin, stamped_tomb.identifier, stamped_tomb.rev):
            receipts.append(
                PushReceipt(
                    kind="tombstone",
                    outcome="forgotten",
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="tombstone",
                    caller=auth_principal.id,
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    outcome="forgotten",
                    metadata={"idempotent": True},
                )
            )
            continue

        serving_spaces = working.spaces_serving(stamped_tomb.origin, stamped_tomb.identifier)
        if not serving_spaces:
            # Memory not currently served in any space: allow if caller holds forget on own space
            if not working.has_permission(auth_principal, auth_principal.private_space, "forget"):
                receipts.append(
                    PushReceipt(
                        kind="tombstone",
                        outcome="rejected",
                        origin=stamped_tomb.origin,
                        identifier=stamped_tomb.identifier,
                        rev=stamped_tomb.rev,
                        reason="forbidden",
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="tombstone",
                        caller=auth_principal.id,
                        origin=stamped_tomb.origin,
                        identifier=stamped_tomb.identifier,
                        rev=stamped_tomb.rev,
                        outcome="rejected",
                        reason="forbidden",
                    )
                )
                continue
            working.apply_tombstone(stamped_tomb)
            tombstones_applied.append(stamped_tomb)
            receipts.append(
                PushReceipt(
                    kind="tombstone",
                    outcome="forgotten",
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="tombstone",
                    caller=auth_principal.id,
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    outcome="forgotten",
                )
            )
            continue

        auth_spaces = [
            sp for sp in serving_spaces if working.has_permission(auth_principal, sp, "forget")
        ]
        pending_spaces = [sp for sp in serving_spaces if sp not in auth_spaces]

        if not auth_spaces:
            receipts.append(
                PushReceipt(
                    kind="tombstone",
                    outcome="rejected",
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    reason="forbidden",
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="tombstone",
                    caller=auth_principal.id,
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    outcome="rejected",
                    reason="forbidden",
                )
            )
            continue

        working.apply_tombstone(stamped_tomb, spaces=auth_spaces)
        tombstones_applied.append(stamped_tomb)

        if pending_spaces:
            for sp in pending_spaces:
                cnf = ConflictRecord(
                    id=_new_conflict_id(),
                    kind="forget",
                    space=sp,
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    status="open",
                    details={"requested_by": auth_principal.id, "rev": stamped_tomb.rev},
                )
                conflicts.append(cnf)
            receipts.append(
                PushReceipt(
                    kind="tombstone",
                    outcome="pending_forget",
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    details={"forgotten_in": auth_spaces, "pending_in": pending_spaces},
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="tombstone",
                    caller=auth_principal.id,
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    outcome="pending_forget",
                    metadata={"forgotten_in": auth_spaces, "pending_in": pending_spaces},
                )
            )
        else:
            receipts.append(
                PushReceipt(
                    kind="tombstone",
                    outcome="forgotten",
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    details={"spaces": auth_spaces},
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="tombstone",
                    caller=auth_principal.id,
                    origin=stamped_tomb.origin,
                    identifier=stamped_tomb.identifier,
                    rev=stamped_tomb.rev,
                    outcome="forgotten",
                    metadata={"spaces": auth_spaces},
                )
            )

    # ------------------------------------------------------------------
    # Phase 2: Optional staged withdrawals (RUNTIME.md 5.2 Rule 4)
    # ------------------------------------------------------------------
    for raw_wd in staged_withdrawals or ():
        try:
            wd = Withdrawal.from_dict(raw_wd, default_origin=hub_state.hub_origin)
        except (IdentityError, KeyError, TypeError) as exc:
            receipts.append(
                PushReceipt(
                    kind="withdrawal",
                    outcome="rejected",
                    reason="invalid",
                    details={"error": str(exc)},
                )
            )
            continue
        if not working.has_permission(auth_principal, wd.space, "write"):
            receipts.append(
                PushReceipt(
                    kind="withdrawal",
                    outcome="rejected",
                    origin=wd.origin,
                    identifier=wd.identifier,
                    target_space=wd.space,
                    reason="forbidden",
                )
            )
            continue
        working.demote(
            wd.identifier,
            from_space=wd.space,
            by=auth_principal.id,
            origin=wd.origin,
            at=wd.at,
            reason=wd.reason,
        )
        withdrawals_applied.append(wd)
        receipts.append(
            PushReceipt(
                kind="withdrawal",
                outcome="withdrawn",
                origin=wd.origin,
                identifier=wd.identifier,
                target_space=wd.space,
            )
        )

    # ------------------------------------------------------------------
    # Phase 3: Staged memories validation & admission
    # ------------------------------------------------------------------
    for raw_mem in staged_memories:
        # Basic structural check
        if not isinstance(raw_mem, Mapping) or not isinstance(raw_mem.get("body"), str):
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="rejected",
                    reason="invalid",
                    details={"error": "Memory must be a mapping with a UTF-8 string 'body'"},
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="push_memory",
                    caller=auth_principal.id,
                    outcome="rejected",
                    reason="invalid",
                )
            )
            continue

        # Validate identifier if provided (never derived from path/title/body!)
        raw_identifier = raw_mem.get("identifier")
        if raw_identifier is not None:
            try:
                identifier = validate_uuid_identifier(raw_identifier)
            except IdentityError as exc:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        identifier=str(raw_identifier),
                        reason="invalid",
                        details={"error": str(exc)},
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        outcome="rejected",
                        reason="invalid",
                    )
                )
                continue
        else:
            identifier = mint_memory_identifier()

        supersedes = _extract_supersedes(raw_mem)
        is_revision = len(supersedes) > 0
        raw_rev = raw_mem.get("rev")
        if raw_rev is not None:
            try:
                validate_rev(raw_rev)
            except IdentityError as exc:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        identifier=identifier,
                        reason="invalid",
                        details={"error": str(exc)},
                    )
                )
                continue

        # Determine candidate origin for lookup/import checks
        claimed_origin = raw_mem.get("origin")
        lookup_origin = (
            claimed_origin
            if isinstance(claimed_origin, str) and claimed_origin.startswith("store:")
            else default_new_origin
        )
        # If revising an existing hub memory without explicit origin, default to hub_origin
        if (
            is_revision
            and claimed_origin is None
            and (hub_state.hub_origin, identifier) in working.revision_graph
        ):
            lookup_origin = hub_state.hub_origin

        # Check if (origin, identifier, rev) is ALREADY held in working hub state (RUNTIME 3.2)
        existing_mem = None
        if raw_rev is not None:
            existing_mem = working.memories.get((lookup_origin, identifier, raw_rev))
            if existing_mem is None and claimed_origin is None:
                existing_mem = working.memories.get((hub_state.hub_origin, identifier, raw_rev))
                if existing_mem is not None:
                    lookup_origin = hub_state.hub_origin

        if existing_mem is not None:
            # Verify immutability: same (origin, identifier, rev) MUST NOT alter body/checksum!
            body_changed = raw_mem.get("body") != existing_mem.get("body")
            checksum_changed = (
                "checksum" in raw_mem and raw_mem.get("checksum") != existing_mem.get("checksum")
            )
            if body_changed or checksum_changed:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=lookup_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        reason="immutability_violation",
                        details={"error": "Cannot modify content or checksum of an immutable revision"},
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        origin=lookup_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        outcome="rejected",
                        reason="immutability_violation",
                    )
                )
                continue

            # Check whether caller attempted to tamper with system fields on an existing rev
            tampered: list[str] = []
            for sys_key in ("scope", "access", "consent", "risk"):
                if sys_key in raw_mem and raw_mem[sys_key] != existing_mem.get(sys_key):
                    tampered.append(sys_key)
            for k in raw_mem:
                if k.startswith("access."):
                    tampered.append(k)
            tampered.sort()

            if tampered and system_fields_mode == "reject":
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=lookup_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        reason="forged_system_field",
                        ignored=tuple(tampered),
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        origin=lookup_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        outcome="rejected",
                        reason="forged_system_field",
                        metadata={"forged_fields": tampered},
                    )
                )
                continue

            # Idempotent skip (no duplicate created; ignored tampered fields reported if any)
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="skipped_idempotent",
                    origin=lookup_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    ignored=tuple(tampered),
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="push_memory",
                    caller=auth_principal.id,
                    origin=lookup_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    outcome="skipped_idempotent",
                    metadata={"ignored": tampered} if tampered else {},
                )
            )
            continue

        # Detect whether this is an authentic cross-store import (external origin + verified checksum)
        authentic_import = False
        if (
            not is_revision
            and isinstance(claimed_origin, str)
            and claimed_origin != hub_state.hub_origin
        ):
            try:
                validate_store_origin(claimed_origin)
                if raw_mem.get("checksum") and verify_checksum(raw_mem):
                    authentic_import = True
            except IdentityError:
                authentic_import = False

        # (a) Trust boundary check (RUNTIME.md 1.2)
        forged_fields = _detect_forged_fields(
            raw_mem,
            is_revision=is_revision,
            expected_origin=default_new_origin,
            authentic_import=authentic_import,
        )
        if forged_fields and system_fields_mode == "reject":
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="rejected",
                    origin=lookup_origin if lookup_origin.startswith("store:") else None,
                    identifier=identifier,
                    rev=raw_rev,
                    reason="forged_system_field",
                    ignored=tuple(forged_fields),
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="push_memory",
                    caller=auth_principal.id,
                    origin=lookup_origin if lookup_origin.startswith("store:") else None,
                    identifier=identifier,
                    rev=raw_rev,
                    outcome="rejected",
                    reason="forged_system_field",
                    metadata={"forged_fields": forged_fields},
                )
            )
            continue

        # Resolve authoritative memory origin
        if authentic_import:
            mem_origin = claimed_origin  # verified external origin
        elif is_revision:
            # Revision inherits the existing memory's origin
            if (lookup_origin, identifier) in working.revision_graph or working.active_tombstone(
                lookup_origin, identifier
            ):
                mem_origin = lookup_origin
            else:
                # Search across origins in working state by UUID
                found_origin = None
                for (orig, ident) in working.revision_graph:
                    if ident == identifier:
                        found_origin = orig
                        break
                if found_origin is None:
                    for tomb in working.tombstones:
                        if tomb.identifier == identifier:
                            found_origin = tomb.origin
                            break
                mem_origin = found_origin or hub_state.hub_origin
        else:
            mem_origin = default_new_origin

        # (c) Tombstone / anti-resurrection check (SPEC.md 3.3.4, RUNTIME.md 3.4)
        active_tomb = working.active_tombstone(mem_origin, identifier, raw_rev)
        if active_tomb is not None:
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="rejected",
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    reason="forgotten",
                    ignored=tuple(forged_fields),
                    details={
                        "tombstone_rev": active_tomb.rev,
                        "tombstone_reason": active_tomb.reason,
                    },
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="push_memory",
                    caller=auth_principal.id,
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    outcome="rejected",
                    reason="forgotten",
                )
            )
            continue

        # (b) Determine target space: explicit request 'space' or caller's private space
        # NEVER taken from payload's 'scope'!
        requested_space = raw_mem.get("space")
        if requested_space is not None:
            try:
                target_space = validate_space_name(requested_space)
            except IdentityError as exc:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        reason="invalid",
                        ignored=tuple(forged_fields),
                        details={"error": str(exc)},
                    )
                )
                continue
            if target_space not in working.spaces:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="invalid",
                        ignored=tuple(forged_fields),
                        details={"error": f"Unknown target space {target_space!r}"},
                    )
                )
                continue
        else:
            target_space = auth_principal.private_space

        # Withdrawal guard (RUNTIME.md 5.2 Rule 4, R-2): prevent stale re-entry into demoted space
        active_wd = working.active_withdrawal(mem_origin, identifier, target_space)
        if active_wd is not None:
            cnf = ConflictRecord(
                id=_new_conflict_id(),
                kind="withdrawal",
                space=target_space,
                origin=mem_origin,
                identifier=identifier,
                status="open",
                details={"withdrawn_at": active_wd.at, "withdrawn_by": active_wd.by},
            )
            conflicts.append(cnf)
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="rejected",
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    target_space=target_space,
                    reason="withdrawn",
                    ignored=tuple(forged_fields),
                    conflict=cnf.id,
                    details={"withdrawn_at": active_wd.at, "withdrawn_by": active_wd.by},
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="push_memory",
                    caller=auth_principal.id,
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    space=target_space,
                    outcome="rejected",
                    reason="withdrawn",
                    metadata={"conflict": cnf.id},
                )
            )
            continue

        # (e) Transitive scope ceiling check (RUNTIME.md 5.2 Rule 3)
        input_ceilings = working.resolve_transitive_input_ceilings(
            raw_mem, default_origin=mem_origin
        )
        if input_ceilings:
            exceeded, limiting_space, limiting_inputs = _check_input_scope_ceilings(
                target_space, input_ceilings
            )
            if exceeded:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="scope_ceiling_exceeded",
                        ignored=tuple(forged_fields),
                        details={
                            "target_space": target_space,
                            "limiting_space": limiting_space,
                            "limiting_inputs": limiting_inputs,
                        },
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        space=target_space,
                        outcome="rejected",
                        reason="scope_ceiling_exceeded",
                        metadata={
                            "limiting_space": limiting_space,
                            "limiting_inputs": limiting_inputs,
                        },
                    )
                )
                continue

        # (h) Shared-space content/secrets guard (SPEC.md 4.4)
        is_shared_target = (
            space_tier(target_space) >= SpaceTier.TEAM
            or target_space != auth_principal.private_space
        )
        if is_shared_target:
            matched_secret_rules = detect_secrets(raw_mem)
            if matched_secret_rules:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="secret_detected",
                        ignored=tuple(forged_fields),
                        details={"matched_rules": matched_secret_rules},
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        space=target_space,
                        outcome="rejected",
                        reason="secret_detected",
                        metadata={"matched_rules": matched_secret_rules},
                    )
                )
                continue

        # (f) Promotion / write gate (RUNTIME.md 5.3) — never silently downgrade space!
        target_space_obj = working.spaces[target_space]
        has_write = working.has_permission(auth_principal, target_space, "write")
        if target_space != auth_principal.private_space and (
            not has_write or target_space_obj.policy_mode in ("review", "manual")
        ):
            cnf = ConflictRecord(
                id=_new_conflict_id(),
                kind="promotion",
                space=target_space,
                origin=mem_origin,
                identifier=identifier,
                status="open",
                details={
                    "requested_by": auth_principal.id,
                    "from_space": auth_principal.private_space,
                    "policy_mode": target_space_obj.policy_mode,
                    "caller_has_write": has_write,
                },
            )
            conflicts.append(cnf)
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="pending_review",
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    target_space=target_space,
                    ignored=tuple(forged_fields),
                    conflict=cnf.id,
                    details={
                        "reason": "missing_write_permission"
                        if not has_write
                        else f"space_policy_{target_space_obj.policy_mode}"
                    },
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="promotion_gate",
                    caller=auth_principal.id,
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    space=target_space,
                    outcome="pending_review",
                    metadata={"conflict": cnf.id, "caller_has_write": has_write},
                )
            )
            continue

        if not has_write:
            receipts.append(
                PushReceipt(
                    kind="memory",
                    outcome="rejected",
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    target_space=target_space,
                    reason="forbidden",
                    ignored=tuple(forged_fields),
                )
            )
            audit_events.append(
                AuditEvent(
                    event_id=_new_event_id(),
                    at=ts,
                    event_type="push_memory",
                    caller=auth_principal.id,
                    origin=mem_origin,
                    identifier=identifier,
                    rev=raw_rev,
                    space=target_space,
                    outcome="rejected",
                    reason="forbidden",
                )
            )
            continue

        # (d) Revision receiving rule & concurrent revision detection (RUNTIME.md 3.2, 4.1)
        cur_heads = working.current_heads(target_space, mem_origin, identifier)
        outcome: Literal["created", "updated", "branched"]
        new_heads: list[str]
        branch_conflict: ConflictRecord | None = None

        if is_revision:
            if (mem_origin, identifier) not in working.revision_graph:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="unknown_identifier",
                        ignored=tuple(forged_fields),
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        space=target_space,
                        outcome="rejected",
                        reason="unknown_identifier",
                    )
                )
                continue

            unknown_parents = [
                p for p in supersedes if not working.revision_exists(mem_origin, identifier, p)
            ]
            if unknown_parents:
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="invalid",
                        ignored=tuple(forged_fields),
                        details={"unknown_supersedes": unknown_parents},
                    )
                )
                continue

            # Check if staged rev is stale (already an ancestor of a current head)
            if raw_rev is not None and any(
                working.is_ancestor(mem_origin, identifier, raw_rev, h) for h in cur_heads
            ):
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="stale",
                        ignored=tuple(forged_fields),
                    )
                )
                audit_events.append(
                    AuditEvent(
                        event_id=_new_event_id(),
                        at=ts,
                        event_type="push_memory",
                        caller=auth_principal.id,
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        space=target_space,
                        outcome="rejected",
                        reason="stale",
                    )
                )
                continue

            superseded_heads = [
                h
                for h in cur_heads
                if h in supersedes
                or any(working.is_ancestor(mem_origin, identifier, h, p) for p in supersedes)
            ]
            remaining_heads = [h for h in cur_heads if h not in superseded_heads]
            final_rev = raw_rev or mint_rev(parents=supersedes)
            new_heads = remaining_heads + [final_rev]

            if remaining_heads:
                outcome = "branched"
                branch_conflict = ConflictRecord(
                    id=_new_conflict_id(),
                    kind="concurrent",
                    space=target_space,
                    origin=mem_origin,
                    identifier=identifier,
                    heads=tuple(new_heads),
                    status="open",
                    details={"supersedes": list(supersedes)},
                )
                conflicts.append(branch_conflict)
            else:
                outcome = "updated"
        else:
            if cur_heads:
                # Existing memory pushed with new rev/body but missing supersedes
                receipts.append(
                    PushReceipt(
                        kind="memory",
                        outcome="rejected",
                        origin=mem_origin,
                        identifier=identifier,
                        rev=raw_rev,
                        target_space=target_space,
                        reason="invalid",
                        ignored=tuple(forged_fields),
                        details={"error": "Revising an existing memory requires 'supersedes'"},
                    )
                )
                continue
            final_rev = raw_rev if (authentic_import and raw_rev is not None) else (raw_rev or mint_rev())
            outcome = "created"
            new_heads = [final_rev]

        # Build authoritative memory object
        provenance_entries, ignored_hint = _build_provenance(
            auth_principal,
            raw_mem,
            hub_state.hub_origin,
            ts,
            authentic_import=authentic_import,
        )
        all_ignored = list(forged_fields)
        if ignored_hint and "provenance_hint" not in all_ignored:
            all_ignored.append("provenance_hint")
            all_ignored.sort()

        # Construct access block (RUNTIME.md 5.2 Rule 1)
        is_private = target_space == auth_principal.private_space
        access_block: dict[str, Any] = {
            "owner": auth_principal.id,
            "promotion": {
                "status": "private" if is_private else "promoted",
                "from": auth_principal.private_space,
                "by": auth_principal.id,
                "at": ts,
            },
            "acl": target_space_obj.acl.to_dict(),
        }

        if authentic_import:
            # Preserve minting origin's {scope, owner, promotion, acl} verbatim under access.imported
            src_access = raw_mem.get("access") if isinstance(raw_mem.get("access"), Mapping) else {}
            if isinstance(src_access.get("imported"), Mapping):
                access_block["imported"] = copy.deepcopy(dict(src_access["imported"]))
            else:
                imported_record: dict[str, Any] = {}
                if "scope" in raw_mem and raw_mem["scope"] is not None:
                    imported_record["scope"] = copy.deepcopy(raw_mem["scope"])
                for k in ("owner", "promotion", "acl"):
                    if k in src_access and src_access[k] is not None:
                        imported_record[k] = copy.deepcopy(src_access[k])
                if imported_record:
                    access_block["imported"] = imported_record

        ancestors = working.compute_ancestors(mem_origin, identifier, supersedes) if supersedes else []

        admitted_mem: dict[str, Any] = {
            "identifier": identifier,
            "origin": mem_origin,
            "rev": final_rev,
            "protocol_version": raw_mem.get("protocol_version", "0.6") if authentic_import else "0.6",
            "media_type": raw_mem.get("media_type") or "text/plain",
            "created_at": raw_mem["created_at"] if (authentic_import and "created_at" in raw_mem) else ts,
            "scope": [target_space],
            "access": access_block,
            "provenance": provenance_entries,
            "risk": "none",
            "body": raw_mem["body"],
        }

        if ancestors:
            admitted_mem["ancestors"] = ancestors
        if is_revision:
            admitted_mem["updated_at"] = ts
        elif authentic_import and "updated_at" in raw_mem:
            admitted_mem["updated_at"] = raw_mem["updated_at"]

        # Copy allowed content/metadata fields
        for opt_key in (
            "path",
            "title",
            "stub",
            "body_uri",
            "body_encoding",
            "tags",
            "valid_from",
            "valid_until",
            "weight",
            "version",
        ):
            if opt_key in raw_mem and raw_mem[opt_key] is not None:
                admitted_mem[opt_key] = copy.deepcopy(raw_mem[opt_key])

        # Copy non-self-supersedes links and add authoritative self-targeting supersedes links
        clean_links: list[dict[str, Any]] = []
        for link in raw_mem.get("links") or []:
            if not isinstance(link, Mapping):
                continue
            if link.get("rel") == "supersedes" and link.get("target") == identifier:
                continue
            clean_links.append(copy.deepcopy(dict(link)))
        for parent_rev in supersedes:
            clean_links.append(
                {
                    "rel": "supersedes",
                    "type": "memory",
                    "target": identifier,
                    "rev": parent_rev,
                }
            )
        if clean_links:
            admitted_mem["links"] = clean_links

        if "evidence" in raw_mem and isinstance(raw_mem["evidence"], list):
            admitted_mem["evidence"] = copy.deepcopy(raw_mem["evidence"])

        # Redact unreadable evidence/links on admission (RUNTIME.md 5.2 Rule 3)
        admitted_mem = sanitize_links_and_evidence(admitted_mem, auth_principal, working)

        # (g) Preserve all unknown dot-prefixed extension fields verbatim (I-21)
        for ext_key, ext_val in extract_extension_fields(raw_mem).items():
            admitted_mem[ext_key] = ext_val

        # (g) Preserve/verify checksum semantics (RUNTIME.md 5.2 Rule 5)
        if authentic_import:
            admitted_mem["checksum"] = raw_mem["checksum"]
        else:
            admitted_mem["checksum"] = compute_checksum(admitted_mem)

        # Update working state for subsequent items in the same batch
        working.put_memory(
            admitted_mem,
            space=target_space,
            origin=mem_origin,
            supersedes=supersedes,
            heads_override=new_heads,
        )

        admitted.append(
            AdmittedMemory(
                memory=admitted_mem,
                target_space=target_space,
                outcome=outcome,
                heads=tuple(new_heads),
                conflict_id=branch_conflict.id if branch_conflict else None,
            )
        )
        receipts.append(
            PushReceipt(
                kind="memory",
                outcome=outcome,
                origin=mem_origin,
                identifier=identifier,
                rev=final_rev,
                target_space=target_space,
                ignored=tuple(all_ignored),
                heads=tuple(new_heads),
                conflict=branch_conflict.id if branch_conflict else None,
            )
        )
        audit_events.append(
            AuditEvent(
                event_id=_new_event_id(),
                at=ts,
                event_type="push_memory",
                caller=auth_principal.id,
                origin=mem_origin,
                identifier=identifier,
                rev=final_rev,
                space=target_space,
                outcome=outcome,
                metadata={
                    "heads": list(new_heads),
                    **({"conflict": branch_conflict.id} if branch_conflict else {}),
                    **({"ignored": all_ignored} if all_ignored else {}),
                    **({"authentic_import": True} if authentic_import else {}),
                },
            )
        )

    return GateResult(
        admitted=admitted,
        tombstones_applied=tombstones_applied,
        conflicts=conflicts,
        receipts=receipts,
        audit_events=audit_events,
        withdrawals_applied=withdrawals_applied,
    )


def promote_memory(
    auth_principal: Principal,
    identifier: str,
    to_space: str,
    hub_state: HubState,
    *,
    from_space: str | None = None,
    origin: str | None = None,
    dry_run: bool = False,
    now: str | None = None,
) -> PromotionResult:
    """Promote a memory up the space ladder with human/policy gating (RUNTIME.md 5.3).

    - Requires ``read`` on ``from_space`` (or any readable space holding the memory).
    - Enforces anti-resurrection (tombstones), transitive scope ceiling (Rule 3),
      and shared-space secrets guard (SPEC.md 4.4).
    - If caller lacks ``write`` on ``to_space``: returns ``pending_review`` + an open
      ``promotion`` conflict (never silently downgrades).
    - If caller holds ``write`` on ``to_space`` (e.g., human reviewer approving): promotes
      the head revision into ``to_space``, resolves matching open ``promotion`` conflicts,
      and detects concurrent heads (``branched``) if another head exists in ``to_space``.

    Does NOT mutate ``hub_state`` in place; commit via ``hub_state.apply_promotion_result(res)``
    (unless ``dry_run=True``).
    """
    ts = now or utc_now_iso()
    ident = validate_uuid_identifier(identifier)
    target = validate_space_name(to_space)

    # Resolve origin (explicit or lookup by UUID in hub_state)
    mem_origin = origin
    if mem_origin is None:
        if (hub_state.hub_origin, ident) in hub_state.revision_graph:
            mem_origin = hub_state.hub_origin
        else:
            for orig, m_id in hub_state.revision_graph:
                if m_id == ident:
                    mem_origin = orig
                    break
            if mem_origin is None:
                mem_origin = hub_state.hub_origin
    else:
        validate_store_origin(mem_origin)

    if target not in hub_state.spaces:
        audit = AuditEvent(
            event_id=_new_event_id(),
            at=ts,
            event_type="promote",
            caller=auth_principal.id,
            origin=mem_origin,
            identifier=ident,
            space=target,
            outcome="rejected",
            reason="invalid",
        )
        return PromotionResult(
            outcome="rejected",
            origin=mem_origin,
            identifier=ident,
            to_space=target,
            reason="invalid",
            details={"error": f"Unknown target space {target!r}"},
            audit_events=[audit],
        )

    # Tombstone check
    if hub_state.active_tombstone(mem_origin, ident) is not None:
        audit = AuditEvent(
            event_id=_new_event_id(),
            at=ts,
            event_type="promote",
            caller=auth_principal.id,
            origin=mem_origin,
            identifier=ident,
            space=target,
            outcome="rejected",
            reason="forgotten",
        )
        return PromotionResult(
            outcome="rejected",
            origin=mem_origin,
            identifier=ident,
            to_space=target,
            reason="forgotten",
            audit_events=[audit],
        )

    # Locate readable source space
    serving = hub_state.spaces_serving(mem_origin, ident)
    if from_space is not None:
        validate_space_name(from_space)
        if from_space not in serving or not hub_state.has_permission(auth_principal, from_space, "read"):
            audit = AuditEvent(
                event_id=_new_event_id(),
                at=ts,
                event_type="promote",
                caller=auth_principal.id,
                origin=mem_origin,
                identifier=ident,
                space=target,
                outcome="rejected",
                reason="not_found",
            )
            return PromotionResult(
                outcome="rejected",
                origin=mem_origin,
                identifier=ident,
                from_space=from_space,
                to_space=target,
                reason="not_found",
                audit_events=[audit],
            )
        src_space = from_space
    else:
        readable_serving = [
            sp for sp in serving if hub_state.has_permission(auth_principal, sp, "read")
        ]
        if not readable_serving:
            audit = AuditEvent(
                event_id=_new_event_id(),
                at=ts,
                event_type="promote",
                caller=auth_principal.id,
                origin=mem_origin,
                identifier=ident,
                space=target,
                outcome="rejected",
                reason="not_found",
            )
            return PromotionResult(
                outcome="rejected",
                origin=mem_origin,
                identifier=ident,
                to_space=target,
                reason="not_found",
                audit_events=[audit],
            )
        src_space = narrowest_space(readable_serving)

    src_heads = hub_state.current_heads(src_space, mem_origin, ident)
    if not src_heads:
        return PromotionResult(
            outcome="rejected",
            origin=mem_origin,
            identifier=ident,
            from_space=src_space,
            to_space=target,
            reason="not_found",
        )
    src_rev = src_heads[-1]
    src_mem = hub_state.memories.get((mem_origin, ident, src_rev))
    if src_mem is None:
        return PromotionResult(
            outcome="rejected",
            origin=mem_origin,
            identifier=ident,
            from_space=src_space,
            to_space=target,
            reason="not_found",
        )

    # Transitive scope ceiling check on upstream inputs (RUNTIME.md 5.2 Rule 3)
    input_ceilings = hub_state.resolve_transitive_input_ceilings(src_mem, default_origin=mem_origin)
    if input_ceilings:
        exceeded, limiting_space, limiting_inputs = _check_input_scope_ceilings(
            target, input_ceilings
        )
        if exceeded:
            audit = AuditEvent(
                event_id=_new_event_id(),
                at=ts,
                event_type="promote",
                caller=auth_principal.id,
                origin=mem_origin,
                identifier=ident,
                rev=src_rev,
                space=target,
                outcome="rejected",
                reason="scope_ceiling_exceeded",
                metadata={
                    "from_space": src_space,
                    "limiting_space": limiting_space,
                    "limiting_inputs": limiting_inputs,
                },
            )
            return PromotionResult(
                outcome="rejected",
                origin=mem_origin,
                identifier=ident,
                from_space=src_space,
                to_space=target,
                rev=src_rev,
                reason="scope_ceiling_exceeded",
                details={
                    "target_space": target,
                    "limiting_space": limiting_space,
                    "limiting_inputs": limiting_inputs,
                },
                audit_events=[audit],
            )

    # Secrets guard before entering a shared space (SPEC.md 4.4)
    if space_tier(target) >= SpaceTier.TEAM or target != auth_principal.private_space:
        matched_secret_rules = detect_secrets(src_mem)
        if matched_secret_rules:
            audit = AuditEvent(
                event_id=_new_event_id(),
                at=ts,
                event_type="promote",
                caller=auth_principal.id,
                origin=mem_origin,
                identifier=ident,
                rev=src_rev,
                space=target,
                outcome="rejected",
                reason="secret_detected",
                metadata={"from_space": src_space, "matched_rules": matched_secret_rules},
            )
            return PromotionResult(
                outcome="rejected",
                origin=mem_origin,
                identifier=ident,
                from_space=src_space,
                to_space=target,
                rev=src_rev,
                reason="secret_detected",
                details={"matched_rules": matched_secret_rules},
                audit_events=[audit],
            )

    # Permission gate: caller without write on target gets pending_review (RUNTIME.md 5.3)
    if not hub_state.has_permission(auth_principal, target, "write"):
        cnf = ConflictRecord(
            id=_new_conflict_id(),
            kind="promotion",
            space=target,
            origin=mem_origin,
            identifier=ident,
            heads=(src_rev,),
            status="open",
            details={
                "requested_by": auth_principal.id,
                "from_space": src_space,
                "caller_has_write": False,
            },
        )
        audit = AuditEvent(
            event_id=_new_event_id(),
            at=ts,
            event_type="promote",
            caller=auth_principal.id,
            origin=mem_origin,
            identifier=ident,
            rev=src_rev,
            space=target,
            outcome="pending_review",
            metadata={"from_space": src_space, "conflict": cnf.id, "dry_run": dry_run},
        )
        return PromotionResult(
            outcome="pending_review",
            origin=mem_origin,
            identifier=ident,
            from_space=src_space,
            to_space=target,
            rev=src_rev,
            conflict=cnf,
            details={"reason": "missing_write_permission", "dry_run": dry_run},
            audit_events=[audit],
        )

    # Approved promotion: build promoted copy and check target heads for branching
    target_heads = hub_state.current_heads(target, mem_origin, ident)
    remaining_heads = [
        h
        for h in target_heads
        if h != src_rev and not hub_state.is_ancestor(mem_origin, ident, h, src_rev)
    ]
    new_heads = remaining_heads + [src_rev]

    promoted_mem = copy.deepcopy(src_mem)
    promoted_mem["scope"] = [target]
    promoted_access = copy.deepcopy(promoted_mem.get("access") or {})
    promoted_access["promotion"] = {
        "status": "promoted",
        "from": src_space,
        "by": auth_principal.id,
        "at": ts,
    }
    promoted_access["acl"] = hub_state.spaces[target].acl.to_dict()
    promoted_mem["access"] = promoted_access

    prov = list(promoted_mem.get("provenance") or [])
    prov.append(
        {
            "id": auth_principal.id,
            "kind": auth_principal.kind,
            "contribution": "approved",
            "at": ts,
        }
    )
    promoted_mem["provenance"] = prov

    # Preserve external origin checksum via access.imported, else recompute hub checksum
    if not isinstance(promoted_access.get("imported"), Mapping):
        promoted_mem["checksum"] = compute_checksum(promoted_mem)

    # Close any matching open promotion conflicts for (origin, ident, target)
    resolved_ids = tuple(
        cid
        for cid, c in hub_state.conflicts.items()
        if c.kind == "promotion"
        and c.status == "open"
        and c.origin == mem_origin
        and c.identifier == ident
        and c.space == target
    )

    branch_cnf: ConflictRecord | None = None
    if remaining_heads:
        outcome: Literal["promoted", "branched"] = "branched"
        admitted_outcome: Literal["updated", "branched"] = "branched"
        branch_cnf = ConflictRecord(
            id=_new_conflict_id(),
            kind="concurrent",
            space=target,
            origin=mem_origin,
            identifier=ident,
            heads=tuple(new_heads),
            status="open",
            details={"promoted_from": src_space, "approved_by": auth_principal.id},
        )
    else:
        outcome = "promoted"
        admitted_outcome = "updated"

    admitted_obj = (
        None
        if dry_run
        else AdmittedMemory(
            memory=promoted_mem,
            target_space=target,
            outcome=admitted_outcome,
            heads=tuple(new_heads),
            conflict_id=branch_cnf.id if branch_cnf else None,
        )
    )
    audit = AuditEvent(
        event_id=_new_event_id(),
        at=ts,
        event_type="promote",
        caller=auth_principal.id,
        origin=mem_origin,
        identifier=ident,
        rev=src_rev,
        space=target,
        outcome=outcome,
        metadata={
            "from_space": src_space,
            "heads": new_heads,
            "dry_run": dry_run,
            **({"resolved_conflicts": list(resolved_ids)} if resolved_ids else {}),
            **({"conflict": branch_cnf.id} if branch_cnf else {}),
        },
    )
    return PromotionResult(
        outcome=outcome,
        origin=mem_origin,
        identifier=ident,
        from_space=src_space,
        to_space=target,
        rev=src_rev,
        heads=tuple(new_heads),
        conflict=branch_cnf,
        resolved_conflict_ids=resolved_ids,
        admitted=admitted_obj,
        details={"dry_run": dry_run} if dry_run else {},
        audit_events=[audit],
    )

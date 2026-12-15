"""Neo4j-agnostic HubState model for the OMP Identity/ID and Import Gate layer.

Provides a clean in-memory reference store that mirrors the data William's Neo4j hub
exposes before ``relate pull`` and commits after ``relate push`` validation:
- Spaces, ACL versions, and per-space grants (read, write, forget, share)
- Immutable revisions keyed by ``(origin, identifier, rev)``
- Per-space revision heads (supporting concurrent heads / branching)
- Active tombstones (SPEC.md 3.3.4, RUNTIME.md 3.4)
- Active withdrawal records for demotions (RUNTIME.md 5.2 Rule 4, R-2)
- Open/resolved conflicts (RUNTIME.md 3.2, 5.3)
- Metadata-only audit log (never stores plaintext memory bodies)
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from relate_hub_identity_gate.checksum import compute_checksum
from relate_hub_identity_gate.identity import (
    ALL_PERMISSIONS,
    IdentityError,
    Permission,
    Principal,
    PrincipalMapping,
    PrincipalMappingTable,
    Space,
    SpaceACL,
    narrowest_space,
    utc_now_iso,
    validate_principal_id,
    validate_rev,
    validate_space_name,
    validate_store_origin,
    validate_uuid_identifier,
)

ForgetReason = Literal["user_request", "legal", "retention_expiry", "error"]
VALID_FORGET_REASONS: frozenset[str] = frozenset(
    {"user_request", "legal", "retention_expiry", "error"}
)
FORBIDDEN_TOMBSTONE_FIELDS: frozenset[str] = frozenset(
    {"body", "title", "tags", "links", "evidence", "path", "body_uri"}
)
ConflictKind = Literal["concurrent", "promotion", "forget", "withdrawal"]
ConflictStatus = Literal["open", "resolved"]


@dataclass(frozen=True)
class Tombstone:
    """Anti-resurrection forget record (SPEC.md 3.3.4, RUNTIME.md 3.4)."""

    origin: str
    identifier: str
    rev: str | None = None
    checksum: str | None = None
    forgotten_at: str | None = None
    reason: ForgetReason | None = None
    provenance: tuple[dict[str, Any], ...] = ()

    def __post_init__(self) -> None:
        validate_store_origin(self.origin)
        validate_uuid_identifier(self.identifier)
        if self.rev is not None:
            validate_rev(self.rev)
        if self.checksum is not None and self.rev is None:
            raise IdentityError("Tombstone 'checksum' is only permitted when 'rev' is set")
        if self.reason is not None and self.reason not in VALID_FORGET_REASONS:
            raise IdentityError(f"Invalid tombstone reason {self.reason!r}")

    def covers(self, origin: str, identifier: str, rev: str | None = None) -> bool:
        """True if this tombstone covers ``(origin, identifier, rev)``.

        - If ``self.rev is None``: entire identifier is retired (covers all existing and future revs).
        - If ``self.rev is not None``: covers only that exact ``rev``.
        """
        if self.origin != origin or self.identifier != identifier:
            return False
        if self.rev is None:
            return True
        return rev is not None and self.rev == rev

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "origin": self.origin,
            "identifier": self.identifier,
        }
        if self.rev is not None:
            data["rev"] = self.rev
        if self.checksum is not None:
            data["checksum"] = self.checksum
        if self.forgotten_at is not None:
            data["forgotten_at"] = self.forgotten_at
        if self.reason is not None:
            data["reason"] = self.reason
        if self.provenance:
            data["provenance"] = [dict(p) for p in self.provenance]
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, default_origin: str | None = None) -> Tombstone:
        forbidden = FORBIDDEN_TOMBSTONE_FIELDS.intersection(data.keys())
        if forbidden:
            raise IdentityError(
                f"Tombstone MUST NOT include content fields (SPEC.md 3.3.4): {sorted(forbidden)}"
            )
        origin = data.get("origin") or default_origin
        if origin is None:
            raise IdentityError("Tombstone requires 'origin'")
        prov_raw = data.get("provenance") or ()
        return cls(
            origin=origin,
            identifier=data["identifier"],
            rev=data.get("rev"),
            checksum=data.get("checksum"),
            forgotten_at=data.get("forgotten_at"),
            reason=data.get("reason"),
            provenance=tuple(dict(p) for p in prov_raw),
        )


@dataclass(frozen=True)
class Withdrawal:
    """Space-scoped demotion record (RUNTIME.md 5.2 Rule 4, R-2).

    Erases nothing; signals that ``(origin, identifier)`` left ``space`` and MUST NOT
    be served in or silently re-entered into ``space``.
    """

    origin: str
    identifier: str
    space: str
    at: str
    by: str
    reason: str | None = None
    withdrawal: bool = True

    def __post_init__(self) -> None:
        validate_store_origin(self.origin)
        validate_uuid_identifier(self.identifier)
        validate_space_name(self.space)
        validate_principal_id(self.by)
        if self.withdrawal is not True:
            raise IdentityError("Withdrawal record requires withdrawal=True")

    def covers(self, origin: str, identifier: str, space: str) -> bool:
        return self.origin == origin and self.identifier == identifier and self.space == space

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "withdrawal": True,
            "origin": self.origin,
            "identifier": self.identifier,
            "space": self.space,
            "at": self.at,
            "by": self.by,
        }
        if self.reason is not None:
            data["reason"] = self.reason
        return data

    @classmethod
    def from_dict(
        cls, data: Mapping[str, Any], *, default_origin: str | None = None
    ) -> Withdrawal:
        origin = data.get("origin") or default_origin
        if origin is None:
            raise IdentityError("Withdrawal requires 'origin'")
        return cls(
            origin=origin,
            identifier=data["identifier"],
            space=data["space"],
            at=data["at"],
            by=data["by"],
            reason=data.get("reason"),
            withdrawal=bool(data.get("withdrawal", True)),
        )


@dataclass(frozen=True)
class ConflictRecord:
    """An open or resolved hub conflict (RUNTIME.md 3.2, 5.3)."""

    id: str
    kind: ConflictKind
    space: str
    origin: str
    identifier: str
    heads: tuple[str, ...] = ()
    status: ConflictStatus = "open"
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "kind": self.kind,
            "space": self.space,
            "origin": self.origin,
            "identifier": self.identifier,
            "status": self.status,
        }
        if self.heads:
            data["heads"] = list(self.heads)
        if self.details:
            data["details"] = copy.deepcopy(self.details)
        return data


@dataclass(frozen=True)
class AuditEvent:
    """Metadata-only audit event — strictly forbidden from carrying plaintext memory bodies."""

    event_id: str
    at: str
    event_type: str
    caller: str
    outcome: str
    origin: str | None = None
    identifier: str | None = None
    rev: str | None = None
    space: str | None = None
    reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if "body" in self.metadata or "secret" in self.metadata or "plaintext" in self.metadata:
            raise ValueError("AuditEvent metadata MUST NOT contain plaintext body or secret values")

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "event_id": self.event_id,
            "at": self.at,
            "event_type": self.event_type,
            "caller": self.caller,
            "outcome": self.outcome,
        }
        if self.origin is not None:
            data["origin"] = self.origin
        if self.identifier is not None:
            data["identifier"] = self.identifier
        if self.rev is not None:
            data["rev"] = self.rev
        if self.space is not None:
            data["space"] = self.space
        if self.reason is not None:
            data["reason"] = self.reason
        if self.metadata:
            data["metadata"] = copy.deepcopy(self.metadata)
        return data


class HubState:
    """In-memory, Neo4j-agnostic hub state backing the Pull Context and Import Gate."""

    def __init__(
        self,
        hub_origin: str,
        *,
        spaces: Sequence[Space] = (),
        principal_mappings: PrincipalMappingTable | None = None,
    ) -> None:
        validate_store_origin(hub_origin)
        self.hub_origin: str = hub_origin
        self.spaces: dict[str, Space] = {}
        self.grants: dict[str, dict[str, set[Permission]]] = {}
        # Immutable revision store keyed by (origin, identifier, rev)
        self.memories: dict[tuple[str, str, str], dict[str, Any]] = {}
        # Per-space heads: space -> { (origin, identifier) -> [head_rev, ...] }
        self.space_heads: dict[str, dict[tuple[str, str], list[str]]] = {}
        # Reverse index: (origin, identifier, rev) -> set of spaces currently serving it
        self.revision_spaces: dict[tuple[str, str, str], set[str]] = {}
        # All revisions ever observed for (origin, identifier) -> {rev: parent_revs}
        # Kept even when a single rev is emptied by a tombstone (RUNTIME 3.4 Rule 2)
        self.revision_graph: dict[tuple[str, str], dict[str, list[str]]] = {}
        # Metadata-only narrowest space retained when an input memory is forgotten
        # (prevents forgotten narrow inputs from silently lifting downstream scope ceilings)
        self.forgotten_ceilings: dict[tuple[str, str], str] = {}
        self.tombstones: list[Tombstone] = []
        self.withdrawals: list[Withdrawal] = []
        self.conflicts: dict[str, ConflictRecord] = {}
        self.principal_mappings: PrincipalMappingTable = (
            principal_mappings if principal_mappings is not None else PrincipalMappingTable()
        )
        self.audit_log: list[AuditEvent] = []

        for space in spaces:
            self.register_space(space)

    def register_space(self, space: Space) -> None:
        self.spaces[space.name] = space
        self.grants.setdefault(space.name, {})
        self.space_heads.setdefault(space.name, {})
        # Space creator/owner holds all four permissions (RUNTIME.md 3.4).
        self.grants[space.name].setdefault(space.owner, set()).update(ALL_PERMISSIONS)

    def ensure_private_space(self, principal: Principal) -> Space:
        """Ensure the caller's private space (``agent:<id>`` or ``user:<id>``) exists."""
        space_name = principal.private_space
        if space_name not in self.spaces:
            self.register_space(
                Space(
                    name=space_name,
                    owner=principal.id,
                    acl=SpaceACL(ref=space_name, version=1),
                    policy_mode="auto",
                )
            )
        return self.spaces[space_name]

    def grant(
        self, space_name: str, principal_id: str, permissions: Permission | Sequence[Permission]
    ) -> None:
        validate_space_name(space_name)
        validate_principal_id(principal_id)
        if space_name not in self.spaces:
            raise IdentityError(f"Unknown space {space_name!r}")
        perms = [permissions] if isinstance(permissions, str) else list(permissions)
        for perm in perms:
            if perm not in ALL_PERMISSIONS:
                raise IdentityError(f"Unknown permission {perm!r}")
        target = self.grants[space_name].setdefault(principal_id, set())
        target.update(perms)
        # RUNTIME.md 3.4: write includes read
        if "write" in target:
            target.add("read")

    def revoke(
        self, space_name: str, principal_id: str, permissions: Permission | Sequence[Permission]
    ) -> Space:
        """Revoke permissions and bump the space's ACL version (RUNTIME.md 5.2 Rule 4)."""
        validate_space_name(space_name)
        validate_principal_id(principal_id)
        if space_name not in self.spaces:
            raise IdentityError(f"Unknown space {space_name!r}")
        perms = [permissions] if isinstance(permissions, str) else list(permissions)
        existing = self.grants[space_name].get(principal_id)
        if existing is not None:
            for perm in perms:
                existing.discard(perm)
        updated_space = self.spaces[space_name].with_bumped_acl()
        self.spaces[space_name] = updated_space
        return updated_space

    def has_permission(
        self, principal: Principal | str, space_name: str, permission: Permission
    ) -> bool:
        """Check space permission strictly for ``principal.id`` (zero implicit delegation)."""
        pid = principal.id if isinstance(principal, Principal) else principal
        if space_name not in self.spaces:
            return False
        space = self.spaces[space_name]
        if space.owner == pid:
            return True
        perms = self.grants.get(space_name, {}).get(pid, set())
        if permission == "read":
            return "read" in perms or "write" in perms
        return permission in perms

    def readable_spaces(self, principal: Principal | str) -> list[str]:
        return sorted(
            name for name in self.spaces if self.has_permission(principal, name, "read")
        )

    def acl_versions(self, space_names: Sequence[str] | None = None) -> dict[str, int]:
        names = space_names if space_names is not None else list(self.spaces.keys())
        return {name: self.spaces[name].acl.version for name in names if name in self.spaces}

    def active_tombstone(
        self, origin: str, identifier: str, rev: str | None = None
    ) -> Tombstone | None:
        for tomb in self.tombstones:
            if tomb.covers(origin, identifier, rev):
                return tomb
        return None

    def active_withdrawal(self, origin: str, identifier: str, space: str) -> Withdrawal | None:
        for wd in self.withdrawals:
            if wd.covers(origin, identifier, space):
                return wd
        return None

    def current_heads(self, space_name: str, origin: str, identifier: str) -> list[str]:
        return list(self.space_heads.get(space_name, {}).get((origin, identifier), []))

    def spaces_serving(self, origin: str, identifier: str) -> list[str]:
        """Return every space that currently has at least one head for ``(origin, identifier)``."""
        result = [
            space_name
            for space_name, head_map in self.space_heads.items()
            if head_map.get((origin, identifier))
        ]
        return sorted(result)

    def lookup_revisions_by_identifier(
        self, identifier: str, *, origin: str | None = None
    ) -> list[tuple[str, str, dict[str, Any]]]:
        """Find stored revisions matching ``identifier`` (and optional ``origin``)."""
        matches: list[tuple[str, str, dict[str, Any]]] = []
        for (mem_origin, mem_id, mem_rev), mem in self.memories.items():
            if mem_id == identifier and (origin is None or mem_origin == origin):
                matches.append((mem_origin, mem_rev, mem))
        return matches

    def revision_exists(self, origin: str, identifier: str, rev: str) -> bool:
        """True if ``rev`` is stored or retained as an emptied graph node (RUNTIME 3.4 Rule 2)."""
        if (origin, identifier, rev) in self.memories:
            return True
        return rev in self.revision_graph.get((origin, identifier), {})

    def is_ancestor(
        self, origin: str, identifier: str, candidate_rev: str, from_rev: str
    ) -> bool:
        """True if ``candidate_rev`` is strictly an ancestor of ``from_rev``."""
        if candidate_rev == from_rev:
            return False
        graph = self.revision_graph.get((origin, identifier), {})
        visited: set[str] = set()
        stack = [from_rev]
        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            mem = self.memories.get((origin, identifier, current))
            if mem is not None:
                ancestors = mem.get("ancestors") or []
                if candidate_rev in ancestors:
                    return True
            parents = graph.get(current, [])
            if candidate_rev in parents:
                return True
            stack.extend(parents)
        return False

    def compute_ancestors(
        self,
        origin: str,
        identifier: str,
        parents: Sequence[str],
        *,
        limit: int = 32,
    ) -> list[str]:
        """Compute nearest-first breadth-first ancestors list (RUNTIME.md 3.2)."""
        graph = self.revision_graph.get((origin, identifier), {})
        seen: set[str] = set()
        ordered: list[str] = []
        queue = list(parents)
        while queue and len(ordered) < limit:
            rev = queue.pop(0)
            if rev in seen:
                continue
            seen.add(rev)
            ordered.append(rev)
            mem = self.memories.get((origin, identifier, rev))
            next_parents = list(graph.get(rev, []))
            if not next_parents and mem is not None:
                next_parents = list(mem.get("ancestors") or [])
            for parent in next_parents:
                if parent not in seen:
                    queue.append(parent)
        return ordered

    def put_memory(
        self,
        memory: Mapping[str, Any],
        *,
        space: str,
        origin: str | None = None,
        supersedes: Sequence[str] = (),
        heads_override: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Store a validated memory revision in ``space`` and update per-space heads."""
        validate_space_name(space)
        if space not in self.spaces:
            raise IdentityError(f"Unknown space {space!r}")

        mem = copy.deepcopy(dict(memory))
        mem_origin = origin or mem.get("origin") or self.hub_origin
        validate_store_origin(mem_origin)
        identifier = validate_uuid_identifier(mem["identifier"])
        rev = validate_rev(mem["rev"])

        mem["origin"] = mem_origin
        if "scope" not in mem:
            mem["scope"] = [space]
        if "checksum" not in mem:
            mem["checksum"] = compute_checksum(mem)

        # Extract parents from explicit supersedes or self-targeting supersedes links
        parents: list[str] = list(supersedes)
        if not parents:
            for link in mem.get("links") or []:
                if (
                    isinstance(link, Mapping)
                    and link.get("rel") == "supersedes"
                    and link.get("target") == identifier
                    and link.get("rev")
                    and link["rev"] not in parents
                ):
                    parents.append(link["rev"])

        key = (mem_origin, identifier, rev)
        self.memories[key] = mem
        self.revision_spaces.setdefault(key, set()).add(space)
        self.revision_graph.setdefault((mem_origin, identifier), {})[rev] = list(parents)

        head_map = self.space_heads.setdefault(space, {})
        existing_heads = list(head_map.get((mem_origin, identifier), []))
        if heads_override is not None:
            new_heads = list(heads_override)
        else:
            remaining = [
                h
                for h in existing_heads
                if h != rev
                and h not in parents
                and not self.is_ancestor(mem_origin, identifier, h, rev)
            ]
            new_heads = remaining + [rev]
        head_map[(mem_origin, identifier)] = new_heads
        return copy.deepcopy(mem)

    def apply_tombstone(self, tombstone: Tombstone, *, spaces: Sequence[str] | None = None) -> None:
        """Apply a tombstone: record it, erase covered content, preserve graph/ceiling metadata."""
        if not any(
            t.origin == tombstone.origin
            and t.identifier == tombstone.identifier
            and t.rev == tombstone.rev
            for t in self.tombstones
        ):
            self.tombstones.append(tombstone)

        mem_key = (tombstone.origin, tombstone.identifier)
        target_spaces = set(spaces) if spaces is not None else set(self.spaces.keys())

        # Record metadata-only narrowest space before erasing content (no body/content kept)
        serving = self.spaces_serving(tombstone.origin, tombstone.identifier)
        if serving:
            narrowest = narrowest_space(serving)
            existing_ceiling = self.forgotten_ceilings.get(mem_key)
            if existing_ceiling is None:
                self.forgotten_ceilings[mem_key] = narrowest
            else:
                self.forgotten_ceilings[mem_key] = narrowest_space([existing_ceiling, narrowest])

        # Erase content of covered revisions and remove from target spaces' heads
        for (orig, ident, rev) in list(self.memories.keys()):
            if tombstone.covers(orig, ident, rev):
                rev_spaces = self.revision_spaces.get((orig, ident, rev), set())
                rev_spaces.difference_update(target_spaces)
                if not rev_spaces:
                    del self.memories[(orig, ident, rev)]
                    self.revision_spaces.pop((orig, ident, rev), None)

        for space_name in target_spaces:
            head_map = self.space_heads.get(space_name, {})
            heads = head_map.get(mem_key)
            if heads:
                kept = [h for h in heads if not tombstone.covers(tombstone.origin, tombstone.identifier, h)]
                if kept:
                    head_map[mem_key] = kept
                else:
                    head_map.pop(mem_key, None)

    def demote(
        self,
        identifier: str,
        *,
        from_space: str,
        by: str,
        origin: str | None = None,
        at: str | None = None,
        reason: str | None = None,
        bump_acl: bool = True,
    ) -> Withdrawal:
        """Demote a memory out of ``from_space`` (RUNTIME.md 5.2 Rule 4, 5.3).

        Erases nothing from narrower spaces; removes the memory from ``from_space``'s heads,
        records a Withdrawal, and optionally bumps ``from_space``'s ACL version.
        """
        mem_origin = origin or self.hub_origin
        validate_store_origin(mem_origin)
        validate_uuid_identifier(identifier)
        validate_space_name(from_space)
        validate_principal_id(by)

        if from_space not in self.spaces:
            raise IdentityError(f"Unknown space {from_space!r}")

        mem_key = (mem_origin, identifier)
        removed_heads = self.space_heads.get(from_space, {}).pop(mem_key, [])
        for rev in removed_heads:
            rev_spaces = self.revision_spaces.get((mem_origin, identifier, rev))
            if rev_spaces is not None:
                rev_spaces.discard(from_space)

        wd = Withdrawal(
            origin=mem_origin,
            identifier=identifier,
            space=from_space,
            at=at or utc_now_iso(),
            by=by,
            reason=reason,
        )
        self.withdrawals.append(wd)
        if bump_acl:
            self.spaces[from_space] = self.spaces[from_space].with_bumped_acl()
        return wd

    def resolve_transitive_input_ceilings(
        self,
        memory: Mapping[str, Any],
        *,
        default_origin: str | None = None,
    ) -> list[tuple[str, list[str]]]:
        """Collect ``(input_identifier, authorized_spaces)`` across direct & transitive inputs.

        Walks ``links`` (``derived_from``, ``supported_by``, or ``type == 'memory'``) and
        ``evidence`` entries pointing to memory UUIDs, including retained ceiling metadata
        for forgotten inputs.

        Once a human promotes an input memory into a wider space, its ``authorized_spaces``
        includes that wider space so downstream agents can build on it within the promoted
        space while still preventing widening beyond it.
        """
        collected: list[tuple[str, list[str]]] = []
        visited: set[tuple[str, str]] = set()

        def _extract_refs(mem_obj: Mapping[str, Any], cur_origin: str) -> list[tuple[str, str]]:
            refs: list[tuple[str, str]] = []
            for link in mem_obj.get("links") or []:
                if not isinstance(link, Mapping):
                    continue
                rel = link.get("rel")
                target = link.get("target")
                link_type = link.get("type")
                if rel == "supersedes":
                    continue
                if not isinstance(target, str):
                    continue
                if rel in ("derived_from", "supported_by") or link_type == "memory":
                    ref_origin = link.get("origin") or cur_origin
                    refs.append((ref_origin, target))
            for ev in mem_obj.get("evidence") or []:
                if isinstance(ev, str):
                    refs.append((cur_origin, ev))
                elif isinstance(ev, Mapping):
                    ref = ev.get("ref")
                    if isinstance(ref, str):
                        ref_origin = ev.get("origin") or cur_origin
                        refs.append((ref_origin, ref))
            return refs

        root_origin = default_origin or memory.get("origin") or self.hub_origin
        queue = _extract_refs(memory, root_origin)

        while queue:
            ref_origin, target_id = queue.pop(0)
            try:
                validate_uuid_identifier(target_id)
            except IdentityError:
                continue

            candidate_keys: list[tuple[str, str]] = []
            if (ref_origin, target_id) in self.revision_graph or (
                ref_origin,
                target_id,
            ) in self.forgotten_ceilings:
                candidate_keys.append((ref_origin, target_id))
            else:
                for orig, ident in self.revision_graph:
                    if ident == target_id and (orig, ident) not in candidate_keys:
                        candidate_keys.append((orig, ident))
                for orig, ident in self.forgotten_ceilings:
                    if ident == target_id and (orig, ident) not in candidate_keys:
                        candidate_keys.append((orig, ident))

            for mem_key in candidate_keys:
                if mem_key in visited:
                    continue
                visited.add(mem_key)
                orig, ident = mem_key

                serving = self.spaces_serving(orig, ident)
                if serving:
                    collected.append((ident, serving))
                elif mem_key in self.forgotten_ceilings:
                    collected.append((ident, [self.forgotten_ceilings[mem_key]]))

                # Walk transitive upstream inputs of this memory
                for (m_orig, m_id, _m_rev), m_obj in self.memories.items():
                    if m_orig == orig and m_id == ident:
                        queue.extend(_extract_refs(m_obj, m_orig))

        return collected

    def resolve_transitive_input_spaces(
        self,
        memory: Mapping[str, Any],
        *,
        default_origin: str | None = None,
    ) -> list[tuple[str, str]]:
        """Flat view of ``(input_identifier, space_name)`` pairs across transitive inputs."""
        pairs: list[tuple[str, str]] = []
        for ident, spaces in self.resolve_transitive_input_ceilings(
            memory, default_origin=default_origin
        ):
            for sp in spaces:
                pairs.append((ident, sp))
        return pairs

    def apply_gate_result(self, result: Any) -> None:
        """Commit an already-validated ``GateResult`` into this in-memory ``HubState``."""
        for tomb in result.tombstones_applied:
            self.apply_tombstone(tomb)
        for wd in getattr(result, "withdrawals_applied", ()):
            if not any(
                w.origin == wd.origin and w.identifier == wd.identifier and w.space == wd.space
                for w in self.withdrawals
            ):
                self.withdrawals.append(wd)
                self.space_heads.get(wd.space, {}).pop((wd.origin, wd.identifier), None)
        for admitted in result.admitted:
            self.put_memory(
                admitted.memory,
                space=admitted.target_space,
                origin=admitted.memory["origin"],
                heads_override=admitted.heads,
            )
        for conflict in result.conflicts:
            self.conflicts[conflict.id] = conflict
        self.audit_log.extend(result.audit_events)

    def apply_promotion_result(self, result: Any) -> None:
        """Commit a validated ``PromotionResult`` (approval or pending review) into HubState."""
        if getattr(result, "admitted", None) is not None:
            admitted = result.admitted
            # Explicit human re-promotion clears any prior withdrawal for (origin, identifier, space)
            self.withdrawals = [
                w
                for w in self.withdrawals
                if not w.covers(admitted.memory["origin"], admitted.memory["identifier"], admitted.target_space)
            ]
            self.put_memory(
                admitted.memory,
                space=admitted.target_space,
                origin=admitted.memory["origin"],
                heads_override=admitted.heads,
            )
        if getattr(result, "conflict", None) is not None:
            self.conflicts[result.conflict.id] = result.conflict
        for cid in getattr(result, "resolved_conflict_ids", ()):
            existing = self.conflicts.get(cid)
            if existing is not None:
                self.conflicts[cid] = ConflictRecord(
                    id=existing.id,
                    kind=existing.kind,
                    space=existing.space,
                    origin=existing.origin,
                    identifier=existing.identifier,
                    heads=existing.heads,
                    status="resolved",
                    details=dict(existing.details),
                )
        self.audit_log.extend(result.audit_events)

    def snapshot_for_ui(self) -> dict[str, Any]:
        """Return a metadata-only, JSON-serializable hub snapshot for Web UI inspection.

        Exposes spaces, ACL versions, per-space heads, open/resolved conflicts, tombstones,
        withdrawals, and the metadata-only audit log — never plaintext memory bodies.
        """
        spaces_view: dict[str, Any] = {}
        for name in sorted(self.spaces.keys()):
            sp = self.spaces[name]
            head_map = self.space_heads.get(name, {})
            memories_meta = [
                {"origin": orig, "identifier": ident, "heads": list(heads)}
                for (orig, ident), heads in sorted(head_map.items())
            ]
            spaces_view[name] = {
                "space": sp.to_dict(),
                "grants": {
                    pid: sorted(perms)
                    for pid, perms in sorted(self.grants.get(name, {}).items())
                },
                "memories": memories_meta,
            }

        return {
            "hub_origin": self.hub_origin,
            "spaces": spaces_view,
            "conflicts": [c.to_dict() for c in self.conflicts.values()],
            "tombstones": [t.to_dict() for t in self.tombstones],
            "withdrawals": [w.to_dict() for w in self.withdrawals],
            "audit_log": [e.to_dict() for e in self.audit_log],
        }

    def snapshot_for_ui_json(self, *, indent: int | None = 2) -> str:
        """Serialize ``snapshot_for_ui()`` as deterministic JSON."""
        return json.dumps(self.snapshot_for_ui(), indent=indent, sort_keys=True)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubState:
        """Hydrate a ``HubState`` from a fixture dictionary."""
        mappings = PrincipalMappingTable(
            [PrincipalMapping.from_dict(m) for m in data.get("principal_mappings", ())]
        )
        spaces = [Space.from_dict(s) for s in data.get("spaces", ())]
        state = cls(
            hub_origin=data["hub_origin"],
            spaces=spaces,
            principal_mappings=mappings,
        )
        for space_name, principal_map in (data.get("grants") or {}).items():
            for principal_id, perms in principal_map.items():
                state.grant(space_name, principal_id, perms)

        for mem_entry in data.get("memories") or []:
            mem = copy.deepcopy(dict(mem_entry))
            # Support optional explicit space list (multi-space placement) or single scope
            target_spaces = mem.pop("_spaces", None) or mem.get("scope") or []
            if isinstance(target_spaces, str):
                target_spaces = [target_spaces]
            for sp in target_spaces:
                mem_copy = copy.deepcopy(mem)
                mem_copy["scope"] = [sp]
                if "access" not in mem_copy:
                    mem_copy["access"] = {
                        "owner": state.spaces[sp].owner,
                        "promotion": {
                            "status": "private" if sp.startswith(("agent:", "user:")) else "promoted",
                            "from": sp,
                            "by": state.spaces[sp].owner,
                            "at": mem_copy.get("created_at", utc_now_iso()),
                        },
                        "acl": state.spaces[sp].acl.to_dict(),
                    }
                if "checksum" not in mem_copy:
                    mem_copy["checksum"] = compute_checksum(mem_copy)
                state.put_memory(
                    mem_copy,
                    space=sp,
                    origin=mem_copy.get("origin", state.hub_origin),
                )

        for tomb_raw in data.get("tombstones") or []:
            state.apply_tombstone(
                Tombstone.from_dict(tomb_raw, default_origin=state.hub_origin)
            )

        for wd_raw in data.get("withdrawals") or []:
            wd = Withdrawal.from_dict(wd_raw, default_origin=state.hub_origin)
            state.withdrawals.append(wd)
            state.space_heads.get(wd.space, {}).pop((wd.origin, wd.identifier), None)

        return state

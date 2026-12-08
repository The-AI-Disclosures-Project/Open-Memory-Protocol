"""Identity, Origin, Principal, Space, and SelectionManifest primitives for OMP.

Implements the Neo4j-agnostic identity layer aligned with:
- SPEC.md 1.2, 3.3.1, 4.1 (lowercase RFC 9562 UUID identifiers, exact UTF-8 matching,
  store:<uuid> origin identifiers)
- RUNTIME.md 3.1, 3.2, 5.1, 5.2 (immutable (origin, identifier, rev) tuples,
  origin-qualified principal mapping without name/email matching,
  agent -> user -> team -> org space ladder, and SelectionManifest)
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any, Literal

StoreRole = Literal["hub", "edge"]
PrincipalKind = Literal["human", "agent"]
Permission = Literal["read", "write", "forget", "share"]
PolicyMode = Literal["auto", "review", "manual"]

ALL_PERMISSIONS: frozenset[Permission] = frozenset({"read", "write", "forget", "share"})

# Lowercase RFC 9562 canonical UUID (8-4-4-4-12 lowercase hex, no trimming/folding).
_LOWERCASE_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
_STORE_ORIGIN_RE = re.compile(
    r"^store:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
_PRINCIPAL_ID_RE = re.compile(r"^(user|agent):[^\s/:][^\s]*$")
_SPACE_NAME_RE = re.compile(r"^(agent|user|team|org):[^\s/:][^\s]*$")


class IdentityError(ValueError):
    """Raised when an OMP identifier, origin, principal, space, or manifest is invalid."""


def validate_uuid_identifier(identifier: str) -> str:
    """Validate that a memory identifier is a lowercase RFC 9562 UUID.

    Per SPEC.md 1.2 and RUNTIME.md 3.1:
    - MUST be a lowercase UUID.
    - Never derived from path, title, or body.
    - Compared as exact UTF-8 without case folding, trimming, or normalization.
    """
    if not isinstance(identifier, str) or not _LOWERCASE_UUID_RE.match(identifier):
        raise IdentityError(
            f"Memory identifier must be a lowercase RFC 9562 UUID, got {identifier!r}"
        )
    return identifier


def mint_memory_identifier() -> str:
    """Mint a fresh lowercase UUIDv4 memory identifier."""
    return str(uuid.uuid4())


def validate_store_origin(origin: str) -> str:
    """Validate a store origin identifier of the form ``store:<lowercase-uuid>``."""
    if not isinstance(origin, str) or not _STORE_ORIGIN_RE.match(origin):
        raise IdentityError(
            f"Store origin must match 'store:<lowercase-uuid>', got {origin!r}"
        )
    return origin


def validate_rev(rev: str) -> str:
    """Validate an opaque, non-empty revision identifier (SPEC.md 1.2, RUNTIME.md 3.2)."""
    if not isinstance(rev, str) or len(rev) == 0 or rev.strip() != rev:
        raise IdentityError(
            f"Revision id 'rev' must be a non-empty string without leading/trailing whitespace, "
            f"got {rev!r}"
        )
    return rev


def mint_rev(
    *,
    checksum: str | None = None,
    parents: Sequence[str] = (),
    nonce: str | None = None,
) -> str:
    """Mint a unique, opaque revision identifier.

    Uses a SHA-256 digest over optional checksum, parent revs, and a fresh UUIDv4 nonce
    (unless an explicit nonce is supplied for deterministic testing).
    """
    salt = nonce if nonce is not None else uuid.uuid4().hex
    payload = "|".join([checksum or "", ",".join(parents), salt]).encode("utf-8")
    return f"rev-{hashlib.sha256(payload).hexdigest()[:12]}"


@dataclass(frozen=True)
class StoreOrigin:
    """Distinguishes Hub origins from local Relate edge store origins."""

    origin: str
    role: StoreRole
    name: str | None = None

    def __post_init__(self) -> None:
        validate_store_origin(self.origin)
        if self.role not in ("hub", "edge"):
            raise IdentityError(f"StoreOrigin role must be 'hub' or 'edge', got {self.role!r}")

    @property
    def is_hub(self) -> bool:
        return self.role == "hub"

    @property
    def is_edge(self) -> bool:
        return self.role == "edge"

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"origin": self.origin, "role": self.role}
        if self.name is not None:
            data["name"] = self.name
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StoreOrigin:
        return cls(
            origin=data["origin"],
            role=data["role"],
            name=data.get("name"),
        )


def mint_store_origin(role: StoreRole = "edge", name: str | None = None) -> StoreOrigin:
    """Mint a new StoreOrigin with a fresh ``store:<uuid>`` identifier."""
    return StoreOrigin(origin=f"store:{uuid.uuid4()}", role=role, name=name)


@dataclass(frozen=True)
class MemoryKey:
    """Global key ``(origin, identifier)`` for a memory across stores (SPEC.md 4.1)."""

    origin: str
    identifier: str

    def __post_init__(self) -> None:
        validate_store_origin(self.origin)
        validate_uuid_identifier(self.identifier)


@dataclass(frozen=True)
class RevisionKey:
    """Immutable revision identity tuple ``(origin, identifier, rev)`` (RUNTIME.md 3.2)."""

    origin: str
    identifier: str
    rev: str

    def __post_init__(self) -> None:
        validate_store_origin(self.origin)
        validate_uuid_identifier(self.identifier)
        validate_rev(self.rev)

    @property
    def memory_key(self) -> MemoryKey:
        return MemoryKey(origin=self.origin, identifier=self.identifier)


def validate_principal_id(principal_id: str) -> str:
    """Validate ``user:<id>`` or ``agent:<id>`` principal identifiers."""
    if not isinstance(principal_id, str) or not _PRINCIPAL_ID_RE.match(principal_id):
        raise IdentityError(
            f"Principal id must match 'user:<id>' or 'agent:<id>', got {principal_id!r}"
        )
    return principal_id


@dataclass(frozen=True)
class Principal:
    """Authenticated caller principal (``user:<id>`` or ``agent:<id>``).

    ``acting_for`` records optional human delegation (``user:<id>``) for provenance
    attribution. Under zero-delegation access control, permissions are checked against
    ``self.id``, not implicitly inherited from ``acting_for``.

    ``display_name`` and ``email`` are strictly informational and MUST NEVER be used
    for cross-store principal matching (RUNTIME.md 5.2 Rule 2).
    """

    id: str
    acting_for: str | None = None
    origin: str | None = None
    display_name: str | None = None
    email: str | None = None

    def __post_init__(self) -> None:
        validate_principal_id(self.id)
        if self.acting_for is not None:
            validate_principal_id(self.acting_for)
            if not self.acting_for.startswith("user:"):
                raise IdentityError(
                    f"acting_for delegation must name a human 'user:<id>', got {self.acting_for!r}"
                )
        if self.origin is not None:
            validate_store_origin(self.origin)

    @property
    def kind(self) -> PrincipalKind:
        return "human" if self.id.startswith("user:") else "agent"

    @property
    def private_space(self) -> str:
        """Default private space owned by this principal (``agent:<id>`` or ``user:<id>``)."""
        return self.id

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"id": self.id, "kind": self.kind}
        if self.acting_for is not None:
            data["acting_for"] = self.acting_for
        if self.origin is not None:
            data["origin"] = self.origin
        if self.display_name is not None:
            data["display_name"] = self.display_name
        if self.email is not None:
            data["email"] = self.email
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Principal:
        return cls(
            id=data["id"],
            acting_for=data.get("acting_for"),
            origin=data.get("origin"),
            display_name=data.get("display_name"),
            email=data.get("email"),
        )


@dataclass(frozen=True)
class PrincipalMapping:
    """Admin-approved cross-store principal mapping (RUNTIME.md 5.2 Rule 2)."""

    remote_origin: str
    remote_principal: str
    local_principal: str
    approved_by: str
    approved_at: str

    def __post_init__(self) -> None:
        validate_store_origin(self.remote_origin)
        validate_principal_id(self.remote_principal)
        validate_principal_id(self.local_principal)
        validate_principal_id(self.approved_by)

    def to_dict(self) -> dict[str, Any]:
        return {
            "remote_origin": self.remote_origin,
            "remote_principal": self.remote_principal,
            "local_principal": self.local_principal,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PrincipalMapping:
        return cls(
            remote_origin=data["remote_origin"],
            remote_principal=data["remote_principal"],
            local_principal=data["local_principal"],
            approved_by=data["approved_by"],
            approved_at=data["approved_at"],
        )


class PrincipalMappingTable:
    """Origin-qualified cross-store principal mapping table (RUNTIME.md 5.2 Rule 2).

    Mappings are keyed strictly by exact UTF-8 ``(remote_origin, remote_principal)``.
    Display names and email addresses are NEVER used to match principals across origins.
    """

    def __init__(self, mappings: Sequence[PrincipalMapping] = ()) -> None:
        self._table: dict[tuple[str, str], PrincipalMapping] = {}
        for mapping in mappings:
            self.register(mapping)

    def register(self, mapping: PrincipalMapping) -> None:
        key = (mapping.remote_origin, mapping.remote_principal)
        self._table[key] = mapping

    def resolve(self, remote_origin: str, remote_principal: str) -> str | None:
        """Resolve an origin-qualified remote principal to a local principal id.

        Returns ``None`` if no explicit administrator-approved mapping exists.
        """
        validate_store_origin(remote_origin)
        validate_principal_id(remote_principal)
        mapping = self._table.get((remote_origin, remote_principal))
        return mapping.local_principal if mapping is not None else None

    def resolve_principal(self, principal: Principal, *, local_origin: str) -> str | None:
        """Resolve a Principal object to a local principal id.

        If ``principal.origin`` is absent or equals ``local_origin``, returns ``principal.id``.
        Otherwise requires an explicit table entry; ignores ``display_name`` and ``email``.
        """
        validate_store_origin(local_origin)
        if principal.origin is None or principal.origin == local_origin:
            return principal.id
        return self.resolve(principal.origin, principal.id)

    def report_mapping(self, remote_origin: str, remote_principal: str) -> dict[str, Any]:
        """Return an auditable report of how a remote principal mapped (or failed to map)."""
        mapping = self._table.get((remote_origin, remote_principal))
        if mapping is None:
            return {
                "mapped": False,
                "remote_origin": remote_origin,
                "remote_principal": remote_principal,
                "local_principal": None,
            }
        return {
            "mapped": True,
            "remote_origin": mapping.remote_origin,
            "remote_principal": mapping.remote_principal,
            "local_principal": mapping.local_principal,
            "approved_by": mapping.approved_by,
            "approved_at": mapping.approved_at,
        }

    def all_mappings(self) -> list[PrincipalMapping]:
        return list(self._table.values())


class SpaceTier(IntEnum):
    """Narrow-to-wide space visibility ladder (RUNTIME.md 5.1)."""

    AGENT = 0
    USER = 1
    TEAM = 2
    ORG = 3


_TIER_BY_PREFIX: dict[str, SpaceTier] = {
    "agent": SpaceTier.AGENT,
    "user": SpaceTier.USER,
    "team": SpaceTier.TEAM,
    "org": SpaceTier.ORG,
}


def validate_space_name(space_name: str) -> str:
    """Validate a space identifier of the form ``(agent|user|team|org):<slug>``."""
    if not isinstance(space_name, str) or not _SPACE_NAME_RE.match(space_name):
        raise IdentityError(
            f"Space name must match '(agent|user|team|org):<slug>', got {space_name!r}"
        )
    return space_name


def space_tier(space_name: str) -> SpaceTier:
    """Return the ladder tier of a validated space name."""
    validate_space_name(space_name)
    prefix = space_name.split(":", 1)[0]
    return _TIER_BY_PREFIX[prefix]


def is_wider(target_space: str, source_space: str) -> bool:
    """True if ``target_space`` is strictly wider on the ladder than ``source_space``."""
    return space_tier(target_space) > space_tier(source_space)


def is_narrower_or_equal(target_space: str, ceiling_space: str) -> bool:
    """True if ``target_space`` stays within ``ceiling_space``'s scope ceiling.

    Rules:
    - Strictly narrower tier (e.g., ``agent:a`` <= ``user:alice`` <= ``team:t`` <= ``org:o``): True.
    - Same tier: True ONLY when it is the exact same space (prevents lateral leakage such as
      ``user:alice`` -> ``user:bob`` or ``team:alpha`` -> ``team:beta``).
    - Strictly wider tier (e.g., ``org:acme`` vs ``user:alice``): False.
    """
    t_tier = space_tier(target_space)
    c_tier = space_tier(ceiling_space)
    if t_tier < c_tier:
        return True
    if t_tier == c_tier:
        return target_space == ceiling_space
    return False


def narrowest_space(spaces: Sequence[str]) -> str:
    """Return the narrowest space in a non-empty sequence (ties broken deterministically)."""
    if not spaces:
        raise IdentityError("Cannot determine narrowest space of an empty sequence")
    return min(spaces, key=lambda s: (space_tier(s), s))


def exceeds_scope_ceiling(
    target_space: str, input_spaces: Sequence[str]
) -> tuple[bool, str | None]:
    """Check whether ``target_space`` exceeds the scope ceiling of any input space.

    Returns ``(True, limiting_space)`` on violation (choosing the narrowest violating input
    space for deterministic diagnostics), or ``(False, None)`` when allowed.
    """
    validate_space_name(target_space)
    violating = [s for s in input_spaces if not is_narrower_or_equal(target_space, s)]
    if not violating:
        return False, None
    return True, narrowest_space(violating)


@dataclass(frozen=True)
class SpaceACL:
    """Space ACL reference and monotonic version (RUNTIME.md 5.2)."""

    ref: str
    version: int = 1

    def __post_init__(self) -> None:
        validate_space_name(self.ref)
        if not isinstance(self.version, int) or isinstance(self.version, bool) or self.version < 1:
            raise IdentityError(f"SpaceACL version must be a positive int, got {self.version!r}")

    def bumped(self) -> SpaceACL:
        return SpaceACL(ref=self.ref, version=self.version + 1)

    def to_dict(self) -> dict[str, Any]:
        return {"ref": self.ref, "version": self.version}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SpaceACL:
        return cls(ref=data["ref"], version=int(data["version"]))


@dataclass(frozen=True)
class Space:
    """A named line of history and access-control boundary inside a hub (RUNTIME.md 5.1)."""

    name: str
    owner: str
    acl: SpaceACL
    policy_mode: PolicyMode = "auto"

    def __post_init__(self) -> None:
        validate_space_name(self.name)
        validate_principal_id(self.owner)
        if self.acl.ref != self.name:
            raise IdentityError(
                f"SpaceACL ref {self.acl.ref!r} must match space name {self.name!r}"
            )
        if self.policy_mode not in ("auto", "review", "manual"):
            raise IdentityError(f"Invalid policy_mode {self.policy_mode!r}")

    @property
    def tier(self) -> SpaceTier:
        return space_tier(self.name)

    def with_bumped_acl(self) -> Space:
        return Space(
            name=self.name,
            owner=self.owner,
            acl=self.acl.bumped(),
            policy_mode=self.policy_mode,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "tier": self.tier.name.lower(),
            "owner": self.owner,
            "acl": self.acl.to_dict(),
            "policy_mode": self.policy_mode,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Space:
        name = data["name"]
        acl_raw = data.get("acl") or {"ref": name, "version": 1}
        return cls(
            name=name,
            owner=data["owner"],
            acl=SpaceACL.from_dict(acl_raw),
            policy_mode=data.get("policy_mode", "auto"),
        )


def parse_iso8601(ts: str) -> datetime:
    """Parse an ISO 8601 timestamp into an aware UTC datetime."""
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def utc_now_iso() -> str:
    """Return the current UTC instant in ISO 8601 ``Z`` format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class SelectionManifest:
    """Records the exact scoped subset held by a pulled Relate edge file.

    ``zero_delegation`` MUST be ``True``: holding a pulled Relate file grants zero authority
    to widen access, re-share spaces, or act as another principal on push-back.
    """

    selection_id: str
    hub_origin: str
    caller: str
    readable_spaces: tuple[str, ...]
    acl_versions: dict[str, int]
    pulled_at: str
    expires_at: str
    zero_delegation: bool = True
    acting_for: str | None = None
    edge_origin: str | None = None

    def __post_init__(self) -> None:
        validate_uuid_identifier(self.selection_id)
        validate_store_origin(self.hub_origin)
        validate_principal_id(self.caller)
        if self.zero_delegation is not True:
            raise IdentityError(
                "SelectionManifest requires zero_delegation=True; edge copies cannot delegate access"
            )
        for space in self.readable_spaces:
            validate_space_name(space)
            if space not in self.acl_versions:
                raise IdentityError(f"SelectionManifest missing acl_version for space {space!r}")
        for space, version in self.acl_versions.items():
            validate_space_name(space)
            if not isinstance(version, int) or isinstance(version, bool) or version < 1:
                raise IdentityError(f"Invalid acl_version for {space!r}: {version!r}")
        if self.acting_for is not None:
            validate_principal_id(self.acting_for)
        if self.edge_origin is not None:
            validate_store_origin(self.edge_origin)
        if parse_iso8601(self.expires_at) < parse_iso8601(self.pulled_at):
            raise IdentityError("SelectionManifest expires_at cannot precede pulled_at")

    def is_expired(self, now: str | datetime | None = None) -> bool:
        if now is None:
            now_dt = datetime.now(timezone.utc)
        elif isinstance(now, str):
            now_dt = parse_iso8601(now)
        else:
            now_dt = now.astimezone(timezone.utc)
        return now_dt > parse_iso8601(self.expires_at)

    def stale_spaces(self, current_acl_versions: Mapping[str, int]) -> list[str]:
        """Return spaces whose hub ACL version has advanced since this manifest was pulled."""
        stale: list[str] = []
        for space, pulled_ver in self.acl_versions.items():
            current_ver = current_acl_versions.get(space)
            if current_ver is None or current_ver > pulled_ver:
                stale.append(space)
        return sorted(stale)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "selection_id": self.selection_id,
            "hub_origin": self.hub_origin,
            "caller": self.caller,
            "readable_spaces": list(self.readable_spaces),
            "acl_versions": dict(self.acl_versions),
            "pulled_at": self.pulled_at,
            "expires_at": self.expires_at,
            "zero_delegation": self.zero_delegation,
        }
        if self.acting_for is not None:
            data["acting_for"] = self.acting_for
        if self.edge_origin is not None:
            data["edge_origin"] = self.edge_origin
        return data

    def to_json(self, *, indent: int | None = None) -> str:
        """Serialize this manifest as deterministic JSON for edge files and Web UI display."""
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SelectionManifest:
        return cls(
            selection_id=data["selection_id"],
            hub_origin=data["hub_origin"],
            caller=data["caller"],
            readable_spaces=tuple(data["readable_spaces"]),
            acl_versions={k: int(v) for k, v in data["acl_versions"].items()},
            pulled_at=data["pulled_at"],
            expires_at=data["expires_at"],
            zero_delegation=bool(data.get("zero_delegation", True)),
            acting_for=data.get("acting_for"),
            edge_origin=data.get("edge_origin"),
        )

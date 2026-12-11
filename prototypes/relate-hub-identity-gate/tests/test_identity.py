"""Unit tests for the OMP Identity & ID layer (identity.py)."""

from __future__ import annotations

import pytest

from relate_hub_identity_gate.identity import (
    IdentityError,
    MemoryKey,
    Principal,
    PrincipalMapping,
    PrincipalMappingTable,
    RevisionKey,
    SelectionManifest,
    Space,
    SpaceACL,
    SpaceTier,
    StoreOrigin,
    exceeds_scope_ceiling,
    is_narrower_or_equal,
    is_wider,
    mint_memory_identifier,
    mint_rev,
    mint_store_origin,
    narrowest_space,
    space_tier,
    validate_store_origin,
    validate_uuid_identifier,
)


def test_store_origin_distinguishes_hub_and_edge():
    hub = mint_store_origin(role="hub", name="Neo4j Hub")
    edge = mint_store_origin(role="edge", name="Local Relate Edge")

    assert hub.is_hub and not hub.is_edge
    assert edge.is_edge and not edge.is_hub
    assert hub.origin.startswith("store:")
    assert edge.origin.startswith("store:")
    assert hub.origin != edge.origin
    assert StoreOrigin.from_dict(hub.to_dict()) == hub


def test_store_origin_rejects_product_names_and_uppercase_uuids():
    with pytest.raises(IdentityError):
        validate_store_origin("neo4j-hub")
    with pytest.raises(IdentityError):
        validate_store_origin("store:11111111-1111-4111-8111-11111111111A")  # uppercase not allowed
    with pytest.raises(IdentityError):
        validate_store_origin(" store:11111111-1111-4111-8111-111111111111")  # no trimming


def test_identifier_must_be_lowercase_uuid_never_path_or_title():
    uid = mint_memory_identifier()
    assert validate_uuid_identifier(uid) == uid

    for invalid in (
        "team/preferences/status.md",
        "Status updates move to Friday",
        "9B2E7C14-3F6A-4D1E-8A5B-2C7F9E0D4B31",  # uppercase
        " 9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31 ",  # whitespace
        "",
    ):
        with pytest.raises(IdentityError):
            validate_uuid_identifier(invalid)


def test_memory_and_revision_identity_tuples():
    origin = "store:11111111-1111-4111-8111-111111111111"
    ident = "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31"
    rev = mint_rev(checksum="sha256:abc", parents=["r0"])

    rk = RevisionKey(origin=origin, identifier=ident, rev=rev)
    assert rk.memory_key == MemoryKey(origin=origin, identifier=ident)
    assert rk == RevisionKey(origin=origin, identifier=ident, rev=rev)

    with pytest.raises(IdentityError):
        RevisionKey(origin=origin, identifier=ident, rev="")


def test_principal_and_delegation_validation():
    agent = Principal(
        id="agent:claude-code",
        acting_for="user:alice",
        display_name="Claude",
        email="alice@example.com",
    )
    assert agent.kind == "agent"
    assert agent.private_space == "agent:claude-code"

    human = Principal(id="user:alice", display_name="Alice", email="alice@example.com")
    assert human.kind == "human"
    assert human.private_space == "user:alice"

    with pytest.raises(IdentityError):
        Principal(id="team:platform")  # not a principal
    with pytest.raises(IdentityError):
        Principal(id="agent:bot", acting_for="agent:other")  # acting_for must be user:*


def test_principal_mapping_never_matches_by_display_name_or_email():
    hub_origin = "store:11111111-1111-4111-8111-111111111111"
    remote_a = "store:22222222-2222-4222-8222-222222222222"
    remote_b = "store:33333333-3333-4333-8333-333333333333"

    table = PrincipalMappingTable(
        [
            PrincipalMapping(
                remote_origin=remote_a,
                remote_principal="user:alice",
                local_principal="user:alice-local",
                approved_by="user:admin",
                approved_at="2026-12-08T10:00:00Z",
            )
        ]
    )

    # Exact (origin, principal) maps cleanly
    assert table.resolve(remote_a, "user:alice") == "user:alice-local"
    report = table.report_mapping(remote_a, "user:alice")
    assert report["mapped"] is True
    assert report["approved_by"] == "user:admin"

    # Identical id, display_name, and email on a DIFFERENT origin MUST NOT map!
    impostor = Principal(
        id="user:alice",
        origin=remote_b,
        display_name="Alice",
        email="alice@example.com",
    )
    assert table.resolve_principal(impostor, local_origin=hub_origin) is None
    assert table.report_mapping(remote_b, "user:alice")["mapped"] is False


def test_space_ladder_and_scope_ceiling_rules():
    assert space_tier("agent:a") == SpaceTier.AGENT
    assert space_tier("user:alice") == SpaceTier.USER
    assert space_tier("team:platform") == SpaceTier.TEAM
    assert space_tier("org:acme") == SpaceTier.ORG

    assert is_wider("org:acme", "team:platform")
    assert is_wider("team:platform", "user:alice")
    assert is_wider("user:alice", "agent:a")
    assert not is_wider("agent:a", "user:alice")

    # Narrower or identical is permitted
    assert is_narrower_or_equal("agent:a", "user:alice")
    assert is_narrower_or_equal("user:alice", "user:alice")
    # Lateral cross-space at same tier is NOT permitted!
    assert not is_narrower_or_equal("user:bob", "user:alice")
    assert not is_narrower_or_equal("team:beta", "team:alpha")
    # Wider tier is NOT permitted!
    assert not is_narrower_or_equal("org:acme", "user:alice")

    assert narrowest_space(["org:acme", "team:platform", "user:alice"]) == "user:alice"

    exceeded, limiter = exceeds_scope_ceiling("org:acme", ["team:platform", "user:alice"])
    assert exceeded is True
    assert limiter == "user:alice"

    exceeded_ok, limiter_ok = exceeds_scope_ceiling("agent:a", ["team:platform", "user:alice"])
    assert exceeded_ok is False
    assert limiter_ok is None


def test_space_acl_and_selection_manifest():
    sp = Space(name="team:platform", owner="user:alice", acl=SpaceACL(ref="team:platform", version=2))
    assert sp.with_bumped_acl().acl.version == 3

    manifest = SelectionManifest(
        selection_id=mint_memory_identifier(),
        hub_origin="store:11111111-1111-4111-8111-111111111111",
        caller="agent:codex-1",
        readable_spaces=("agent:codex-1", "team:platform"),
        acl_versions={"agent:codex-1": 1, "team:platform": 2},
        pulled_at="2026-12-08T10:00:00Z",
        expires_at="2026-12-08T11:00:00Z",
        zero_delegation=True,
    )
    assert manifest.is_expired("2026-12-08T10:30:00Z") is False
    assert manifest.is_expired("2026-12-08T11:00:01Z") is True
    assert manifest.stale_spaces({"agent:codex-1": 1, "team:platform": 3}) == ["team:platform"]
    assert SelectionManifest.from_dict(manifest.to_dict()) == manifest

    with pytest.raises(IdentityError):
        SelectionManifest(
            selection_id=mint_memory_identifier(),
            hub_origin="store:11111111-1111-4111-8111-111111111111",
            caller="agent:codex-1",
            readable_spaces=("agent:codex-1",),
            acl_versions={"agent:codex-1": 1},
            pulled_at="2026-12-08T10:00:00Z",
            expires_at="2026-12-08T11:00:00Z",
            zero_delegation=False,
        )

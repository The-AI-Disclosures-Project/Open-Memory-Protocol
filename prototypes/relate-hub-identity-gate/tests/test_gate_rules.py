"""Focused unit tests for Import Gate rules and edge cases (gate.py)."""

from __future__ import annotations

import json

import pytest

from relate_hub_identity_gate.gate import (
    detect_secrets,
    resolve_pull_context,
    validate_staged_push,
)
from relate_hub_identity_gate.hub_state import HubState, Tombstone
from relate_hub_identity_gate.identity import (
    IdentityError,
    Principal,
    Space,
    SpaceACL,
)

HUB_ORIGIN = "store:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
EDGE_ORIGIN = "store:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"


def _make_hub() -> HubState:
    hub = HubState(
        hub_origin=HUB_ORIGIN,
        spaces=[
            Space(name="agent:a1", owner="agent:a1", acl=SpaceACL(ref="agent:a1", version=1)),
            Space(name="user:alice", owner="user:alice", acl=SpaceACL(ref="user:alice", version=1)),
            Space(name="team:eng", owner="user:alice", acl=SpaceACL(ref="team:eng", version=2)),
            Space(
                name="org:acme",
                owner="user:admin",
                acl=SpaceACL(ref="org:acme", version=1),
                policy_mode="review",
            ),
        ],
    )
    hub.grant("team:eng", "agent:a1", ["read", "write"])
    hub.grant("org:acme", "agent:a1", ["read", "write"])
    return hub


def test_pull_context_cli_args_and_manifest_binding():
    hub = _make_hub()
    agent = Principal(id="agent:a1", acting_for="user:alice")
    ctx = resolve_pull_context(agent, hub, now="2026-12-08T10:00:00Z", edge_origin=EDGE_ORIGIN)

    assert "user:alice" not in ctx.readable_spaces
    assert set(ctx.readable_spaces) == {"agent:a1", "team:eng", "org:acme"}
    assert ctx.selection_manifest.zero_delegation is True

    cli = ctx.to_cli_args()
    assert "--param" in cli
    assert any(arg.startswith("readable_spaces=") for arg in cli)

    # Zero delegation: another principal cannot push using agent:a1's SelectionManifest
    other_agent = Principal(id="agent:other")
    with pytest.raises(IdentityError):
        validate_staged_push(
            other_agent,
            [{"body": "hijack"}],
            [],
            hub,
            selection_manifest=ctx.selection_manifest,
        )


def test_immutability_violation_rejected_on_same_rev_different_body():
    hub = _make_hub()
    agent = Principal(id="agent:a1", acting_for="user:alice")
    mem_id = "12345678-1234-4123-8123-123456789001"
    hub.put_memory(
        {
            "identifier": mem_id,
            "rev": "r1",
            "media_type": "text/plain",
            "created_at": "2026-12-08T09:00:00Z",
            "body": "Original immutable body",
        },
        space="team:eng",
    )

    result = validate_staged_push(
        agent,
        [
            {
                "identifier": mem_id,
                "origin": HUB_ORIGIN,
                "rev": "r1",
                "space": "team:eng",
                "body": "Mutated body under the same rev!",
            }
        ],
        [],
        hub,
    )
    assert result.admitted == []
    assert result.receipts[0].outcome == "rejected"
    assert result.receipts[0].reason == "immutability_violation"


def test_single_rev_tombstone_blocks_same_rev_but_allows_new_superseding_rev():
    """RUNTIME 3.4 Rules 2 & 4: rev-specific tombstone empties only that rev."""
    hub = _make_hub()
    agent = Principal(id="agent:a1", acting_for="user:alice")
    mem_id = "12345678-1234-4123-8123-123456789002"
    hub.put_memory(
        {
            "identifier": mem_id,
            "rev": "r1",
            "media_type": "text/plain",
            "created_at": "2026-12-08T09:00:00Z",
            "body": "Revision with accidental PII.",
        },
        space="team:eng",
    )
    hub.apply_tombstone(
        Tombstone(origin=HUB_ORIGIN, identifier=mem_id, rev="r1", reason="user_request")
    )

    # Re-pushing forgotten r1 is rejected
    res_old = validate_staged_push(
        agent,
        [{"identifier": mem_id, "origin": HUB_ORIGIN, "rev": "r1", "space": "team:eng", "body": "x"}],
        [],
        hub,
    )
    assert res_old.receipts[0].outcome == "rejected"
    assert res_old.receipts[0].reason == "forgotten"

    # Writing new r2 superseding emptied r1 is allowed (RUNTIME 3.4 Rule 4)
    res_new = validate_staged_push(
        agent,
        [
            {
                "identifier": mem_id,
                "origin": HUB_ORIGIN,
                "rev": "r2",
                "supersedes": ["r1"],
                "space": "team:eng",
                "body": "Redacted replacement revision.",
            }
        ],
        [],
        hub,
    )
    assert res_new.receipts[0].outcome == "updated"
    assert res_new.admitted[0].memory["rev"] == "r2"


def test_forgotten_narrow_input_still_enforces_scope_ceiling():
    """Forgetting a narrow input erases content but retains metadata-only ceiling."""
    hub = _make_hub()
    agent = Principal(id="agent:a1", acting_for="user:alice")
    private_id = "12345678-1234-4123-8123-123456789003"
    hub.put_memory(
        {
            "identifier": private_id,
            "rev": "r1",
            "media_type": "text/plain",
            "created_at": "2026-12-08T09:00:00Z",
            "body": "Alice secret private note",
        },
        space="user:alice",
    )
    hub.apply_tombstone(
        Tombstone(origin=HUB_ORIGIN, identifier=private_id, reason="user_request")
    )
    assert (HUB_ORIGIN, private_id, "r1") not in hub.memories  # content completely erased

    # Attempting to push a memory derived from the forgotten narrow input to team:eng fails ceiling!
    res = validate_staged_push(
        agent,
        [
            {
                "space": "team:eng",
                "links": [{"rel": "derived_from", "type": "memory", "target": private_id}],
                "body": "Summary referencing forgotten private note.",
            }
        ],
        [],
        hub,
    )
    assert res.receipts[0].outcome == "rejected"
    assert res.receipts[0].reason == "scope_ceiling_exceeded"
    assert res.receipts[0].details["limiting_space"] == "user:alice"


def test_review_policy_space_requires_pending_review_without_downgrade():
    hub = _make_hub()
    agent = Principal(id="agent:a1", acting_for="user:alice")
    res = validate_staged_push(
        agent,
        [{"space": "org:acme", "body": "Company-wide RFC summary."}],
        [],
        hub,
    )
    assert res.admitted == []
    assert res.receipts[0].outcome == "pending_review"
    assert res.receipts[0].target_space == "org:acme"
    assert res.conflicts[0].kind == "promotion"


def test_partial_forget_creates_pending_forget_conflict():
    hub = _make_hub()
    alice = Principal(id="user:alice")
    mem_id = "12345678-1234-4123-8123-123456789004"
    # Memory lives in team:eng (alice owns -> has forget) AND org:acme (admin owns -> alice lacks forget)
    hub.put_memory(
        {
            "identifier": mem_id,
            "rev": "r1",
            "media_type": "text/plain",
            "created_at": "2026-12-08T09:00:00Z",
            "body": "Shared across team and org.",
        },
        space="team:eng",
    )
    hub.put_memory(
        {
            "identifier": mem_id,
            "rev": "r1",
            "media_type": "text/plain",
            "created_at": "2026-12-08T09:00:00Z",
            "body": "Shared across team and org.",
        },
        space="org:acme",
    )

    res = validate_staged_push(
        alice,
        [],
        [{"origin": HUB_ORIGIN, "identifier": mem_id, "reason": "user_request"}],
        hub,
    )
    assert res.receipts[0].outcome == "pending_forget"
    assert res.receipts[0].details["forgotten_in"] == ["team:eng"]
    assert res.receipts[0].details["pending_in"] == ["org:acme"]
    assert res.conflicts[0].kind == "forget"
    assert res.conflicts[0].space == "org:acme"


def test_secrets_guard_and_metadata_only_audit_events():
    hub = _make_hub()
    agent = Principal(id="agent:a1", acting_for="user:alice")
    secret_pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA1234567890"
    assert "pem_private_key" in detect_secrets({"body": secret_pem})

    res = validate_staged_push(
        agent,
        [{"space": "team:eng", "body": f"Do not share: {secret_pem}"}],
        [],
        hub,
    )
    assert res.admitted == []
    assert res.receipts[0].outcome == "rejected"
    assert res.receipts[0].reason == "secret_detected"

    serialized_audit = json.dumps([e.to_dict() for e in res.audit_events])
    assert "MIIEpAIBAAKCAQEA" not in serialized_audit
    assert "BEGIN RSA PRIVATE KEY" not in serialized_audit
    assert "pem_private_key" in serialized_audit


def test_dotted_access_key_caught_as_forged_system_field():
    hub = _make_hub()
    agent = Principal(id="agent:a1")
    res = validate_staged_push(
        agent,
        [{"body": "Sneaky write", "access.owner": "user:admin", "relate.ok": True}],
        [],
        hub,
        system_fields_mode="ignore",
    )
    assert "access.owner" in res.receipts[0].ignored
    admitted = res.admitted[0].memory
    assert "access.owner" not in admitted
    assert admitted["relate.ok"] is True


def test_tombstone_rejects_content_fields_and_invalid_reason():
    hub = _make_hub()
    alice = Principal(id="user:alice")
    res = validate_staged_push(
        alice,
        [],
        [
            {
                "origin": HUB_ORIGIN,
                "identifier": "12345678-1234-4123-8123-123456789005",
                "reason": "user_request",
                "body": "leaked content in tombstone",
            }
        ],
        hub,
    )
    assert res.receipts[0].outcome == "rejected"
    assert res.receipts[0].reason == "invalid"

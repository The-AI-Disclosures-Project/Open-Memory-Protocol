"""End-to-end test for the Issue #72 multi-agent promotion & Web UI inspection loop."""

from __future__ import annotations

import json
from pathlib import Path

from relate_hub_identity_gate.checksum import verify_checksum
from relate_hub_identity_gate.gate import (
    execute_scoped_pull,
    promote_memory,
    resolve_pull_context,
    validate_staged_push,
)
from relate_hub_identity_gate.hub_state import HubState
from relate_hub_identity_gate.identity import Principal

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def test_issue_72_end_to_end_multi_agent_promote_loop_and_ui_json():
    fx = json.loads((FIXTURES_DIR / "e2e-multi-agent-loop.json").read_text(encoding="utf-8"))
    hub = HubState.from_dict(fx["hub_setup"])

    agent_1 = Principal.from_dict(fx["actors"]["agent_1"])
    human = Principal.from_dict(fx["actors"]["human_approver"])
    agent_2 = Principal.from_dict(fx["actors"]["agent_2"])
    ts = fx["timestamps"]
    exp = fx["expected"]

    # Step 1: Agent 1 pushes a learning -> Import Gate admits as private in agent:researcher-1
    push_1 = validate_staged_push(
        agent_1,
        [fx["learning_1"]],
        [],
        hub,
        edge_origin=fx["edge_origins"]["agent_1"],
        now=ts["t1_agent1_push"],
    )
    assert push_1.receipts[0].outcome == "created"
    admitted_1 = push_1.admitted[0]
    assert admitted_1.target_space == exp["t1_admitted_space"]
    assert admitted_1.memory["access"]["promotion"]["status"] == exp["t1_promotion_status"]
    assert admitted_1.memory["relate.card_id"] == "learn-001"
    assert verify_checksum(admitted_1.memory) is True

    # JSON serializable for Web UI inspection
    push_1_json = json.loads(push_1.to_json())
    assert push_1_json["receipts"][0]["outcome"] == "created"
    hub.apply_gate_result(push_1)

    # Step 2: Agent 2 pulls BEFORE promotion -> cannot see Agent 1's private learning
    pull_ctx_early = resolve_pull_context(
        agent_2,
        hub,
        edge_origin=fx["edge_origins"]["agent_2"],
        now=ts["t2_agent2_early_pull"],
    )
    assert "agent:researcher-1" not in pull_ctx_early.readable_spaces
    pull_early = execute_scoped_pull(pull_ctx_early, hub, now=ts["t2_agent2_early_pull"])
    assert (
        any(m["identifier"] == fx["learning_1"]["identifier"] for m in pull_early.memories)
        is exp["t2_agent2_sees_learning_1"]
    )

    # PullContext & SelectionManifest serialize cleanly to JSON for Web UI
    assert json.loads(pull_ctx_early.to_json())["selection_manifest"]["zero_delegation"] is True
    assert json.loads(pull_ctx_early.selection_manifest.to_json())["caller"] == agent_2.id

    # Step 3: Agent 1 proposes promotion to team:engineering -> pending_review + open conflict
    propose = promote_memory(
        agent_1,
        fx["learning_1"]["identifier"],
        "team:engineering",
        hub,
        from_space="agent:researcher-1",
        origin=fx["edge_origins"]["agent_1"],
        now=ts["t3_agent1_propose_promote"],
    )
    assert propose.outcome == exp["t3_propose_outcome"]
    assert propose.conflict is not None
    assert propose.conflict.kind == "promotion"
    assert propose.conflict.status == "open"
    assert propose.admitted is None
    assert json.loads(propose.to_json())["outcome"] == "pending_review"
    hub.apply_promotion_result(propose)

    # Step 4: Human (user:alice) approves promotion to team:engineering -> promoted & conflict resolved
    approve = promote_memory(
        human,
        fx["learning_1"]["identifier"],
        "team:engineering",
        hub,
        from_space="agent:researcher-1",
        origin=fx["edge_origins"]["agent_1"],
        now=ts["t4_human_approve_promote"],
    )
    assert approve.outcome == exp["t4_approve_outcome"]
    assert propose.conflict.id in approve.resolved_conflict_ids
    assert approve.admitted is not None
    assert approve.admitted.memory["scope"] == ["team:engineering"]
    assert approve.admitted.memory["access"]["promotion"]["status"] == "promoted"
    assert approve.admitted.memory["access"]["promotion"]["by"] == human.id
    assert any(
        p["id"] == human.id and p["contribution"] == "approved"
        for p in approve.admitted.memory["provenance"]
    )
    assert json.loads(approve.to_json())["outcome"] == "promoted"
    hub.apply_promotion_result(approve)

    assert (hub.conflicts[propose.conflict.id].status == "resolved") is exp["t4_conflict_resolved"]

    # Step 5: Agent 2 pulls AFTER promotion -> sees promoted learning from team:engineering
    pull_ctx_after = resolve_pull_context(
        agent_2,
        hub,
        edge_origin=fx["edge_origins"]["agent_2"],
        now=ts["t5_agent2_pull_after_promote"],
    )
    pull_after = execute_scoped_pull(pull_ctx_after, hub, now=ts["t5_agent2_pull_after_promote"])
    pulled_ids = [m["identifier"] for m in pull_after.memories]
    assert (fx["learning_1"]["identifier"] in pulled_ids) is exp["t5_agent2_sees_learning_1"]
    assert json.loads(pull_after.to_json())["memories"][0]["scope"] == ["team:engineering"]

    # Step 6: Agent 2 builds on the promoted learning:
    # - Private derived memory in agent:builder-2 -> created
    # - Shared derived memory in team:engineering -> created (within promoted ceiling)
    # - Attempt to widen derived memory to org:acme -> rejected (scope_ceiling_exceeded)
    push_2 = validate_staged_push(
        agent_2,
        [
            fx["learning_2_private"],
            fx["learning_2_team"],
            fx["learning_2_org_violation"],
        ],
        [],
        hub,
        selection_manifest=pull_ctx_after.selection_manifest,
        edge_origin=fx["edge_origins"]["agent_2"],
        now=ts["t6_agent2_build_push"],
    )
    assert [r.outcome for r in push_2.receipts] == exp["t6_outcomes"]
    assert push_2.receipts[2].reason == exp["t6_org_rejection_reason"]
    assert push_2.receipts[2].details["limiting_space"] == exp["t6_org_limiting_space"]
    hub.apply_gate_result(push_2)

    # Step 7: Web UI inspects the entire loop via JSON-serializable hub snapshot (no plaintext bodies!)
    ui_snapshot_str = hub.snapshot_for_ui_json(indent=2)
    ui_snapshot = json.loads(ui_snapshot_str)
    assert ui_snapshot["hub_origin"] == fx["hub_setup"]["hub_origin"]
    assert len(ui_snapshot["spaces"]["team:engineering"]["memories"]) == 2
    assert ui_snapshot["conflicts"][0]["status"] == "resolved"
    assert len(ui_snapshot["audit_log"]) >= 5
    # Verify zero plaintext body leakage in Web UI metadata snapshot / audit log
    assert "420ms to 38ms" not in ui_snapshot_str
    assert "readiness script" not in ui_snapshot_str

"""End-to-end tests executing all 8 OMP sprint scenario fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from relate_hub_identity_gate.checksum import verify_checksum
from relate_hub_identity_gate.gate import (
    execute_scoped_pull,
    resolve_pull_context,
    validate_staged_push,
)
from relate_hub_identity_gate.hub_state import HubState
from relate_hub_identity_gate.identity import Principal

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_fixture(filename: str) -> dict:
    return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))


def test_scenario_01_scoped_pull():
    fx = _load_fixture("01-scoped-pull.json")
    hub = HubState.from_dict(fx["hub_setup"])
    caller = Principal.from_dict(fx["caller"])

    ctx = resolve_pull_context(
        caller,
        hub,
        requested_spaces=fx["requested_spaces"],
        ttl_seconds=fx["ttl_seconds"],
        now=fx["now"],
    )
    exp = fx["expected"]

    assert list(ctx.readable_spaces) == exp["readable_spaces"]
    for forbidden_space in exp["excluded_spaces"]:
        assert forbidden_space not in ctx.readable_spaces
        assert forbidden_space not in ctx.pull_params["readable_spaces"]

    assert ctx.selection_manifest.acl_versions == exp["acl_versions"]
    assert ctx.selection_manifest.zero_delegation is exp["zero_delegation"]

    pull = execute_scoped_pull(ctx, hub, now=fx["now"])
    returned_ids = sorted(m["identifier"] for m in pull.memories)
    assert returned_ids == sorted(exp["returned_identifiers"])
    for leaked in exp["leaked_identifiers"]:
        assert leaked not in returned_ids

    # Unreadable evidence on team:platform memory must be marked dangling without ref
    team_mem = next(m for m in pull.memories if m["identifier"] == exp["dangling_evidence_on"])
    assert team_mem["evidence"] == [{"relation": "derived_from", "dangling": True}]
    assert all("ref" not in ev for ev in team_mem["evidence"])


def test_scenario_02_narrow_write_back():
    fx = _load_fixture("02-narrow-write-back.json")
    hub = HubState.from_dict(fx["hub_setup"])
    caller = Principal.from_dict(fx["caller"])

    result = validate_staged_push(
        caller,
        fx["staged_memories"],
        fx["staged_tombstones"],
        hub,
        edge_origin=fx["edge_origin"],
        now=fx["now"],
    )
    exp = fx["expected"]

    assert [r.outcome for r in result.receipts] == exp["outcomes"]
    assert [a.target_space for a in result.admitted] == exp["admitted_spaces"]
    assert [a.memory["access"]["promotion"]["status"] for a in result.admitted] == exp[
        "promotion_statuses"
    ]

    imported_mem = next(
        a.memory for a in result.admitted if a.memory["identifier"] == exp["imported_preserved_on"]
    )
    assert imported_mem["scope"] == ["agent:codex-1"]
    assert imported_mem["access"]["imported"]["scope"] == exp["imported_source_scope"]
    assert verify_checksum(imported_mem) is True

    pending_receipt = result.receipts[2]
    assert pending_receipt.outcome == "pending_review"
    assert pending_receipt.target_space == exp["pending_review_target_space"]
    # Never silently downgraded into agent:codex-1
    assert all(
        a.memory["identifier"] != fx["staged_memories"][2]["identifier"] for a in result.admitted
    )


def test_scenario_03_scope_ceiling():
    fx = _load_fixture("03-scope-ceiling.json")
    hub = HubState.from_dict(fx["hub_setup"])
    caller = Principal.from_dict(fx["caller"])

    result = validate_staged_push(
        caller,
        fx["staged_memories"],
        fx["staged_tombstones"],
        hub,
        now=fx["now"],
    )
    exp = fx["expected"]

    assert [r.outcome for r in result.receipts] == exp["outcomes"]
    assert [r.reason for r in result.receipts] == exp["reasons"]
    assert result.receipts[0].details["limiting_space"] == exp["limiting_spaces"][0]
    assert result.receipts[1].details["limiting_space"] == exp["limiting_spaces"][1]
    assert [a.memory["identifier"] for a in result.admitted] == exp["admitted_identifiers"]


def test_scenario_04_forget_while_offline():
    fx = _load_fixture("04-forget-while-offline.json")
    hub = HubState.from_dict(fx["hub_setup"])

    # Step 1: Online owner forgets M1 while edge is offline
    forget_caller = Principal.from_dict(fx["offline_forget"]["caller"])
    forget_res = validate_staged_push(
        forget_caller,
        [],
        [fx["offline_forget"]["tombstone"]],
        hub,
        now=fx["offline_forget"]["at"],
    )
    assert forget_res.receipts[0].outcome == "forgotten"
    hub.apply_gate_result(forget_res)

    # Step 2: Offline edge pushes stale edit to M1 + same-batch tombstone & edit for M2
    edge_caller = Principal.from_dict(fx["edge_caller"])
    push_res = validate_staged_push(
        edge_caller,
        fx["edge_push"]["staged_memories"],
        fx["edge_push"]["staged_tombstones"],
        hub,
        now=fx["edge_push"]["at"],
    )
    exp = fx["expected"]

    tomb_receipts = [r for r in push_res.receipts if r.kind == "tombstone"]
    mem_receipts = [r for r in push_res.receipts if r.kind == "memory"]
    assert [r.outcome for r in tomb_receipts] == exp["tombstone_outcomes"]
    assert [r.outcome for r in mem_receipts] == exp["memory_outcomes"]
    assert [r.reason for r in mem_receipts] == exp["memory_reasons"]
    assert push_res.admitted == []

    hub.apply_gate_result(push_res)

    # Step 3: Next pull omits forgotten memories and delivers tombstones so edge drops local copy
    ctx = resolve_pull_context(edge_caller, hub, now=fx["edge_push"]["at"])
    pull = execute_scoped_pull(ctx, hub, now=fx["edge_push"]["at"])
    assert [m["identifier"] for m in pull.memories] == exp["next_pull_memory_identifiers"]
    assert sorted(t["identifier"] for t in pull.tombstones) == sorted(
        exp["next_pull_tombstone_identifiers"]
    )


def test_scenario_05_forged_fields():
    fx = _load_fixture("05-forged-fields.json")
    hub = HubState.from_dict(fx["hub_setup"])
    caller = Principal.from_dict(fx["caller"])
    exp = fx["expected"]

    # Mode 1: ignore mode strips forged system fields and records them in receipt.ignored
    res_ignore = validate_staged_push(
        caller,
        [fx["forged_memory"]],
        [],
        hub,
        edge_origin=fx["edge_origin"],
        system_fields_mode="ignore",
        now=fx["now"],
    )
    receipt = res_ignore.receipts[0]
    assert receipt.outcome == exp["ignore_mode"]["outcome"]
    assert receipt.target_space == exp["ignore_mode"]["target_space"]
    for forged_key in exp["ignore_mode"]["ignored_must_contain"]:
        assert forged_key in receipt.ignored

    admitted = res_ignore.admitted[0].memory
    assert admitted["scope"] == [exp["ignore_mode"]["target_space"]]
    assert admitted["access"]["promotion"]["status"] == exp["ignore_mode"]["promotion_status"]
    assert admitted["origin"] == exp["ignore_mode"]["admitted_origin"]
    assert admitted["checksum"] != fx["forged_memory"]["checksum"]
    assert verify_checksum(admitted) is True
    assert "consent" not in admitted
    assert admitted["provenance"] == [
        {"id": caller.id, "kind": "agent", "contribution": "authored", "at": fx["now"]}
    ]

    # Mode 2: reject mode refuses forged payload outright
    res_reject = validate_staged_push(
        caller,
        [fx["forged_memory"]],
        [],
        hub,
        edge_origin=fx["edge_origin"],
        system_fields_mode="reject",
        now=fx["now"],
    )
    assert res_reject.admitted == []
    assert res_reject.receipts[0].outcome == exp["reject_mode"]["outcome"]
    assert res_reject.receipts[0].reason == exp["reject_mode"]["reason"]

    # Secrets guard on shared space + metadata-only audit event
    res_secret = validate_staged_push(
        caller,
        [fx["secret_memory"]],
        [],
        hub,
        now=fx["now"],
    )
    assert res_secret.admitted == []
    assert res_secret.receipts[0].outcome == exp["secret_guard"]["outcome"]
    assert res_secret.receipts[0].reason == exp["secret_guard"]["reason"]
    assert res_secret.receipts[0].details["matched_rules"] == exp["secret_guard"]["matched_rules"]

    audit_blob = json.dumps([e.to_dict() for e in res_secret.audit_events])
    for secret_str in exp["secret_guard"]["forbidden_audit_substrings"]:
        assert secret_str not in audit_blob


def test_scenario_06_concurrent_revision():
    fx = _load_fixture("06-concurrent-revision.json")
    hub = HubState.from_dict(fx["hub_setup"])

    for step in fx["steps"]:
        caller = Principal.from_dict(step["caller"])
        res = validate_staged_push(
            caller,
            step["staged_memories"],
            [],
            hub,
            now=step["at"],
        )
        receipt = res.receipts[0]
        assert receipt.outcome == step["expected_outcome"], step["name"]
        if "expected_heads" in step:
            assert list(receipt.heads) == step["expected_heads"], step["name"]
        if "expected_conflict_kind" in step:
            assert receipt.conflict is not None
            assert res.conflicts[0].kind == step["expected_conflict_kind"]
            assert list(res.conflicts[0].heads) == step["expected_heads"]
        hub.apply_gate_result(res)


def test_scenario_07_demote_while_offline_reproduces_r2_gap():
    fx = _load_fixture("07-demote-while-offline.json")
    hub = HubState.from_dict(fx["hub_setup"])
    edge_caller = Principal.from_dict(fx["edge_caller"])
    owner_caller = Principal.from_dict(fx["owner_caller"])
    exp = fx["expected"]

    # T1: Edge pulls before demote
    ctx_before = resolve_pull_context(edge_caller, hub, now=fx["pull_before_demote_at"])
    pull_before = execute_scoped_pull(ctx_before, hub, now=fx["pull_before_demote_at"])
    assert [m["identifier"] for m in pull_before.memories] == exp["before_demote_edge_sees"]
    assert ctx_before.selection_manifest.acl_versions["team:platform"] == exp[
        "before_demote_acl_version"
    ]

    # T2: Owner demotes memory out of team:platform while edge is offline (NO tombstone created!)
    dem = fx["demote"]
    hub.demote(
        dem["identifier"],
        from_space=dem["from_space"],
        by=dem["by"],
        at=dem["at"],
        reason=dem["reason"],
    )

    # T3a: Reproduce R-2 gap — tombstone-only sync carries 0 tombstones and 0 withdrawals!
    ctx_after = resolve_pull_context(edge_caller, hub, now=fx["pull_after_demote_at"])
    tombstone_only_pull = execute_scoped_pull(
        ctx_after, hub, include_withdrawals=False, now=fx["pull_after_demote_at"]
    )
    assert len(tombstone_only_pull.tombstones) == exp["r2_gap_tombstone_only_pull"]["tombstone_count"]
    assert len(tombstone_only_pull.withdrawals) == exp["r2_gap_tombstone_only_pull"]["withdrawal_count"]
    assert [m["identifier"] for m in tombstone_only_pull.memories] == exp[
        "r2_gap_tombstone_only_pull"
    ]["memory_identifiers"]

    # T3b: Hub gate blocks stale offline push back into demoted space via Withdrawal record
    stale_push = validate_staged_push(
        edge_caller,
        fx["stale_edge_push"]["staged_memories"],
        [],
        hub,
        selection_manifest=ctx_before.selection_manifest,
        now=fx["stale_edge_push"]["at"],
    )
    assert stale_push.admitted == []
    assert stale_push.receipts[0].outcome == exp["stale_push_outcome"]
    assert stale_push.receipts[0].reason == exp["stale_push_reason"]

    # T3c: Withdrawal-aware pull delivers Withdrawal + bumped ACL version (marking prior manifest stale)
    wd_pull = execute_scoped_pull(
        ctx_after, hub, include_withdrawals=True, now=fx["pull_after_demote_at"]
    )
    assert len(wd_pull.withdrawals) == exp["withdrawal_aware_pull"]["withdrawal_count"]
    assert wd_pull.withdrawals[0]["space"] == exp["withdrawal_aware_pull"]["withdrawn_space"]
    assert ctx_after.selection_manifest.acl_versions["team:platform"] == exp[
        "withdrawal_aware_pull"
    ]["updated_acl_version"]
    assert ctx_before.selection_manifest.stale_spaces(hub.acl_versions()) == exp[
        "withdrawal_aware_pull"
    ]["stale_manifest_spaces"]

    # Owner still reads the memory intact in user:alice (demote erases nothing!)
    owner_ctx = resolve_pull_context(owner_caller, hub, now=fx["pull_after_demote_at"])
    owner_pull = execute_scoped_pull(owner_ctx, hub, now=fx["pull_after_demote_at"])
    assert (
        any(
            m["identifier"] == dem["identifier"] and m["scope"] == ["user:alice"]
            for m in owner_pull.memories
        )
        is exp["owner_still_reads_in_user_alice"]
    )


def test_scenario_08_round_trip():
    fx = _load_fixture("08-round-trip.json")
    hub = HubState.from_dict(fx["hub_setup"])
    caller = Principal.from_dict(fx["caller"])
    ext_mem = fx["external_memory"]
    exp = fx["expected"]

    assert verify_checksum(ext_mem) is True

    # Hop 1: External memory imported into Hub
    push1 = validate_staged_push(caller, [ext_mem], [], hub, now=fx["now"])
    assert push1.receipts[0].outcome == exp["first_push_outcome"]
    admitted = push1.admitted[0].memory
    assert admitted["scope"] == [exp["admitted_space"]]
    assert admitted["access"]["promotion"]["status"] == exp["admitted_promotion_status"]
    assert admitted["checksum"] == exp["checksum_preserved"]
    assert verify_checksum(admitted) is True
    for k, v in exp["extension_fields"].items():
        assert admitted[k] == v

    hub.apply_gate_result(push1)

    # Hop 2: Pulled back out to edge
    ctx = resolve_pull_context(caller, hub, now=fx["now"])
    pulled = execute_scoped_pull(ctx, hub, now=fx["now"])
    pulled_mem = next(m for m in pulled.memories if m["identifier"] == ext_mem["identifier"])
    assert pulled_mem["checksum"] == exp["checksum_preserved"]
    assert verify_checksum(pulled_mem) is True
    for k, v in exp["extension_fields"].items():
        assert pulled_mem[k] == v

    # Hop 3: Re-pushed unchanged -> idempotent skip, no duplicate copy
    push2 = validate_staged_push(caller, [pulled_mem], [], hub, now=fx["now"])
    assert push2.receipts[0].outcome == exp["second_push_outcome"]
    assert push2.admitted == []

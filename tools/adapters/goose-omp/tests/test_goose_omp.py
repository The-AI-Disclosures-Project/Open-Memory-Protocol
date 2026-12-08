from __future__ import annotations

import json
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from goose_omp.cli import import_goose_memories, observe
from goose_omp.store import Store

AGENT = {"id": "agent:test", "kind": "agent"}


def _store(tmp_path: Path) -> Store:
    return Store.open(tmp_path / "store.jsonl")


def test_remember_then_recall_and_lookup(tmp_path):
    store = _store(tmp_path)
    created = store.remember({"body": "Status updates are due Fridays.", "tags": ["team-process"]}, author=AGENT)
    assert created["receipt"] == {"outcome": "created"}
    results = store.recall({"query": "when are status updates due?"})["results"]
    assert [r["memory"]["body"] for r in results] == ["Status updates are due Fridays."]
    assert store.lookup({"identifier": created["identifier"]})["results"][0]["memory"]["rev"] == created["rev"]


def test_system_fields_are_ignored_and_named(tmp_path):
    store = _store(tmp_path)
    response = store.remember({"body": "x" * 20, "scope": ["org:all"], "provenance": [{"id": "user:ceo", "kind": "human"}], "risk": "none"}, author=AGENT)
    assert response["receipt"]["ignored"] == ["provenance", "risk", "scope"]
    memory = store.lookup({"identifier": response["identifier"]})["results"][0]["memory"]
    assert "scope" not in memory and memory["provenance"][0]["id"] == "agent:test"


def test_a_provenance_hint_naming_someone_else_is_dropped(tmp_path):
    store = _store(tmp_path)
    response = store.remember({"body": "The user likes jazz.", "provenance_hint": [{"id": "user:mallory", "contribution": "approved"}]}, author=AGENT, human="user:jordan")
    assert "provenance_hint" in response["receipt"]["ignored"]


def test_revise_updates_and_a_stale_parent_branches(tmp_path):
    store = _store(tmp_path)
    r1 = store.remember({"body": "Sample size is 412."}, author=AGENT)
    identifier = r1["identifier"]
    r2a = store.remember({"body": "Sample size is 398 after exclusions.", "identifier": identifier, "supersedes": [r1["rev"]]}, author=AGENT)
    assert r2a["receipt"]["outcome"] == "updated"
    r2b = store.remember({"body": "Sample size is 412, two sites.", "identifier": identifier, "supersedes": [r1["rev"]]}, author=AGENT)
    assert r2b["receipt"]["outcome"] == "branched" and r2b["receipt"]["conflict"]
    assert {r["memory"]["rev"] for r in store.lookup({"identifier": identifier})["results"]} == {r2a["rev"], r2b["rev"]}
    resolved = store.remember({"body": "Sample size is 398, two sites.", "identifier": identifier, "supersedes": [r2a["rev"], r2b["rev"]]}, author=AGENT)
    assert resolved["receipt"]["outcome"] == "updated"
    assert [r["memory"]["body"] for r in store.lookup({"identifier": identifier})["results"]] == ["Sample size is 398, two sites."]
    assert store.lookup({"identifier": identifier, "rev": r1["rev"]})["results"][0]["memory"]["body"] == "Sample size is 412."


def test_revision_rules_reject_what_they_must(tmp_path):
    store = _store(tmp_path)
    assert store.remember({"body": "abc", "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "supersedes": ["x"]}, author=AGENT)["receipt"]["reason"] == "unknown_identifier"
    created = store.remember({"body": "The office is in Lyon."}, author=AGENT)
    assert store.remember({"body": "abc", "identifier": created["identifier"]}, author=AGENT)["receipt"]["reason"] == "invalid"
    assert store.remember({"body": "abc", "identifier": created["identifier"], "supersedes": ["nope"]}, author=AGENT)["receipt"]["reason"] == "invalid"


def test_idempotency_key_returns_the_first_result(tmp_path):
    store = _store(tmp_path)
    first = store.remember({"body": "The user's dog is Biscuit.", "idempotency_key": "k1"}, author=AGENT)
    again = Store.open(tmp_path / "store.jsonl").remember({"body": "The user's dog is Biscuit.", "idempotency_key": "k1"}, author=AGENT)
    assert again == first
    assert len(Store.open(tmp_path / "store.jsonl").current()) == 1


def test_forget_seals_without_erasing(tmp_path):
    store = _store(tmp_path)
    secret = "The user's old phone number is 555-0100."
    created = store.remember({"body": secret}, author=AGENT)
    assert store.forget({"identifier": created["identifier"], "reason": "user_request"}, by={"id": "user", "kind": "human"})["receipt"]["outcome"] == "forgotten"

    store = _store(tmp_path)
    assert store.recall({"query": "phone number"})["results"] == []
    assert store.lookup({"identifier": created["identifier"]}) == {"error": "not_found"}
    export = store.export()
    assert "555-0100" not in json.dumps(export)
    assert export["tombstones"][0]["identifier"] == created["identifier"]
    assert "555-0100" in (tmp_path / "store.jsonl").read_text(), "sealed, never erased"
    assert store.remember({"body": "new", "identifier": created["identifier"], "supersedes": [created["rev"]]}, author=AGENT)["receipt"]["reason"] == "forgotten"


def test_export_round_trip_and_tombstones_travel(tmp_path):
    source = Store.open(tmp_path / "a.jsonl")
    kept = source.remember({"body": "The user is learning Portuguese."}, author=AGENT)
    gone = source.remember({"body": "The user's locker code is 4417."}, author=AGENT)
    older_copy = source.export()
    source.forget({"identifier": gone["identifier"], "reason": "user_request"}, by={"id": "user", "kind": "human"})

    target = Store.open(tmp_path / "b.jsonl")
    assert [e["outcome"] for e in target.import_export(source.export())] == ["forgotten", "accepted"]
    assert [e["outcome"] for e in target.import_export(older_copy)] == ["unchanged", "omitted"]
    assert target.recall({"query": "locker code"})["results"] == []
    assert target.lookup({"identifier": kept["identifier"], "origin": source.origin})["results"][0]["memory"]["body"] == "The user is learning Portuguese."


def test_observe_keeps_what_the_user_typed_and_skips_noise(tmp_path):
    store = _store(tmp_path)
    for message in ("hi", "/compact", "I prefer short answers, in British English."):
        observe(store, {"event": "UserPromptSubmit", "session_id": "s1", "message": message})
    observe(store, {"event": "UserPromptSubmit", "session_id": "s2", "message": "I prefer short answers, in British English."})
    assert [m["body"] for m in store.current()] == ["I prefer short answers, in British English."]
    assert store.current()[0]["provenance"][0] == {**store.current()[0]["provenance"][0], "id": "user", "kind": "human", "contribution": "authored"}


def test_goose_builtin_memory_imports_without_invented_authors(tmp_path):
    directory = tmp_path / "memory"
    directory.mkdir()
    (directory / "preferences.txt").write_text("# editor style\nUse 2-space indentation.\n\nPrefers dark mode.\n")
    store = _store(tmp_path)
    assert len(import_goose_memories(store, directory, "global")) == 2
    assert import_goose_memories(Store.open(tmp_path / "store.jsonl"), directory, "global") == []
    memories = {m["body"]: m for m in Store.open(tmp_path / "store.jsonl").current()}
    assert memories["Use 2-space indentation."]["tags"] == ["preferences", "editor", "style"]
    assert all(e["kind"] == "system" for m in memories.values() for e in m["provenance"])


async def test_mcp_server_speaks_the_runtime_shapes(tmp_path):
    store_path = tmp_path / "store.jsonl"
    Store.open(store_path).remember({"body": "The user's sister is called Ana."}, author=AGENT)
    params = StdioServerParameters(command=sys.executable, args=["-m", "goose_omp", "--store", str(store_path), "serve"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert "The user's sister is called Ana." in init.instructions
            assert '"forget":"harness-only"' in init.instructions
            assert {t.name for t in (await session.list_tools()).tools} == {"remember", "recall", "lookup"}
            remembered = (await session.call_tool("remember", {"body": "The user's brother is called Rui."})).structuredContent
            assert remembered["receipt"]["outcome"] == "created"
            recalled = (await session.call_tool("recall", {"query": "brother"})).structuredContent["results"]
            assert recalled[0]["memory"] == {"identifier": remembered["identifier"], "body": "The user's brother is called Rui.", "rev": remembered["rev"]}
    observed = Store.open(store_path).lookup({"identifier": remembered["identifier"]})["results"][0]["memory"]
    assert observed["provenance"][0]["kind"] == "agent"

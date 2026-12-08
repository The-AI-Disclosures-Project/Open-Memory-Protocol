# Relate-at-the-Edge Memory Hub — Identity Layer & Import Gate

A Neo4j-agnostic Python prototype implementing the **Identity/ID Layer**, **Import Gate**, and **8 Scenario Fixtures** for the Open Memory Protocol (OMP) coding sprint (*"A memory hub with Relate at the edge"*).

It is designed to plug directly into the hub before `relate pull` and after `relate push` (staging → shared memory) without duplicating Neo4j Cypher queries or `relate` CLI orchestration.

## Architecture & Integration Points

```text
  Authenticated Caller
          │
          ▼
  resolve_pull_context(auth_principal, hub_state)
          │  ──► PullContext(caller, readable_spaces, pull_params, selection_manifest)
          ▼
  relate pull --param ...          (owned by Neo4j / Relate hub adapter)
          │
          ▼
  [ Local Relate edge file — scoped subset, zero_delegation: true ]
          │
          ▼
  relate push  ──► staging area    (owned by Neo4j / Relate hub adapter)
          │
          ▼
  validate_staged_push(auth_principal, staged_memories, staged_tombstones, hub_state)
          │  ──► GateResult(admitted, tombstones_applied, conflicts, receipts, audit_events)
          ▼
  Commit admitted revisions, tombstones, conflicts & audit log to Hub
```

## Package Layout

- [`relate_hub_identity_gate/identity.py`](relate_hub_identity_gate/identity.py):
  - `StoreOrigin` (`store:<uuid>`, distinguishing `hub` vs `edge` origins)
  - `MemoryKey` `(origin, identifier)` and immutable `RevisionKey` `(origin, identifier, rev)` with strict lowercase RFC 9562 UUID validation (never derived from `path`/`title`/`body`)
  - `Principal` (`user:<id>`, `agent:<id>`, optional `acting_for` delegation) and `PrincipalMappingTable` (origin-qualified cross-store mapping; never matches by `display_name` or `email` per `RUNTIME.md 5.2 Rule 2`)
  - `Space` / `SpaceTier` (`agent` → `user` → `team` → `org` narrow-to-wide ladder), `SpaceACL` (`{ ref, version }`), and scope-ceiling helpers
  - `SelectionManifest` (`selection_id`, `hub_origin`, `caller`, `readable_spaces`, `acl_versions`, `pulled_at`, `expires_at`, `zero_delegation: true`)
- [`relate_hub_identity_gate/checksum.py`](relate_hub_identity_gate/checksum.py):
  - RFC 8785 canonical JSON and SHA-256 checksum computation/verification (`SPEC.md 1.2` + `RUNTIME.md 5.2 Rule 5`, verifying across hops via `access.imported`)
  - Preservation of unknown dot-prefixed extension fields (`I-21`) while rejecting dotted `access.*` forgery
- [`relate_hub_identity_gate/hub_state.py`](relate_hub_identity_gate/hub_state.py):
  - Neo4j-agnostic `HubState` reference store (spaces, ACLs, grants, immutable revisions, per-space heads, tombstones, withdrawals, conflicts, metadata-only audit events)
- [`relate_hub_identity_gate/gate.py`](relate_hub_identity_gate/gate.py):
  - `resolve_pull_context(...) -> PullContext` (with `.to_cli_args()` for `relate pull --param`)
  - `execute_scoped_pull(...) -> PullResult` (reference pull projection + dangling evidence redaction)
  - `validate_staged_push(...) -> GateResult` enforcing:
    1. Trust boundary (`RUNTIME.md 1.2`): ignore/reject forged `scope`, `access`, `consent`, `risk`, `origin`, `checksum`; list ignored fields in `receipt.ignored`
    2. Narrow-only write-back (`RUNTIME.md 5.2 Rule 1`): land in caller's private space as `private`; preserve verified origin fields in `access.imported`
    3. Tombstone-first processing & anti-resurrection (`SPEC.md 3.3.4`, `RUNTIME.md 3.4`)
    4. Immutability & concurrent revision detection (`RUNTIME.md 3.2`: idempotent skip vs `branched` + conflict)
    5. Transitive scope ceiling & dangling unreadable evidence (`RUNTIME.md 5.2 Rule 3`)
    6. Promotion gate (`RUNTIME.md 5.3`: `pending_review` without silent downgrade)
    7. Round-trip checksum & dot-prefixed extension integrity (`RUNTIME.md 5.2 Rule 5`, `I-21`)
    8. Shared-space secrets guard (`SPEC.md 4.4`) & metadata-only audit events (no plaintext bodies)
- [`fixtures/`](fixtures/): 8 executable JSON scenario fixtures (`01-scoped-pull.json` through `08-round-trip.json`)
- [`SPEC_FINDINGS.md`](SPEC_FINDINGS.md): Findings on the 4 sprint specification questions

## Quick Usage

```python
from relate_hub_identity_gate import (
    HubState,
    Principal,
    Space,
    SpaceACL,
    resolve_pull_context,
    validate_staged_push,
)

hub = HubState(
    hub_origin="store:11111111-1111-4111-8111-111111111111",
    spaces=[
        Space(name="agent:codex-1", owner="agent:codex-1", acl=SpaceACL(ref="agent:codex-1", version=1)),
        Space(name="team:platform", owner="user:alice", acl=SpaceACL(ref="team:platform", version=1)),
    ],
)
hub.grant("team:platform", "agent:codex-1", ["read"])

caller = Principal(id="agent:codex-1", acting_for="user:alice")

# Before `relate pull`
pull_ctx = resolve_pull_context(caller, hub)
cli_args = pull_ctx.to_cli_args()  # ["--param", "acl_versions=...", ...]

# After `relate push` (staging -> shared memory)
gate_result = validate_staged_push(
    caller,
    staged_memories=[{"body": "Observed flaky integration test on macOS CI."}],
    staged_tombstones=[],
    hub_state=hub,
    selection_manifest=pull_ctx.selection_manifest,
)
```

## Running Tests

Zero runtime dependencies (Python `>= 3.10` standard library only). Run tests with `pytest`:

```bash
cd prototypes/relate-hub-identity-gate
pip install -e '.[dev]'
pytest -v
```

Or with `uv`:

```bash
cd prototypes/relate-hub-identity-gate
uv run --extra dev pytest -v
```

## License

Apache 2.0 (see [LICENSE](../../LICENSE)).

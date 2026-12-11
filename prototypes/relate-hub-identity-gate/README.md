# Relate-at-the-Edge Memory Hub — Identity Layer & Import Gate

A Neo4j-agnostic Python prototype implementing the **Identity/ID Layer**, **Import Gate**, **Promotion Gate**, and **Scenario Fixtures** for the Open Memory Protocol (OMP) coding sprint:

- **Tracking issue:** [Issue #72 — Proof of concept: organization wide memory hub with multiple agents](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/72)
- **Related sprint issues:** [#67](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/67) (OMP Eval/Conformance Suite — shared fixture schema) and [#73](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/73) (agent-to-agent shared memory)

This layer exercises OMP's **scope**, **access-control**, and **agent-identity** rules at the hub boundary — plugging into the Neo4j / `relate` hub before `relate pull`, after `relate push` (staging → shared memory), and during human-approved `promote` — while recording where the current draft falls short for an edge store in [`SPEC_FINDINGS.md`](SPEC_FINDINGS.md).

## End-to-End Multi-Agent Loop (Issue #72)

```text
  Agent 1 (edge) pushes learning
          │
          ▼
  validate_staged_push(...)   ──► GateResult (admitted in agent:researcher-1, status="private")
          │
          ▼
  promote_memory(agent_1, to="team:engineering")
          │                   ──► PromotionResult (outcome="pending_review", open conflict)
          ▼
  Human reviewer approves: promote_memory(user:alice, to="team:engineering")
          │                   ──► PromotionResult (outcome="promoted", conflict resolved)
          ▼
  Agent 2 (edge) calls resolve_pull_context(...) -> relate pull --param ...
          │                   ──► PullContext + SelectionManifest (zero_delegation=true)
          ▼
  Agent 2 sees promoted learning, builds derived learning, pushes back
          │
          ▼
  Web UI inspects loop via .to_json() / hub_state.snapshot_for_ui_json()
  (GateResult, PullContext, SelectionManifest, PromotionResult, metadata-only audit log)
```

## Package Layout

- [`relate_hub_identity_gate/identity.py`](relate_hub_identity_gate/identity.py):
  - `StoreOrigin` (`store:<uuid>`, distinguishing `hub` vs `edge` origins)
  - `MemoryKey` `(origin, identifier)` and immutable `RevisionKey` `(origin, identifier, rev)` with strict lowercase RFC 9562 UUID validation (never derived from `path`/`title`/`body`)
  - `Principal` (`user:<id>`, `agent:<id>`, optional `acting_for` delegation) and `PrincipalMappingTable` (origin-qualified cross-store mapping; never matches by `display_name` or `email` per `RUNTIME.md 5.2 Rule 2`)
  - `Space` / `SpaceTier` (`agent` → `user` → `team` → `org` narrow-to-wide ladder), `SpaceACL` (`{ ref, version }`), and scope-ceiling helpers
  - `SelectionManifest` (`selection_id`, `hub_origin`, `caller`, `readable_spaces`, `acl_versions`, `pulled_at`, `expires_at`, `zero_delegation: true`, `.to_dict()`, `.to_json()`)
- [`relate_hub_identity_gate/checksum.py`](relate_hub_identity_gate/checksum.py):
  - RFC 8785 canonical JSON and SHA-256 checksum computation/verification (`SPEC.md 1.2` + `RUNTIME.md 5.2 Rule 5`, verifying across hops via `access.imported`)
  - Preservation of unknown dot-prefixed extension fields (`I-21`) while rejecting dotted `access.*` forgery
- [`relate_hub_identity_gate/hub_state.py`](relate_hub_identity_gate/hub_state.py):
  - Neo4j-agnostic `HubState` reference store (spaces, ACLs, grants, immutable revisions, per-space heads, tombstones, withdrawals, conflicts, metadata-only audit log)
  - `snapshot_for_ui()` / `snapshot_for_ui_json()` for metadata-only Web UI inspection of spaces, ACL versions, heads, conflicts, and audit timeline (never exposing plaintext bodies)
- [`relate_hub_identity_gate/gate.py`](relate_hub_identity_gate/gate.py):
  - `resolve_pull_context(...) -> PullContext` (with `.to_cli_args()` for `relate pull --param` and `.to_json()` for UI display)
  - `execute_scoped_pull(...) -> PullResult` (reference pull projection + dangling evidence redaction + `.to_json()`)
  - `validate_staged_push(...) -> GateResult` (with `.to_json()`) enforcing:
    1. Trust boundary (`RUNTIME.md 1.2`): ignore/reject forged `scope`, `access`, `consent`, `risk`, `origin`, `checksum`; list ignored fields in `receipt.ignored`
    2. Narrow-only write-back (`RUNTIME.md 5.2 Rule 1`): land in caller's private space as `private`; preserve verified origin fields in `access.imported`
    3. Tombstone-first processing & anti-resurrection (`SPEC.md 3.3.4`, `RUNTIME.md 3.4`)
    4. Immutability & concurrent revision detection (`RUNTIME.md 3.2`: idempotent skip vs `branched` + conflict)
    5. Transitive scope ceiling & dangling unreadable evidence (`RUNTIME.md 5.2 Rule 3`)
    6. Promotion gate (`RUNTIME.md 5.3`: `pending_review` without silent downgrade)
    7. Round-trip checksum & dot-prefixed extension integrity (`RUNTIME.md 5.2 Rule 5`, `I-21`)
    8. Shared-space secrets guard (`SPEC.md 4.4`) & metadata-only audit events (no plaintext bodies)
  - `promote_memory(...) -> PromotionResult` (with `.to_json()`): human/policy-gated promotion up the ladder (`pending_review` vs `promoted`/`branched`), closing matching open `promotion` conflicts and preserving scope-ceiling and secrets guards
- [`fixtures/`](fixtures/):
  - 8 core scenario fixtures (`01-scoped-pull.json` through `08-round-trip.json`)
  - [`e2e-multi-agent-loop.json`](fixtures/e2e-multi-agent-loop.json) covering the full Issue #72 / #73 multi-agent promote & Web UI inspection loop
  - Uniform `scenario` / `title` / `spec_refs` / `related_issues` headers for compatibility with [#67](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/67) (OMP Eval/Conformance Suite)
- [`SPEC_FINDINGS.md`](SPEC_FINDINGS.md): Findings on where OMP's scope, access-control, and agent-identity rules fall short for an edge store

## Quick Usage

```python
from relate_hub_identity_gate import (
    HubState,
    Principal,
    Space,
    SpaceACL,
    promote_memory,
    resolve_pull_context,
    validate_staged_push,
)

hub = HubState(
    hub_origin="store:11111111-1111-4111-8111-111111111111",
    spaces=[
        Space(name="agent:researcher-1", owner="agent:researcher-1", acl=SpaceACL(ref="agent:researcher-1", version=1)),
        Space(name="agent:builder-2", owner="agent:builder-2", acl=SpaceACL(ref="agent:builder-2", version=1)),
        Space(name="team:engineering", owner="user:alice", acl=SpaceACL(ref="team:engineering", version=1)),
    ],
)
hub.grant("agent:researcher-1", "user:alice", ["read"])
hub.grant("team:engineering", "agent:researcher-1", ["read"])
hub.grant("team:engineering", "agent:builder-2", ["read", "write"])

agent_1 = Principal(id="agent:researcher-1", acting_for="user:alice")
human = Principal(id="user:alice")
agent_2 = Principal(id="agent:builder-2", acting_for="user:bob")

# 1. Agent 1 pushes learning -> lands privately
gate_res = validate_staged_push(agent_1, [{"body": "Warm Neo4j index at boot."}], [], hub)
hub.apply_gate_result(gate_res)
learning_id = gate_res.admitted[0].memory["identifier"]

# 2. Human approves promotion to team:engineering
promo_res = promote_memory(human, learning_id, "team:engineering", hub)
hub.apply_promotion_result(promo_res)

# 3. Agent 2 pulls scoped context (ready for `relate pull --param`)
pull_ctx = resolve_pull_context(agent_2, hub)
cli_args = pull_ctx.to_cli_args()

# 4. Web UI inspects any step as clean JSON
print(gate_res.to_json(indent=2))
print(promo_res.to_json(indent=2))
print(pull_ctx.to_json(indent=2))
print(hub.snapshot_for_ui_json(indent=2))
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

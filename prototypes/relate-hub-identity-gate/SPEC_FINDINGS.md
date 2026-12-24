# Sprint Spec Findings — Relate-at-the-Edge Memory Hub

Engineering findings from implementing the OMP Identity/ID Layer, Import Gate, Promotion Gate, and Scenario Fixtures (`fixtures/01-scoped-pull.json`–`08-round-trip.json` plus `fixtures/e2e-multi-agent-loop.json`) for:

- **Tracking issue:** [Issue #72 — Proof of concept: organization wide memory hub with multiple agents](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/72)
- **Related sprint issues:** [#67](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/67) (OMP Eval/Conformance Suite) and [#73](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/73) (agent-to-agent shared memory)

Evaluated against [`SPEC.md`](../../SPEC.md) (v0.6.1) and [`RUNTIME.md`](../../RUNTIME.md) (v0.1 proposal), specifically exercising OMP's **scope**, **access-control**, and **agent-identity** rules and documenting where they currently fall short for a local edge store (such as a pulled Relate file).

---

## Summary of Edge-Store Gaps by Spec Axis

| Spec axis | What worked well | Where current drafts fall short for an edge store |
|---|---|---|
| **Agent identity** (`SPEC 4.1`, `RUNTIME 3.3`, `5.2 Rule 2`) | Origin-qualified `(origin, principal)` mapping and `acting_for` separation prevent name/email spoofing and confused-deputy privilege inheritance. | No distinction between a full sync peer and a non-delegable edge working copy; `acting_for` delegation semantics (provenance-only vs permission inheritance) are implicit rather than normative. |
| **Scope & ceiling** (`RUNTIME 5.1`, `5.2 Rule 3`, `5.3`) | `agent → user → team → org` ladder plus narrow-only write-back (`access.imported`) cleanly contain untrusted edge pushes. | Single-hop wording misses transitive chains, lateral same-tier leakage (`user:a → user:b`), forgotten narrow inputs, and how human `promote` lifts an input's ceiling for downstream agents (#73). |
| **Access control & lifecycle** (`SPEC 3.3.4`, `4.1`, `RUNTIME 5.2 Rule 4`, `R-2`) | Tombstone-first anti-resurrection and `RUNTIME 1.2` system-field stripping hold cleanly across offline cycles. | `SPEC 4.1`'s `selection: "selection"` omits caller/space/ACL-version bindings, and `R-2` leaves offline `demote` withdrawals off the sync wire so edge caches cannot evict demoted memories. |

---

## 1. Peer Store vs. Scoped Cache (Agent Identity & Store Role)

**Question:** Should a local Relate edge file be modeled as a full OMP peer store or as a scoped, expiring cache?

**Finding:** Neither extreme alone fits a multi-agent organization hub (#72, #73); a **hybrid split by ownership** closes the edge-store gap without weakening access control:

- **For pulled hub memories → scoped, expiring cache (`zero_delegation: true`).** A pulled Relate file holds a filtered subset authorized for one caller (`agent:<id>`) at one point in time. Treating it as an authoritative peer would let a stale or copied edge file re-assert old ACLs, silently re-introduce demoted memories, or delegate another principal's grants. Binding every pull to a `SelectionManifest` with `zero_delegation: true` makes explicit that possessing the file confers zero authority to widen access or impersonate another principal on push-back.
- **For newly authored local memories → distinct edge origin (`store:<uuid>`, `role="edge"`).** Assigning the edge its own `store:<uuid>` preserves `SPEC.md 4.1` global key uniqueness `(origin, identifier)` and enables `RUNTIME.md 5.2 Rule 5` cross-hop checksum verification (`access.imported`) when edge-authored learnings enter the hub.
- **Agent delegation (`acting_for`):** Our prototype treats `acting_for: user:<id>` as a **provenance accountability link only**, never an implicit permission grant (`zero_delegation`). Without stating this normatively in `RUNTIME.md`, an implementation that checks `acting_for`'s grants on `relate pull` silently leaks the human's private `user:*` space to every edge agent acting for them.

**Spec recommendation:** Explicitly distinguish an **edge working copy** (scoped subset + `zero_delegation` + narrow-only push-back) from a **full sync peer** (`RUNTIME.md 6.3`), and state normatively that `acting_for` does not confer implicit `read`/`write`/`forget` grants.

---

## 2. Selection Manifest (Access-Control Boundary on Pull)

**Question:** Is `SPEC.md 4.1`'s `selection: "selection"` flag enough to describe what a pulled Relate file contains?

**Finding:** No. In a multi-space hub, `selection: "selection"` only warns receivers that absence does not imply deletion; it does not record *which* spaces, *which* ACL versions, or *which* caller authorized the slice. Implementing `SelectionManifest`:

```json
{
  "selection_id": "<uuid>",
  "hub_origin": "store:<uuid>",
  "caller": "agent:codex-1",
  "readable_spaces": ["agent:codex-1", "team:platform", "user:alice"],
  "acl_versions": {"agent:codex-1": 1, "team:platform": 5, "user:alice": 2},
  "pulled_at": "2026-12-08T10:00:00Z",
  "expires_at": "2026-12-08T11:00:00Z",
  "zero_delegation": true
}
```

unlocks three concrete hub guarantees (and gives Web UIs in #72 a clean JSON object to inspect every pull):
1. **Zero-delegation push binding:** `validate_staged_push` rejects any push whose `selection_manifest.caller != auth_principal.id`.
2. **Stale-ACL detection:** Comparing `manifest.acl_versions` against current hub `SpaceACL.version` immediately flags spaces affected by a `revoke` or `demote` (`manifest.stale_spaces(...)`).
3. **Bounded offline exposure:** `expires_at` gives the edge harness a clear re-pull boundary without conflating cache expiry with memory truth (`valid_until`).

**Spec recommendation (`R-4`):** Standardize `SelectionManifest` as an optional companion block in the export manifest (`SPEC.md 4.1`) so runtime pulls, batched sync (`RUNTIME.md R-4`), and conformance tests (#67) share one contract.

---

## 3. Transitive Scope Ceiling, Human Promotion & Forgotten Inputs (Scope Rules)

**Question:** How should `RUNTIME.md 5.2 Rule 3` ("A derived memory goes no wider than its narrowest input") behave across multi-hop derivations, human promotion (#72/#73), and forgotten inputs?

**Finding:** Exercising both Scenario 3 (`03-scope-ceiling.json`) and the Issue #72 multi-agent promote loop (`e2e-multi-agent-loop.json`) surfaced four edge cases that the current spec text leaves underspecified:

1. **Single-hop checks are bypassable.** If `M_private` (`user:alice`) derives `M_mid` (`agent:codex-1`), and `M_mid` derives `M_out` targeting `org:acme`, inspecting only direct links misses upstream constraints. Our gate walks `links` (`derived_from`, `supported_by`, `type == "memory"`) and `evidence` **transitively** and blocks both ladder widening (`user:alice → org:acme`) and lateral same-tier leakage (`user:alice → user:bob`, `team:alpha → team:beta`).
2. **Human promotion must lift an input's authorized ceiling for downstream agents (#72/#73).** When Agent 1's learning lands in `agent:researcher-1` (`private`) and a human approves `promote` to `team:engineering`, the memory is served in both `agent:researcher-1` and `team:engineering`. If the scope ceiling naively took the narrowest space where the memory *ever* lived (`agent:researcher-1`), Agent 2 would be blocked from publishing a derived learning in `team:engineering`! Instead, a target space `T` satisfies an input `I` iff `T` is narrower than or equal to *at least one space currently authorized to serve `I`* (`team:engineering`), while still blocking widening beyond it (`org:acme`) or lateral spillover (`team:other`).
3. **Forgotten inputs create a ceiling-lift hazard.** When `M_private` in `user:alice` is forgotten (`SPEC.md 3.3.4`), its content is erased. If the hub also discards *which space* `M_private` lived in, a later derived push could bypass the scope ceiling because the input is unresolvable. Retaining a **metadata-only ceiling record** (`(origin, identifier) -> narrowest_space`, zero body/title/content) alongside the tombstone preserves anti-widening without violating erasure.
4. **Unreadable evidence redaction:** References to unreadable or forgotten internal memory UUIDs are redacted to `{"relation": "derived_from", "dangling": true}` with `ref` stripped (`RUNTIME.md 5.2 Rule 3`), preventing existence or identifier probing.

**Spec recommendation:** Update `RUNTIME.md 5.2 Rule 3` to specify: (a) transitive evaluation across derivation chains, (b) lateral same-tier non-containment, (c) human-promoted ceiling semantics for multi-agent workflows (#73), and (d) optional metadata-only ceiling retention on forgotten inputs.

---

## 4. Offline Demote & the `R-2` Withdrawal Gap (Access-Control Lifecycle)

**Question:** What happens when a memory is demoted from a shared space while an edge agent is offline?

**Finding (reproduced in `fixtures/07-demote-while-offline.json`):**
`RUNTIME.md 5.2 Rule 4` specifies a space-scoped withdrawal record (`{ withdrawal: true, origin, identifier, space, at, by }`), while `RUNTIME.md Part 8 (R-2)` notes that the sync binding currently transmits only forget tombstones. Scenario 7 reproduces both sides of this gap:

1. **Why tombstones and `valid_until` cannot substitute for withdrawals:** Demoting `M` out of `team:platform` leaves `M` valid and intact in `user:alice` — so no tombstone can be emitted (`forget` would erase it everywhere) and `valid_until` would falsely claim the fact stopped being true globally.
2. **The reproduced `R-2` pull gap:** Under a tombstone-only sync pull (`include_withdrawals=False`), the edge receives `tombstones: []` and `M` is simply absent from `memories`. Because `SPEC.md 4.1` mandates that *"Absence from a `selection` export MUST NOT be read as deletion"*, a tombstone-only edge has **no signal** to evict its cached `team:platform` copy of `M`.
3. **Hub-side defense and recommended spec closure:**
   - **On push:** `validate_staged_push` checks `hub_state.withdrawals` for `(origin, identifier, target_space)` and rejects stale re-entry into `team:platform` with `outcome="rejected"`, `reason="withdrawn"` + a `withdrawal` conflict record.
   - **On pull:** Delivering first-class `withdrawals` alongside `tombstones` AND bumping `SpaceACL.version` (detected by `SelectionManifest.stale_spaces(...)`) gives the edge an unambiguous, non-destructive signal to drop its `team:platform` copy while leaving `user:alice` untouched.

**Recommendation for `R-2`:** Add `withdrawals` as a first-class optional list alongside `tombstones` in the sync wire and export manifest whenever the shared-memory profile is active. Leaving cross-store demotion to `forget` breaks the core guarantee of `demote` ("nothing is erased").

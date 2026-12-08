# Sprint Spec Findings — Relate-at-the-Edge Memory Hub

Concise engineering findings from implementing the OMP Identity/ID Layer, Import Gate, and 8 Scenario Fixtures (`fixtures/01-scoped-pull.json`–`08-round-trip.json`) against [`SPEC.md`](../../SPEC.md) (v0.6.1) and [`RUNTIME.md`](../../RUNTIME.md) (v0.1 proposal).

---

## 1. Peer Store vs. Scoped Cache

**Question:** Should a local Relate edge file be modeled as a full OMP peer store or as a scoped, expiring cache?

**Finding:** Neither extreme alone fits the edge-agent workflow; a **hybrid split by ownership** works cleanly without weakening access control:

- **For pulled hub memories → scoped, expiring cache (`zero_delegation: true`).** The local Relate file holds a filtered subset authorized for one caller at one point in time. Treating it as an authoritative peer would let a stale or copied edge file re-assert old ACLs, silently re-introduce demoted memories, or delegate another principal's grants. Binding every pull to a `SelectionManifest` with `zero_delegation: true` makes explicit that possessing the file confers zero authority to widen access or impersonate another principal on push-back.
- **For newly authored local memories → distinct edge origin (`store:<uuid>`, `role="edge"`).** Assigning the Relate edge its own `store:<uuid>` preserves `SPEC.md 4.1` global key uniqueness `(origin, identifier)` and enables `RUNTIME.md 5.2 Rule 5` cross-hop checksum verification (`access.imported`) when edge-authored memories enter the hub.

**Spec implication:** OMP should explicitly distinguish an **edge working copy** (scoped subset + `zero_delegation` + narrow-only push-back) from a **full sync peer** (`RUNTIME.md 6.3`).

---

## 2. Selection Manifest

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

unlocks three concrete hub guarantees:
1. **Zero-delegation push binding:** `validate_staged_push` rejects any push whose `selection_manifest.caller != auth_principal.id`.
2. **Stale-ACL detection:** Comparing `manifest.acl_versions` against current hub `SpaceACL.version` immediately flags spaces affected by a `revoke` or `demote` (`manifest.stale_spaces(...)`).
3. **Bounded offline exposure:** `expires_at` gives the edge harness a clear re-pull boundary without conflating cache expiry with memory truth (`valid_until`).

**Open spec question (`R-4`):** Standardizing `SelectionManifest` as an optional companion block in the export manifest (`SPEC.md 4.1`) would let both runtime pulls and batched sync (`RUNTIME.md R-4`) share one contract.

---

## 3. Transitive Scope Ceiling & Forgotten Inputs

**Question:** How should `RUNTIME.md 5.2 Rule 3` ("A derived memory goes no wider than its narrowest input") behave across multi-hop derivations and after an input is forgotten?

**Finding:**
- **Single-hop checks are bypassable.** If `M_private` (`user:alice`) derives `M_mid` (`agent:codex-1`), and `M_mid` derives `M_out` targeting `org:acme`, inspecting only direct links on `M_out` misses `M_private` (or would misreport the lineage if `M_mid` were later moved). Our gate walks `links` (`derived_from`, `supported_by`, `type == "memory"`) and `evidence` **transitively** (Scenario 3) and rejects both ladder widening (`user:alice` → `org:acme`) and lateral same-tier leakage (`user:alice` → `user:bob`, `team:alpha` → `team:beta`).
- **Forgotten inputs create a subtle ceiling-lift hazard.** When `M_private` in `user:alice` is forgotten (`SPEC.md 3.3.4`), its content is erased and references to it become `dangling: true` without `ref`. If the hub also discards *which space* `M_private` belonged to, a later push derived from `M_private` could bypass the scope ceiling because the input is no longer resolvable. Retaining a **metadata-only ceiling record** (`(origin, identifier) -> narrowest_space`, with zero body/title/content) alongside the tombstone preserves anti-widening without violating erasure.
- **Unreadable evidence redaction:** On both admission and pull, references to unreadable or forgotten internal memory UUIDs are redacted to `{"relation": "derived_from", "dangling": true}` with `ref` stripped (`RUNTIME.md 5.2 Rule 3`), preventing existence or identifier probing.

**Spec implication:** `RUNTIME.md 5.2 Rule 3` should explicitly state that scope ceiling is **transitive** and clarify whether a tombstone or hub metadata table MAY retain a content-free narrowest-space ceiling for forgotten inputs.

---

## 4. Offline Demote & the `R-2` Withdrawal Gap

**Question:** What happens when a memory is demoted from a shared space while an edge agent is offline?

**Finding (reproduced in `fixtures/07-demote-while-offline.json`):**
`RUNTIME.md 5.2 Rule 4` specifies a space-scoped withdrawal record (`{ withdrawal: true, origin, identifier, space, at, by }`), while `RUNTIME.md Part 8 (R-2)` notes that the sync binding currently transmits only forget tombstones. Scenario 7 reproduces both sides of this gap:

1. **Why tombstones and `valid_until` cannot substitute for withdrawals:** Demoting `M` out of `team:platform` leaves `M` valid and intact in `user:alice` — so no tombstone can be emitted (`forget` would erase it everywhere) and `valid_until` would falsely claim the fact stopped being true globally.
2. **The reproduced `R-2` pull gap:** Under a tombstone-only sync pull (`include_withdrawals=False`), the edge receives `tombstones: []` and `M` is simply absent from `memories`. Because `SPEC.md 4.1` mandates that *"Absence from a `selection` export MUST NOT be read as deletion"*, a tombstone-only edge has **no signal** to evict its cached `team:platform` copy of `M`.
3. **Our hub-side defense and recommended spec closure:**
   - **On push:** `validate_staged_push` checks `hub_state.withdrawals` for `(origin, identifier, target_space)` and rejects stale re-entry into `team:platform` with `outcome="rejected"`, `reason="withdrawn"` + a `withdrawal` conflict record.
   - **On pull:** Delivering first-class `withdrawals` alongside `tombstones` AND bumping `SpaceACL.version` (visible via `SelectionManifest.stale_spaces(...)`) gives the edge an unambiguous, non-destructive signal to drop its `team:platform` copy while leaving `user:alice` untouched.

**Recommendation for `R-2`:** Add `withdrawals` as a first-class optional list alongside `tombstones` in the sync wire and export manifest whenever the shared-memory profile is active. Leaving cross-store demotion to `forget` breaks the core guarantee of `demote` ("nothing is erased").

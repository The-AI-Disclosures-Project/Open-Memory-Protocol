# Open Memory Protocol: Runtime and Shared Memory (v0.1 proposal)

**v0.1 proposal, 2026-12-06.** Vasilije Markovic (Cognee), for the exchange-and-runtime working group. It takes the memory object of SPEC.md as given and proposes the runtime surface an agent uses to write and read memories, the building blocks every surface shares, and an optional shared-memory profile. Not an adopted OMP standard. Companions: [SPEC.md](../../SPEC.md) (the memory object), [agreed decisions](2026-11-09-working-spec-v0.6-decisions.md), [open questions and record](2026-11-09-working-spec-v0.6-notes.md), [threat model](2026-10-14-threat-model.md), and the [store-to-store sync draft](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/42), which this document treats as the sync binding (6.3).

**How to read.** MUST, SHOULD and MAY are RFC 2119 keywords and every one of them is a proposal. An unqualified section number refers to this document; SPEC.md sections are written `SPEC.md 1.2`, and R-n are this document's open questions (Part 8). Appendix A names the sources.

## Example

**An interchange payload.** This is the flat inline store-to-store export shape (`SPEC.md 4.1`): the manifest fields at top level, with `tombstones` before `memories` (`SPEC.md 3.3.5`). The memory is `SPEC.md 1.3`'s example with the fields this proposal adds (1.1): `rev`, `ancestors`, a `supersedes` link pinned by `rev`, the `access` fields, `consent` and `risk`. The `checksum` is illustrative (5.2 rule 5 extends its coverage when `scope` or `access` is present). A harness or agent does not receive this interchange payload; a runtime read returns the runtime projection of 1.1 and 4.0, which drops what 1.2 withholds (`scope`, `access`, `ancestors`, `checksum` and tombstones, and `risk` need not appear).

```json
{
  "protocol_version": "0.6",
  "origin": "store:6f1c2a9e-4b7d-4e2a-9c1f-3d8e5a7b0c42",
  "exported_at": "2026-10-14T18:00:00Z",
  "profiles": ["minimal", "audit"],
  "selection": "snapshot",
  "intent": "copy",
  "media_types": ["text/markdown"],
  "tombstones": [],
  "memories": [
    {
      "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31",
      "protocol_version": "0.6",
      "rev": "b7e1c0a4",
      "ancestors": ["a41c9d02"],
      "path": "team/preferences/status-update-day.md",
      "title": "Status updates move to Friday",
      "media_type": "text/markdown",
      "tags": ["preference", "team-process"],
      "scope": ["team:platform"],
      "access": {
        "owner": "user:jordan",
        "promotion": { "status": "promoted", "from": "user:jordan", "by": "user:sam", "at": "2026-09-15T09:30:00Z" },
        "acl": { "ref": "team:platform", "version": 7 }
      },
      "created_at": "2026-09-15T09:30:00Z",
      "updated_at": "2026-09-15T09:30:00Z",
      "valid_from": "2026-09-15T00:00:00Z",
      "version": 2,
      "checksum": "sha256:9f2c1e0b6d4a8f3e2b1c7d5a9e0f4b3c8d2a6e1f7b9c3d5e8a0f2b4c6d1e3a5",
      "provenance": [
        { "id": "user:jordan", "kind": "human", "contribution": "instructed", "at": "2026-09-15T09:28:00Z" },
        { "id": "agent:notes-assistant", "kind": "agent", "contribution": "authored", "name": "example-model-1" },
        { "id": "user:sam", "kind": "human", "contribution": "approved", "at": "2026-09-15T09:30:00Z" },
        { "id": "agent:review-judge", "kind": "agent", "contribution": "verified", "name": "example-judge-1", "at": "2026-10-01T12:00:00Z" }
      ],
      "links": [
        { "rel": "supersedes", "type": "memory", "target": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "a41c9d02" },
        { "rel": "supported_by", "type": "transcript", "target": "transcripts/2026-09-15-standup#turn-14" },
        { "rel": "supported_by", "type": "url", "target": "https://wiki.example.com/team/process", "dangling": true }
      ],
      "weight": 1.7,
      "consent": "explicit",
      "risk": "none",
      "body": "Status updates are due Fridays from Sep 15. They were due Tuesdays before that."
    }
  ]
}
```

**The calls, in one line each.** An agent or harness saves with `remember`, searches with `recall`, fetches one memory by name with `lookup`, removes a local copy with `delete`, and permanently erases with `forget` (where permitted); a harness may also run `observe` after each turn to save what is worth keeping and `decorate` before each turn to attach what the agent will need. Part 4 defines each, with its request, response and an example; Part 1 first says what a memory carries at runtime and what new fields this proposal introduces.

## Part 1. The memory object at runtime

`SPEC.md` 1.2 remains the single source of truth for the interchange format and its four field tiers (`required`, `audit-required`, `ACL-required`, `optional`), while `SPEC.md` 5.1 defers the runtime representation here. This part does not restate the full interchange table; instead, 1.1 defines the **runtime representation** and lists only the **new or changed fields** this proposal adds over `SPEC.md`, and 1.2 states which fields the system owns and which may never come from or reach the agent.

### 1.1 Fields

**Runtime representation.** What a memory carries when returned to an agent or harness (4.0). `SPEC.md` interchange-only fields (`scope`, `checksum`, tombstones) are omitted at runtime per 1.2 and stay defined in `SPEC.md`.

| Field | Runtime | Meaning |
|---|---|---|
| `identifier` | required | The memory's permanent name inside the store it came from: a lowercase RFC 9562 UUID (`SPEC.md` 1.2, 3.1). Stays the same across edits |
| `rev` (new) | required | A short opaque id for this exact revision of the memory. Every edit gets a new one, and each new revision names what it replaces (3.2) |
| `media_type` | required | What format the body is in, given as a MIME type such as `text/markdown`, so the reader knows how to read it |
| `body` | required | The content itself: the fact, note or document the memory holds (with optional `body_encoding` and `body_uri` per `SPEC.md` 1.1 and 1.2) |
| `title` | optional | A short label a person can read |
| `tags` | optional | Words that say what kind of memory this is (a preference, a decision, a fact), so memories can be filtered by kind |
| `path` | optional | Where the memory sat in the store's folder structure, so a reader can browse by folder |
| `stub` | when true | `true` when the body is only a summary or a pointer and the full content can be fetched separately via `body_uri` |
| `body_uri`, `body_encoding` | optional | Where a stub's full content can be fetched, and how non-text inline bytes are encoded (`base64`) (`SPEC.md` 1.1, 1.2) |
| `created_at` | optional | When the store first recorded the memory (required in interchange per `SPEC.md` 1.2, optional in a runtime projection). Distinct from `valid_from` |
| `updated_at` | optional | When this revision of the memory was written |
| `valid_from`, `valid_until` | optional | When the thing the memory says started being true and when it stops. A memory with a `valid_until` in the past is expired and is excluded from `recall`, though it remains in scope and readable via `lookup` |
| `version` (changed) | optional | A revision label for people to read. It stays informational and no longer decides revision order; `rev` and `ancestors` do (3.2) |
| `weight` | optional | A number the origin store uses to rank its own memories. It has no fixed meaning and cannot be compared across stores |
| `provenance` | summary optional | Who contributed to this revision. At runtime the system writes it, never the agent (3.3) |
| `links` (changed) | optional | References to other memories or external sources (`SPEC.md` 3.2), including `supported_by`, `derived_from`, `supersedes`, `contradicts`, and `relates_to`. A link to a memory can pin a revision by `rev` (3.2) |
| `consent` (new) | optional | How the person the memory is about, or who supplied it, allowed it to be kept and used: `explicit`, `implicit`, `terms` or `none` |
| `risk` (new) | optional | The system's own post-ingest safety label: `none`, `sensitive` or `flagged`. A system can hold back sensitive or flagged memories when an agent recalls, and the agent cannot lift that |
| `auditable` | optional (derived) | Worked out by the system at read time: `true` when the individual memory traces to an accountable human (`SPEC.md` Part 6) and, if derived, carries `derived_from` or `supported_by` links (`SPEC.md` 3.2). Auditability applies per memory; an auditable system is one where every memory is auditable |

**New and changed fields proposed over `SPEC.md`.** Every field this proposal adds to or changes in `SPEC.md` (including interchange-only additions):

| Field | Where | Change |
|---|---|---|
| `rev` | interchange + runtime | New: opaque revision id unique within `(origin, identifier)` (3.2) |
| `ancestors` | interchange / store only | New: bounded nearest-first list of earlier `rev` ids so ordering survives dropped middle revisions (snapshots, history pruning, single-revision forgets) (3.2); omitted at runtime (1.2) |
| `links[].rev` | interchange + runtime | Changed: pins memory revisions by `rev` in place of `version` (`SPEC.md` 3.2, 3.2) |
| `version` | interchange + runtime | Changed: optional and informational; no longer orders revisions (3.2) |
| `consent` | interchange + runtime | New (optional): `explicit`, `implicit`, `terms` or `none` |
| `risk` | interchange + runtime | New (optional): `none`, `sensitive` or `flagged` |
| `scope` | interchange only | Changed (shared-memory profile only): one space per exported object (5.2) |
| `access.*` | interchange only | New (shared-memory profile): `access.owner`, `access.promotion`, `access.acl` and receiver-set `access.imported` (5.2) |
| `checksum` | interchange only | Changed (shared-memory profile only, when `scope` or `access` is set): covers minting origin's `scope` and `access` without changing `SPEC.md` 1.2's checksum when both are absent (5.2 rule 5) |
| tombstone (`rev`) | interchange only | Changed: `SPEC.md` 3.3.5 minimal tombstone record keyed by `rev` in place of `version`; omitting `rev` retires all past and future revisions (3.4) |
| withdrawal record | interchange only | New (shared-memory profile): records that a memory was demoted out of a shared space (5.2 rule 4). Unlike `valid_until`—which marks a fact as expired while keeping the memory in scope and readable via `lookup`—a withdrawal removes the memory from that space's access scope so it is no longer served there at all |

Notes on the new fields. `consent` records the basis on which a memory is held; a person withdrawing consent is a `forget` with `reason: user_request` (3.4, 4.4), never a change of `consent`. `consent` and `risk` sit outside the checksum and outside the revision: a system MAY re-assess `risk` without minting a new `rev`, and on import both are the exporter's claims (`SPEC.md` 4.5) that the receiver MAY re-assess. `session_id` is a request field, never a memory field (1.2).

### 1.2 The trust boundary

Some fields are the memory system's, never the agent's: the ones that would let a prompt-injected agent widen access, spoof who said what, defeat integrity checks, lift a retrieval filter (`risk`) or claim a permission that was not given (`consent`) (the [threat model](2026-10-14-threat-model.md)).

| Field | Set by | On a runtime write | On a runtime read |
|---|---|---|---|
| `scope`, `access.*` (Part 5) | the system, from the caller's identity and the destination; never passed in as `scope`, the destination is the request's `space` (4.1) | MUST be ignored or the call rejected; never honoured | MUST NOT be returned; a shared-memory system MAY return the space as the routing label `space` beside the result (4.2), outside the object |
| `provenance` | the system (3.3) | only the hint of 3.3 is read | a summary MAY be shown |
| `origin`, `created_at`, `rev`, `ancestors`, `checksum`, `protocol_version` as the new revision's own fields | the system mints all of them; a request's `origin`, `supersedes` and the `rev` keys on `links` address existing revisions (4.1) and are never written onto the new one | MUST be ignored or rejected | `checksum` and `ancestors` MUST NOT be returned; the rest MAY |
| `consent`, `risk` | the system: `consent` from the harness's declaration (4.6) or a user action, `risk` from its own assessment after ingest | MUST be ignored or rejected | `consent` MAY be shown; `risk` MAY be omitted |
| `session_id` | the harness, where it has one | an agent-supplied value is a grouping hint only; a system MUST NOT derive access from it | not a field of the memory |
| tombstones, audit records | the system | not writable directly (use `forget`, 4.4) | MUST NOT be returned |

"Ignored or rejected" means one of the two, declared as `system_fields` in the capability declaration (4.7); an ignored field is named in `receipt.ignored`, so acceptance is never silent. Unknown extension fields are preserved on export and MUST NOT change the meaning of standard fields (`SPEC.md` 1.2).

## Part 2. Scope

**The decision.** Standardize the agent runtime first and build store-to-store sync (6.3) as a binding on the same building blocks (Part 3), not as a competing track; batching through the manifest is the step from the runtime toward sync (R-4). The runtime covers explicit operations (`remember`, `recall`, `lookup`, `delete`, `forget`) and optional passive hooks around each turn (`observe` and `decorate`, 4.6).

**Spec and guidance.** The shape of a memory crossing a runtime surface (4.0), the required/optional split and the fields an agent may never set (1.2) are spec; the `remember`, `recall`, `delete` and `forget` signatures (4.1, 4.2, 4.4) are suggested, so that implementations converge on one shape without being bound to it; tool names, interceptor descriptors and endpoint paths are guidance (Part 6).

**Out of scope.** Each of these stays with its owner:

- ranking, the retrieval algorithm and the backend (4.2);
- harness internals: how a harness invokes `observe` and `decorate` (4.6);
- a latency budget (4.5);
- how a single server detects or resolves conflicts internally, and unexpected access detection (3.2, 5.3);
- the sync binding's own loop-prevention rules: `auto` and `auto_edits_allowed` (6.3);
- the identity scheme: who a principal is comes from the binding's authentication;
- the bridge server as a protocol element (6.3).

## Part 3. Building blocks

### 3.1 Identity

- `identifier` MUST be a lowercase UUID (RFC 9562) per `SPEC.md` 1.2 (including for markdown stores under `SPEC.md` Part 6, which generate a UUID in front matter or a sidecar on first read while keeping the path in `path`). It MUST NOT be derived from `path`, `title` or content, so an identifier is stable across renames and moves.
- `origin` plus `identifier` is the global key (`SPEC.md` 1.2, 4.1). `identifier`, `origin` and a link's `target` compare as exact UTF-8 strings with no case folding, trimming or Unicode normalization (`SPEC.md` 1.2).
- When preserving an imported memory, a receiver SHOULD keep its original `identifier` (mapping any local id back to it on export); a receiver that refactors, splits or merges imported memories gives the resulting memories new identifiers and SHOULD link back to the original (`SPEC.md` 1.1, 4.6).

### 3.2 Revisions

- A revision is one immutable version of one memory, identified by `(origin, identifier, rev)`. `rev` is an opaque, non-empty string unique within the memory, never reused; a hash over the revision and its parents, or a random unique id, is RECOMMENDED. `rev` is outside `SPEC.md` 1.2's `checksum`; a hashed `rev` MAY cover it. A revision that arrives without `rev` (an exporter that does not mint one) is assigned a receiver-minted `rev` at import, so every held revision has one.
- A revision names the direct revisions it replaces with self-targeting `supersedes` links (`target` = the memory's own `identifier`, `rev` = the parent's). An initial revision has none, an ordinary one has one, a resolution has two or more.
- **Ancestors (`ancestors`).** Direct `supersedes` links alone break when an intermediate revision is dropped (for example in a snapshot export, after history pruning, or after a single-revision forget): a receiver holding an older revision can no longer tell by edges alone whether the incoming revision supersedes it. To preserve ordering across dropped middle revisions, a revision SHOULD carry `ancestors` on interchange and sync deltas: a bounded, deduplicated list of earlier `rev` strings reachable through self-targeting `supersedes` links, ordered nearest-first (direct parents first, then breadth-first, never including `rev` itself; at least 32 entries RECOMMENDED). Revision `A` supersedes revision `B` if `B`'s `rev` is reachable by walking self-targeting `supersedes` links from `A` **or** appears in `A`'s `ancestors` list. `ancestors` is store/interchange metadata and is omitted from runtime reads (1.2). Wall-clock time and arrival order MUST NOT decide order.
- `version` (`SPEC.md` 1.2) stays optional and informational: a store MAY carry it for display or audit, and sync preserves it untouched. Where `SPEC.md` keys a rule on `version` (`SPEC.md` 3.3.1, 3.3.2, 3.3.5, Part 6), a store that mints `rev` keys it on `rev`: `identifier` plus `rev` is unique in a `history` export, a tombstone names the `rev` it covers, and a re-import retry is matched on `origin` plus `identifier` plus `rev`.
- A **head** is a revision no held revision supersedes. **Receiving rule.** When revisions cross a store or space boundary, the store applies, per space where it has spaces (5.1), these steps in order: forgotten (a tombstone covers it) → already held → stale (superseded by a current head) → apply.
- **Conflicts: single server vs. cross-store.** A single memory server owns how it detects and manages concurrent writes internally: when a `remember` revision targets a `supersedes` parent that is no longer the sole current head, the server MAY retain both heads and return `branched`, reject the write so the caller retries against the current head, or resolve it under its own policy—provided it never silently drops a write and reports the outcome in the receipt (4.1). Across independent stores (sync, 6.3) or multi-space merges (5.3), where no single server serializes writes, a store MUST retain every concurrent head and MUST NOT silently pick a winner on its own; resolution is a new revision whose `supersedes` names every head. Where a store surfaces concurrent heads as a conflict, it MAY tag them with a store-assigned `conflict` id carried on `branched` (4.1), `recall` (4.2), `lookup` (4.3) and `list_conflicts` (5.3).
- The sync binding's loop-prevention rules (`auto`, `auto_edits_allowed`) remain sync-only; a runtime surface need not carry them (6.3).

### 3.3 Provenance on write

- The agent never authors `provenance`. The harness is the source of truth for who is in the session; the memory system is responsible for the record.
- A write through a runtime surface MAY carry a **provenance hint**: `[{ id, contribution }]`, `contribution` one of `instructed`, `approved`, `edited`, `id` a human principal the system knows for the session: `SessionContext.user_id` where the harness supplies one (4.6), else the human the authenticated principal belongs to. The system writes each as `kind: human`, writes the authenticated principal as `authored` with `kind: agent` or `kind: human` as it is, and drops an entry naming anyone else, listing it in `receipt.ignored`. A runtime caller MUST NOT set `accountable`, `verified`, `corrected`, `forgot` or any `kind: system` entry.
- On entry from another origin the system records `{ id: <its own origin>, kind: system, contribution: imported, at }` locally and keeps the exporter's entries as the exporter's claims (`SPEC.md` 4.5). The imported entry is the receiver's own record of the revision: it mints no new `rev` and never goes onto a sync wire (no phantom edits), so a receiver can tell what the exporter claimed from what it added itself.

### 3.4 Deletion

Two operations:

| | Local delete (`delete`, 4.4) | Forget (`forget`, 4.4) |
|---|---|---|
| Reach | this store only | every store the tombstone reaches |
| Travels | never | in every later export, sync and merge, ignoring any selection |
| Reversible | yes | no; content erased, tombstone kept, anti-resurrection (`SPEC.md` 3.3.5) |
| Needs | `write` (on the space where spaces exist) | `forget` |

A forget tombstone is the separate minimal record of `SPEC.md` 3.3.5 exported in `tombstones`, not a memory object: `identifier` is required, and `origin`, `rev`, `checksum`, `forgotten_at`, `reason` and `provenance` are optional.

- **Without `rev`:** the tombstone retires the entire `(origin, identifier)`, covering **all past, existing and future revisions**. The store MUST NOT create new revisions under a retired identifier and receivers MUST NOT accept any.
- **With `rev`:** the tombstone erases only that specific revision. Other revisions remain available and new revisions may still follow.

Both operations have suggested core signatures in Part 4 (4.4): `delete` removes a memory locally and `forget` permanently erases it; an agent's `remember` cannot erase, and a deployment MAY mark `delete` or `forget` as `"harness-only"` (4.7) so autonomous agents cannot invoke them directly. `read`, `write`, `forget` and `share` are the four permissions of this document, granted per space (5.1, by the functions of 5.3) or, without spaces, per store; `write` includes `read`, and the creator of a space holds all four.

## Part 4. The runtime surface

Seven calls. Five are explicit: `remember` saves or revises, `recall` searches, `lookup` fetches one memory by name, `delete` removes a local copy, and `forget` permanently erases with a tombstone. Two are passive, run by the harness around each turn without the agent asking: `observe` watches the conversation and saves what is worth keeping, `decorate` attaches relevant memories to a turn before the agent sees it. Each section below says what the call is for, who calls it and when, the request, the response, the rules and an example.

| Call | Who calls it | When | The question it answers | Blocks the agent's turn? | Status |
|---|---|---|---|---|---|
| `remember` (4.1) | the agent | when it meets something worth keeping | "keep this" | until the system accepts it; `queued` returns at once | suggested signature |
| `recall` (4.2) | the agent | when it needs context for what it is doing | "what do you know about this?" | yes | suggested signature |
| `lookup` (4.3) | the agent, the harness or an SDK | following a link, reading back a write, reading a pinned revision | "give me exactly this memory" | yes | required |
| `delete` (4.4) | the agent, the harness or an SDK | removing a memory from this store locally | "remove my local copy" | yes | suggested signature (optional; may be `harness-only`) |
| `forget` (4.4) | the harness, a user-confirmed tool or an SDK | permanent erasure with anti-resurrection | "erase this everywhere" | yes | suggested signature (optional; may be `harness-only`) |
| `observe` (4.6) | the harness | after every turn | none; it saves as a side effect | never | optional |
| `decorate` (4.6) | the harness | before the agent sees a turn | "what should the agent know for this turn?" | yes, behind a deadline; fails open | optional |

Signatures are written as TypeScript types; a binding renders them as a tool schema, a function, a subcommand or an endpoint (Part 6). `remember`, `recall`, `delete` and `forget` are suggested signatures: a system SHOULD offer the ones it supports in this shape and MAY extend them; what it MUST keep is the memory shape of 4.0, the trust boundary of 1.2 and the rules of Part 3. `lookup` is required of every system. `delete`, `forget`, `observe` and `decorate` are optional; a system declares which it offers and whether any are `"harness-only"` (4.7).

### 4.0 Shapes

The memory object as it crosses a runtime surface, and the three reference shapes the calls share. Every call below returns memories in this shape and no other.

```ts
type Memory = {                       // the runtime representation (SPEC.md 5.1) as 1.2 projects it
  identifier: string;                 // lowercase RFC 9562 UUID (SPEC.md 1.2, 3.1)
  rev: string;                        // the revision served (3.2)
  media_type: string;
  body: string;
  body_encoding?: string;             // "base64" for non-text inline bytes (SPEC.md 1.1, 1.2)
  body_uri?: string;                  // where a stub's full content can be fetched (SPEC.md 1.1, 1.2)
  title?: string; tags?: string[]; path?: string;
  created_at?: string; updated_at?: string; valid_from?: string; valid_until?: string;
  version?: number | string;          // informational (3.2)
  weight?: number; stub?: boolean;
  provenance?: Contributor[];         // a summary MAY be shown (1.2)
  links?: Link[];                     // memories and external sources (SPEC.md 3.2)
  consent?: "explicit" | "implicit" | "terms" | "none";   // MAY be shown (1.2)
  risk?: "none" | "sensitive" | "flagged";                // MAY be omitted (1.2)
  auditable?: boolean;                // derived per memory (1.1)
  // never: scope, access, ancestors, checksum, tombstones, audit records (1.2)
};
type Link = { rel: string; target?: string; type?: string; origin?: string; rev?: string; dangling?: boolean; at?: string };   // SPEC.md 3.2, rev for version
type Contributor = { id: string; kind: "human" | "agent" | "system"; contribution?: string; name?: string; at?: string; accountable?: boolean };   // SPEC.md 3.1
```


### 4.1 remember (suggested signature)

**Purpose.** The agent has met something worth keeping: an instruction from the user, a fact it worked out, a decision, a correction. It hands the content and as little metadata as it has to the memory system. The system builds the full memory object around it: it names the memory, records who was in the session, stamps the time, assigns the space, and returns a receipt saying what happened. To edit an existing memory the agent sends the same call with the memory's `identifier` and the revision it is replacing; the system then decides whether the edit lands, conflicts, or is rejected (3.2).

**Request.**

```ts
remember(request: RememberRequest): RememberResponse

type RememberRequest = {
  body: string;                       // required; a bare string is read as { body, media_type: "text/plain" }
  media_type?: string;                // default text/plain
  body_encoding?: string;             // "base64" for non-text inline bytes (SPEC.md 1.1, 1.2)
  body_uri?: string;                  // with stub: true (SPEC.md 1.1, 1.2)
  stub?: boolean;
  title?: string; tags?: string[]; path?: string;
  valid_from?: string; valid_until?: string;
  links?: Link[];                     // memories and external sources (SPEC.md 3.2)
  identifier?: string;                // present: revise this memory
  origin?: string;                    // with identifier: the origin it belongs to; default the system's own
  supersedes?: string[];              // revs this write replaces; required with identifier (3.2)
  space?: string;                     // Part 5; default the system's declared default_space (4.7)
  session_id?: string;                // the harness's session (1.2, 4.6); accepted everywhere, may be ignored
  provenance_hint?: { id: string; contribution: "instructed" | "approved" | "edited" }[];   // 3.3
  idempotency_key?: string;
};
```

**Response.** The receipt says what happened; everything else about the stored memory is read back with `lookup` (4.3).

```ts
type RememberResponse = {
  identifier?: string; rev?: string;  // absent on rejected
  receipt: Receipt;
};

type Receipt = {
  outcome: "created" | "updated" | "branched" | "queued" | "rejected";
  heads?: string[];                   // on branched (or stale rejection): current heads
  conflict?: string;                  // on branched: optional conflict id (3.2)
  reason?: "unknown_identifier" | "forgotten" | "stale" | "forbidden" | "invalid";   // on rejected
  ignored?: string[];                 // fields dropped under system_fields: ignore (1.2)
};
```

| `outcome` | Meaning |
|---|---|
| `created` | a new memory; `identifier` and `rev` are its names |
| `updated` | a new revision of an existing memory landed as its head |
| `branched` | the revision landed but another head remains; `heads` lists them and `conflict` optionally names the conflict (3.2) |
| `queued` | accepted, with final `identifier` and `rev`; the system finishes the write off the agent's turn (4.5) |
| `rejected` | refused; `reason` says why and nothing was written |

**Rules.**

- A request MAY carry only the fields of `RememberRequest` and unknown extension fields (`SPEC.md` 1.2, stored as sent); a system that extends the signature declares the extra fields (4.7). Every other standard field of `SPEC.md` 1.2 is the system's (1.2): it assigns `identifier` (3.1), `rev`, `ancestors`, `scope`, `provenance`, `checksum`, `created_at`, `consent` and `risk`, and sets or leaves absent `version` and `weight`. On a create the revision's `origin` is the system's own; on a revise it is the memory's, so a request `origin` names an existing memory and is never written.
- `supersedes` is the only way a `remember` names parents; the system writes each entry as a self-targeting `supersedes` link on the new revision (3.2). A `links` entry targeting the request's own `identifier` with `rel: supersedes` is a system field (1.2).
- `identifier` with `supersedes` is a revision (3.2): forgotten → `rejected`, `reason: forgotten`; supersedes all current heads → `updated`. When `supersedes` names a parent that is no longer the sole current head, a single server manages the conflict per 3.2: it MAY retain both heads (`branched`, with `heads` and optional `conflict`), reject the stale base (`rejected`, `reason: stale`, optionally listing current `heads` so the caller can retry), or resolve per its own policy (`updated`). `identifier` unknown to the system is `rejected` with `reason: unknown_identifier`, since a caller does not mint identifiers. `identifier` without `supersedes`, `supersedes` without `identifier`, or a `supersedes` entry that names no revision of that memory, is `rejected` with `reason: invalid`. A `space` the caller cannot write, or an `identifier` the caller cannot read, is `rejected` with `reason: forbidden`. `identifier` absent creates a memory.
- Validation and conflict checks run before any outcome is returned. A system MAY then finish the write later (indexing, embedding or the like) and return `queued` at once with final `identifier` and `rev`; the deferred work MUST NOT reject the revision, and until it finishes `lookup` by the caller returns the revision and `recall` need not. A write that awaits a person's review is a `proposed` promotion (5.3), not a `queued` remember.
- `session_id` is accepted on runtime calls: a system SHOULD accept it and MAY ignore it.
- `body` alone is a valid request: a bare string is read as `{ "body": <string>, "media_type": "text/plain" }`.
- A system MUST keep an `idempotency_key` for at least 24 hours; a repeated call by the same principal with the same key returns the first call's result, or its settled outcome once a `queued` write has landed, and changes nothing.

**Example.** Jordan asks the agent to remember a team decision, then corrects it.

```json
// request
{ "body": "Status updates are due Fridays from Sep 15.", "media_type": "text/plain", "tags": ["preference", "team-process"], "session_id": "sess-4f2a", "provenance_hint": [{ "id": "user:jordan", "contribution": "instructed" }] }
// response
{ "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "a41c9d02", "receipt": { "outcome": "created" } }

// request: revise it, naming the revision being replaced
{ "body": "Status updates are due Fridays from Sep 15. They were due Tuesdays before that.", "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "supersedes": ["a41c9d02"], "session_id": "sess-4f2a" }
// response
{ "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "b7e1c0a4", "receipt": { "outcome": "updated" } }
```

### 4.2 recall (suggested signature)

**Purpose.** The agent needs context for what it is doing and asks the memory system in plain words. The system decides how to find and rank the answers; that is its own business and the protocol does not touch it. What the protocol fixes is the shape of the question and the shape of the answer, so an agent built against one memory system can ask another the same way and read the results the same way. Filters narrow the search by tag, folder, time of writing or time of validity; `spaces` narrows it to named spaces under the shared-memory profile (Part 5).

**Request.**

```ts
recall(request: RecallRequest): RecallResponse

type RecallRequest = {
  query: string;                      // required
  session_id?: string;                // the harness's session (1.2, 4.6); accepted everywhere, may be ignored
  spaces?: string[];                  // Part 5; default every space the caller can read
  tags?: string[]; path_prefix?: string;
  created_after?: string; created_before?: string; valid_at?: string;
  limit?: number; cursor?: string;
  shape?: object;                     // optional JSON Schema the caller wants each result projected into
};
```

**Response.** A list of memories in the runtime shape (4.0), each with the optional extras the system adds: the space it came from, a conflict id when the memory has more than one head, a relevance score, a highlight.

```ts
type RecallResponse = {
  results: {
    memory: Memory;                   // 4.0
    space?: string; conflict?: string;
    data?: object;                    // present only when the system supports shape
    score?: number; highlight?: string;
  }[];
  next_cursor?: string;
};
```

**Rules.**

- The protocol fixes the request and response shape, not the retrieval. Ranking, the retrieval algorithm and the backend (vector, graph, text) stay with the implementation and MUST NOT leak into the request. Any further parameter is implementation-defined, declared in the capability declaration (4.7), and MUST NOT carry a query language or traversal; implementations SHOULD NOT add a parameter whose meaning overlaps one above under another name. This defines a suggested basic `recall` shape while keeping ranking and retrieval algorithms out of scope (`SPEC.md` Part 2). `tags`: every listed tag must be present. `limit` bounds result entries, heads counted separately.
- Results are memory objects in the runtime representation, without the fields 1.2 withholds on read, plus `rev`. Results exclude superseded revisions and memories not valid at `valid_at`, or now when it is absent (`SPEC.md` 3.3.4). A result MAY carry `consent` (1.2). A system MAY further suppress or filter results by `risk` (1.1) and need not return it; the filter is the system's, since the agent can neither set nor lift `risk` (1.2). A memory with unresolved heads is returned once per head, optionally carrying a `conflict` id (3.2). A memory linked `contradicts` (`SPEC.md` 3.2) is a different memory and gets no conflict id here. A `decorate` result (4.6) is a `recall` result: it MUST NOT contain a memory `recall` would not return for the same principal and `session_id`.
- A system that supports `shape` declares so (4.7) and returns `data` conforming to the schema beside the memory; `data` is absent for a result the system cannot project, and a system that does not support `shape` MUST ignore the field. The memory object itself is never reshaped. The schema is plain JSON Schema, tied to no vendor.

**Example.**

```json
// request
{ "query": "when are status updates due?", "tags": ["team-process"], "session_id": "sess-4f2a", "limit": 5 }
// response
{ "results": [ { "memory": { "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "b7e1c0a4", "media_type": "text/plain", "title": "Status updates move to Friday", "tags": ["preference", "team-process"], "created_at": "2026-09-15T09:30:00Z", "body": "Status updates are due Fridays from Sep 15. They were due Tuesdays before that.", "consent": "explicit", "auditable": true }, "score": 0.92, "highlight": "due Fridays from Sep 15" } ] }
```

### 4.3 lookup

**Purpose.** `recall` answers "what is relevant?"; `lookup` answers "give me exactly this one". It exists for three jobs: following a `links` entry (`SPEC.md` 3.2) that targets a memory by identifier; reading back the full memory after a `remember`, which returns only names and a receipt; and reading the exact revision a link pins. It is a plain read: no ranking, no substitution, no following of links, no expanding of stubs. Every system MUST implement it, though it MAY keep it off the agent's tool list and expose it only to the harness or an SDK.

**Request and response.**

```ts
lookup(request: LookupRequest): LookupResponse

type LookupRequest = {
  identifier: string;                 // required
  rev?: string;                       // this revision; absent: the current head (one entry per head when several exist)
  origin?: string;                    // the origin the identifier belongs to; default the system's own
};

type LookupResponse =
  | { results: { memory: Memory; conflict?: string }[] }   // Memory as 4.0
  | { error: "not_found" }                                 // unknown, forgotten, or not readable by the caller
  | { error: "unavailable" };                              // held but not servable now; the caller MAY retry
```

**Rules.**

- Exact read by identity, for following `links`, reading back a memory `remember` created, and reading a pinned revision. It MUST NOT rank, substitute, follow links or expand stubs. A system MUST implement it, though it MAY keep it off the agent's tool list and expose it only to the harness or SDK.
- `rev` present returns that revision; `rev` absent returns the current head, one entry per head when several exist. A forgotten identifier is `not_found`. An unauthorized lookup is `not_found`, never a distinguishable error. `unavailable` means the identifier is held but cannot be served now (a `queued` revision still being written, a stub whose body is not fetched); the caller MAY retry.
- Validity is not filtered: a link may point at an expired memory, and the caller sees `valid_until`.

**Example.**

```json
// request: the revision a link pinned
{ "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "a41c9d02" }
// response
{ "results": [ { "memory": { "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "a41c9d02", "media_type": "text/plain", "created_at": "2026-09-15T09:30:00Z", "body": "Status updates are due Fridays from Sep 15.", "provenance": [{ "id": "user:jordan", "kind": "human", "contribution": "instructed" }, { "id": "agent:notes-assistant", "kind": "agent", "contribution": "authored" }] } } ] }
```

### 4.4 delete and forget (suggested signatures)

**Purpose.** A runtime surface needs a way to remove unwanted memories and to honor permanent erasure without requiring the shared-memory profile of Part 5. Following 3.4, the two operations are kept distinct so a local removal cannot be mistaken for permanent global erasure: `delete` removes a memory locally in this store (reversible, never exported as a tombstone), while `forget` erases content permanently and leaves a tombstone that travels on exports and sync. Either call MAY be marked `"harness-only"` (4.7) when a deployment does not expose deletion directly to autonomous agents.

**delete (local removal).**

```ts
delete(request: DeleteRequest): DeleteResponse

type DeleteRequest = {
  identifier: string;                 // required
  origin?: string;                    // the origin the identifier belongs to; default the system's own
  space?: string;                     // Part 5; default the system's declared default_space (4.7)
  session_id?: string;
};

type DeleteResponse = {
  outcome: "deleted" | "not_found" | "forbidden";
};
```

**forget (permanent erasure).**

```ts
forget(request: ForgetRequest): ForgetResponse

type ForgetRequest = {
  identifier: string;                 // required
  rev?: string;                       // absent: retire whole identifier (all past and future revisions); present: erase this revision only
  origin?: string;                    // the origin the identifier belongs to; default the system's own
  reason?: "user_request" | "legal" | "retention_expiry" | "error";   // optional; recorded in audit profile
  session_id?: string;
};

type ForgetResponse = {
  outcome: "forgotten" | "pending" | "not_found" | "forbidden";   // pending: shared memory (5.3) awaiting forget approval in other spaces
};
```

**Rules.**

- `delete` removes the memory from this store's local view only and MUST NOT emit a forget tombstone onto exports or sync feeds (3.4). It requires `write` (on `space` where spaces exist); an unknown or unreadable identifier returns `not_found`, and a readable identifier the caller cannot write returns `forbidden`.
- `forget` permanently erases content and records a minimal tombstone per 3.4. Without `rev`, it retires the entire `(origin, identifier)`, covering **all past, existing and future revisions**; with `rev`, it erases only that revision. It requires `forget` permission; an unknown or unreadable identifier returns `not_found`, and a readable identifier the caller cannot forget returns `forbidden`. Under shared memory (5.3), `forget` erases immediately in every space where the caller holds `forget` and returns `pending` if copies remain in spaces where another holder must approve.
- Neither `delete` nor `forget` automatically deletes memories derived from the target; references to erased memories become dangling per `SPEC.md` 4.3.
- Because `forget` is irreversible, a binding that exposes `forget` as an agent tool MUST mark it destructive and SHOULD require confirmation from a person before running it for an `agent` principal (6.1).

**Example.**

```json
// local delete
{ "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "session_id": "sess-4f2a" }
// response
{ "outcome": "deleted" }

// permanent whole-identifier forget (retires all past and future revisions)
{ "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "reason": "user_request" }
// response
{ "outcome": "forgotten" }
```

### 4.5 Blocking

Which calls hold up the agent's turn, and which run beside it.

| Call | On the agent's turn | Note |
|---|---|---|
| `remember` | until the system accepts it; `queued` returns at once (4.1) | the work behind it is asynchronous |
| `recall`, `lookup`, `delete`, `forget` | yes | latency is the implementation's |
| `observe` | never (4.6) | side effects only |
| `decorate` | yes, behind a harness deadline; fails open (4.6) | an enhancement, never a gate |

The protocol sets no latency budget; it says which operations are off the agent's turn.

### 4.6 observe and decorate

**Purpose.** The five calls above are explicit: someone asks. These two are passive: the harness runs them around every turn, so a memory system can watch a session and help without the agent having to think about memory at all. `observe` is the system-driven counterpart of `remember`: it looks at each turn after it happens and saves what is worth keeping. `decorate` is the system-driven counterpart of `recall`: it looks at each turn before the agent sees it and attaches the memories the agent will need. Neither is required; a system that offers either declares it (4.7). How a harness invokes them is the harness's own (Part 6).

**Shared types.** The harness, not the agent, supplies both; neither carries a scope (1.2).

```ts
type Turn = { role: "user" | "assistant" | "system" | string; content: string; turn_number?: number; timestamp?: string };
type SessionContext = { session_id: string; user_id: string; agent_id: string; project_id?: string; origin: string; consent?: "explicit" | "implicit" | "terms" | "none" };
```

**observe.**

```ts
observe(turn: Turn, session: SessionContext): void
```

- Runs after a turn and never blocks it. It returns nothing: every memory it creates is a side effect through the system's own `remember` path, with provenance per 3.3, the agent being `session.agent_id`; a human who confirms or edits adds `instructed`, `edited` or `approved` through the hint of 3.3.
- Worth keeping: an instruction that sets a preference or constraint ("I prefer concise answers"), an observation worth retaining ("the API returned 429; back off 30 s"), a fact likely to recur ("my timezone is UTC+2"), a correction ("the project is northwind, not north-wind"). It SHOULD skip small talk, transient output and content the system already holds.
- A `consent` the harness declares in `SessionContext` applies to every memory the session creates, by `remember` or `observe`, until a user action sets another. A harness without interceptors declares it once per connection in the binding (a connection option or an HTTP header the binding names); a system with no declaration leaves `consent` absent.

**decorate.**

```ts
decorate(turn: Turn, session: SessionContext): DecoratedTurn

type DecoratedTurn = {
  turn: Turn;                                           // the original turn, unchanged
  memories: { memory: Memory; reason: string; score?: number }[];   // Memory as 4.0; reason: why this one
};
```

- Runs before the agent sees a turn, under a deadline the harness sets, and fails open: a timeout or an error lets the turn through undecorated. The harness injects the returned memories into the agent's context in its own way.
- It SHOULD return an empty list for turns that need nothing (a greeting) and memories for turns where the agent would otherwise lack context: the user states a preference, refers to a past decision, names a project or file.
- A `decorate` result is a `recall` result: it MUST NOT contain a memory `recall` would not return for the same principal and `session_id` (4.2). The `reason` is for the agent ("matches the project", "the user mentioned this earlier"), not a score.

**Together.** A turn may trigger both. `decorate` runs first, so the agent has context; `observe` runs after, so the turn can be kept. Both receive the same `Turn` and `SessionContext` and decide independently.

**Example.** The user writes "Actually the project is called northwind, not north-wind." `decorate` returns the existing project memory with the reason "the user named the project"; after the turn, `observe` saves the correction as a new revision of that memory, `supersedes` naming its current `rev`, with Jordan as `instructed` and the agent as `authored`.

### 4.7 Capability declaration

A system that claims a profile of Part 7 MUST declare what it implements, in a JSON object the binding carries (a server's instructions, an HTTP `GET /omp/info`, a CLI `info` command):

```json
{
  "protocol_version": "0.6",
  "runtime": {
    "calls": { "remember": true, "recall": true, "lookup": "harness-only", "delete": true, "forget": "harness-only", "observe": false, "decorate": true },
    "bindings": ["tools", "http"],
    "system_fields": "reject",
    "recall": { "shape": false, "extra_parameters": ["language"], "risk_assessed": true },
    "async_remember": true
  },
  "shared_memory": { "profile": "functions", "functions": ["promote", "demote", "list_conflicts", "commit"], "auto_commit": true, "default_space": "narrowest" },
  "sync": { "profile": "peer" }
}
```

`calls.*` is `true`, `false` or `"harness-only"`, `lookup` never `false` (4.3); `system_fields` is `"ignore"` or `"reject"` (1.2); `risk_assessed` says `risk: none` is an assessment, not a default (R-8); `async_remember` says `queued` can be returned (4.1); `shared_memory.profile` is `"endpoint-per-space"` or `"functions"`, `functions` lists the optional functions of 5.3 implemented, `auto_commit` is 5.3's, and `default_space` is the space a `remember` without `space` lands in (4.1), `"narrowest"` meaning the narrowest space the principal may write to; `sync.profile` is the sync binding's `reader`, `peer` or `server` (6.3).

## Part 5. Shared memory (optional profile)

This part offers both forms: the connection-level form (5.1) as the floor, and the fields of 5.2 above it for memories that cross a store boundary; whether the fields are ever required is R-6.

### 5.1 Model and endpoint-per-space

| Term | Meaning |
|---|---|
| **Space** | A named line of history inside one store, and the unit access is granted on: `agent:…`, `user:…`, `team:…`, `org:…`. Git: a branch |
| **Ladder** | agent → user → team → org, narrow to wide |
| **Head** | The heads (3.2) a space serves for a memory; each space has its own, so one memory may be at different revisions in two spaces and have two heads in one |
| **Promotion** | A gated copy of memories from a narrower space to a wider one |

**Endpoint-per-space.** A space MAY be nothing more than an endpoint: `…/omp/user/jordan` and `…/omp/team/paper` are two spaces, and OAuth decides who reaches which. A system that offers one endpoint per space, with `remember`, `recall` and `lookup` (and optionally `delete` and `forget`) on each, claims the profile without implementing any function of 5.3 and without the fields of 5.2: the permission lives at the connection, not on the memory.

### 5.2 Permission on the object

Functions bind only the server they run on; after an export the object is all that arrives. A system whose memories cross a store boundary SHOULD carry these fields, interchange only and set by the system, never the agent (1.2):

| Field | Meaning |
|---|---|
| `scope` | existing field (a list, `SPEC.md` 1.2); under this profile one entry per exported object, the space the export is taken from; a memory served in several spaces is exported once per space, each with that space's head and `scope` |
| `access.owner` | the principal who decides how it is shared: the sharing principal, not the person `consent` (1.1) records |
| `access.promotion` | `{ status, from, by, at }`, `status` one of `private`, `proposed`, `promoted` |
| `access.acl` | `{ ref, version }`: the space's grant list at the origin and the version that applied at export |
| `access.imported` | set by a receiver: `{ scope, owner, promotion, acl }` as the minting origin set them, kept unchanged |

Rules:

1. **Narrow-only.** Imported `scope` and `access` are claims. They can restrict where a memory is served and never widen it. An imported memory enters the importer's own space as `private` and reaches a wider space only by a local `promote` or a mapping a local administrator approved beforehand.
2. **Principals do not match by name.** A principal or scope belongs to the export's `origin`; the receiver maps it to its own and reports the mapping. A matching name or email is never a mapping.
3. **Derived memories stay narrow.** A derived memory goes no wider than its narrowest input. A link to a memory or source the reader cannot read is emitted with `dangling: true` and no `target` (`SPEC.md` 3.2, 4.3), preserving the `derived_from` or `supported_by` relation without disclosing the target.
4. **Narrowing travels.** A `demote` produces a withdrawal, `{ withdrawal: true, origin, identifier, space, at, by }`, which travels like a tombstone, erases nothing, and makes receivers stop serving their copy in that space. This is distinct from `valid_until`: an expired memory stays in scope and remains readable via `lookup` or historical reads, whereas a withdrawn memory leaves that space's access scope and MUST no longer be served there. A `revoke` raises the grant list's version; a receiver records the higher version under `access.imported.acl` and stops serving, in the mapped space, copies whose `acl.version` is lower, until a local administrator re-maps them.
5. **Checksum compatibility for `scope` and `access`.** When neither `scope` nor `access` is set, the checksum is `SPEC.md` 1.2's unchanged (nothing extra is appended). Under the shared-memory profile when `scope` or `access` is present, the checksum inserts, after `SPEC.md` 1.2's metadata fields and before the body, the RFC 8785 canonical JSON of `{ scope, access }` as the minting origin set them (`access.imported` excluded), followed by `0x0A`. Those values travel unchanged: a receiver moves them under `access.imported` (rule 1) and every later exporter covers the same values, so the checksum verifies at every hop; a receiver's own `scope` and `access` are outside it.
6. **Grant lists travel in the manifest** (`SPEC.md` 4.1), once per space with a version, never on each memory, and a receiver never creates local grants from them on its own.

These fields are a label and a duty on conforming receivers; they do not protect a memory from a store that ignores them.

### 5.3 The function set

These optional functions sit **on top of** Part 4's core runtime surface (`remember`, `recall`, `lookup`, `delete`, `forget`, and optional `observe` and `decorate`); they do not replace Part 4. They add space administration (`promote`, `demote`, `grant`, `revoke`, `get_policy`, `set_policy`) and optional multi-space / cross-store coordination (`commit`, `diff`, `merge`, `list_conflicts`).

A single memory server is **not** required to standardize or expose git-like conflict resolution: per 3.2, a single server owns how it detects and manages concurrent edits internally, while multi-head conflict inspection (`merge`, `list_conflicts`) is intended for multi-space merges and cross-store replication (R-9). The administration functions are signatures first; a server MAY expose them as tools, MUST mark `grant`, `revoke`, `promote`, `demote`, `merge` and `set_policy` as destructive, and SHOULD confirm with a person before running a destructive one for an `agent` principal. Identity is the authenticated caller, never an argument. A server claiming the `functions` profile implements at least `promote` and `demote` (beside Part 4's runtime surface); all other functions below are optional and declared (4.7). The full TypeScript signatures, `get_policy` and `set_policy`, and the conformance cases for these functions are to be filed in a companion document once the direction is accepted.

| Function | Needs | What it does |
|---|---|---|
| `promote(identifiers, to, { from?, dry_run? })` | `read` on `from`; `write` on `to` to approve | a gated copy/merge up the ladder: the space's policy runs first; a caller without `write` on `to` gets `pending_review`, the same call by one who has it approves; `branched` when another head remains in `to` |
| `demote(identifiers, from, { reason? })` | `write` | takes memories out of a wider space; nothing is erased |
| `grant` / `revoke(space, principal, permission)` | `share` | a permission of 3.4 on a space; grants are not memory (5.2 rule 6) |
| `get_policy` / `set_policy(from, to, { mode?, rules? })` | `read` / `share` | one policy per ladder step: `manual`, `review` or `auto` promotion, plus plain-language rules the server judges against |
| `commit(message, { space?, identifiers? })` | `write` | optional: makes a caller's uncommitted writes visible to everyone with `read` on the space; a server MAY commit every write itself and declares `shared_memory.auto_commit` (4.7) |
| `diff(from, to, { identifiers? })` | `read` | optional: how one space or commit differs from another, `[old, new]` per field |
| `merge(from, into, { identifiers?, dry_run? })` | `read`, `write` | optional: brings revisions across spaces by the receiving rule of 3.2 |
| `list_conflicts({ space?, kind?, status? })` | `read` | optional (primarily for multi-space or synced stores): returns `[{ id, kind, space, identifier, heads?, status }]`, `kind` one of `concurrent` heads, `contradiction` (`SPEC.md` 3.2), unexpected `access`, a `promotion` awaiting review, or `forget` (a tombstone awaiting a holder of `forget` in `space`); `status` one of `open`, `resolved` |

**Multi-space `forget`.** `forget` is a core Part 4 call (4.4). Under shared memory, it erases immediately in every space where the caller holds `forget`; in spaces where the memory also exists and the caller lacks `forget`, the call returns `outcome: "pending"` (and, if implemented, appears under `list_conflicts` with kind `forget`) until a holder of `forget` in that space approves.

Where a multi-space or synced store surfaces concurrent heads, there is no separate resolve function: a conflict is resolved by a `remember` whose `supersedes` names every head (3.2), or by `grant`, `revoke`, `promote`, `demote` or `forget`, each closing a conflict of its kind.

### 5.4 Demo

The store commits every write itself (`auto_commit`), so no `commit` calls are shown.

```text
Admin   grant("team:paper", "user:jordan", "write"); grant("team:paper", "user:sam", "write")
Jordan  remember("Section 3 uses the 2025 dataset, n=412")          r1 in user:jordan
Sam     recall("sample size")                                       nothing; Jordan's space is private
Jordan  promote([claim], "team:paper")                              promoted
Sam     recall("sample size")                                       the claim, from team:paper
Sam     remember("n=398 after exclusions", { identifier: claim, supersedes: [r1], space: "team:paper" })   r2a
Jordan  remember("n=412, two sites", { identifier: claim, supersedes: [r1] })                              r2b
Jordan  promote([claim], "team:paper")                              branched: two heads in team:paper
Either  list_conflicts({ space: "team:paper" }); recall("sample size")   one concurrent conflict; both heads, one conflict id
Sam     remember("n=398 after exclusions, two sites", { identifier: claim, supersedes: [r2a, r2b], space: "team:paper" })
Jordan  forget(claim, "user_request")                               erased where Jordan holds forget; tombstone kept
```

Exported and re-imported, the memories follow 5.2 rule 1: they land in the importer's own space until an administrator approves a mapping.

## Part 6. Bindings (guidance)

### 6.1 Tools and interceptors

- `remember`, `recall`, `lookup`, `delete` and `forget` as tools with the schemas of Part 4; `lookup`, `delete` and `forget` MAY be omitted from the list the agent sees (`harness-only`, 4.3, 4.4). If `forget` is exposed as an agent tool, it MUST be marked destructive and ask a person before running.
- `observe` as a non-blocking interceptor that only observes; `decorate` as a blocking interceptor on user turns that may attach memories and fails open. The interceptors are named `observe` and `decorate`, nothing else.
- The destructive administration functions of 5.3 as tools are marked destructive in the binding's own way and ask a person before running.

### 6.2 Harness hooks, CLI, HTTP

The same Part 4 calls as functions, subcommands or endpoints. A harness exposes hooks, a CLI or a tool protocol; an implementation targets whichever its harness has, and the shapes of Part 4 do not change.

### 6.3 Store-to-store sync

The [store-to-store sync draft](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/42) is the sync binding: stores push and pull revisions and tombstones directly, in the background, while agents keep using their own store's runtime surface. It uses the identity, `rev` graph (`supersedes` plus `ancestors`), receiving rule and forget tombstone of Part 3 and adds one thing of its own: a loop-prevention step between the first and second steps of the receiving rule for unattended automatic edits (`auto`, `auto_edits_allowed`), which stays sync-only. Nothing in Part 4 is required of a sync peer, and nothing in the sync draft is required of a runtime server; a system MAY claim both.

A bridge server is an implementation pattern on this binding, not a protocol element: a store that speaks each well-known vendor's native memory format on one side and this binding on the other, so vendors who do not sync can still be reached. It belongs in a reference implementation, maintained in one place.

### 6.4 Federation

A federation layer fans `recall` out to several servers that implement Part 4 and merges the lists; identity passes through to each server unchanged (`SPEC.md` Part 6), each server enforces its own access before an object crosses, and the layer MUST NOT widen access. With the shape of `recall` fixed, a federation layer needs no further recall interface from the protocol. The federation binding of `SPEC.md` Part 6 (upload, search, read, delete, capability) stands: its `search` takes 4.2's request and returns 4.2's response, its `read` is 4.3, its `delete` aligns with 4.4, and this replaces the federation `search` response shape for servers that claim both; upload remains that binding's.

## Part 7. Conformance

| Profile | Requires |
|---|---|
| **runtime** | `identifier` and `rev` as 1.1 defines them, the trust boundary of 1.2, and Part 3; the memory object shape of 4.0; `remember` and `recall` in the suggested signatures of 4.1 and 4.2 or declared variants that keep 4.0 and 1.2; `lookup` (4.3); optional `delete` and `forget` in 4.4's shape when implemented; a capability declaration where the binding carries one (4.7) |
| **runtime + passive** | runtime, plus `observe` or `decorate` (4.6) |
| **shared memory** | runtime, plus either endpoint-per-space (5.1) or the fields and rules of 5.2 with the functions of 5.3; a system whose memories cross a store boundary SHOULD carry the fields of 5.2 |
| **sync** | the sync draft's Reader, Peer or Server level (6.3) |

`consent` and `risk` (1.1) are optional in every profile.

## Part 8. Open questions

- **R-1.** `access.promotion.status` is a status field, whereas `SPEC.md` carries no standard `status` field. Proposed: the exception, since a receiver cannot derive it once the memory has left the store.
- **R-2.** A withdrawal travels and erases nothing; the sync binding sends only forgets. Either it gains withdrawals or cross-store demotion is left to forget.
- **R-3.** Whether an agent may hold the administration functions at all. Proposed: a server MAY expose them with confirmation, as 5.3 states; the stricter reading refuses them to `agent` principals.
- **R-4.** Batching through the manifest as the step from the runtime toward sync: which manifest fields a runtime server emits so that a sync peer can pick up its changes without a second write path.
- **R-5.** Whether the harness and the memory system negotiate the session's participants before the first write (a handshake), or the hint of 3.3 is enough.
- **R-6.** Whether the fields of 5.2 are ever required, or stay a SHOULD for memories that cross a store boundary, given the position that access control belongs beside the memory.
- **R-7.** `risk` across a store boundary: whether a receiver keeps the exporter's value beside its own, as `access.imported` does for `access`, or replaces it with its own assessment.
- **R-8.** Whether `risk_assessed` in the capability declaration (4.7) is enough for a caller to tell an unassessed `none` from an assessed one, or `risk` should be absent when not assessed.
- **R-9.** Whether conflict-resolution functions (`commit`, `diff`, `merge`, `list_conflicts`) belong in the shared-memory runtime profile at all, or should stay scoped strictly to cross-store sync and multi-space coordination while single servers manage conflicts internally.

## Appendix A. Sources

This proposal draws on the exchange-and-runtime working group's discussion: a note to the group of 2026-12-02 on which runtime to standardize first, and the calls of 2026-11-12, 2026-12-03 and 2026-12-04. Where the group leaned one way, the body states it as a proposal rather than attributing it; every unattributed position is the author's. The per-person record is not kept in this document.

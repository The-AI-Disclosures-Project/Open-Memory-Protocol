# Open Memory Protocol: Runtime and Shared Memory (unified proposal)

**Proposal, 2026-12-06.** Vasilije Markovic (Cognee), with the text of Gabe Goodhart's runtime draft (PR #44) and Cognee's shared-memory proposal (PR #43) folded into one document, following Sruly Rosenblat's 2026-12-02 note to the working group on which runtime to standardize first and the 2026-12-03 call. It proposes to supersede #43 and #44 as separate drafts. Sruly's store-to-store sync draft (PR #42) stays its own document and is referenced here as the Option B binding, which is the author's framing. Not an adopted OMP standard. Companions: [SPEC.md](../../SPEC.md) (the memory object, v0.6), [agreed decisions](2026-11-09-working-spec-v0.6-decisions.md), [open questions and record](2026-11-09-working-spec-v0.6-notes.md), [threat model](2026-10-14-threat-model.md).

**How to read.** MUST, SHOULD and MAY are RFC 2119 keywords and every one of them is a proposal. **[call]** marks what the 2026-12-03 call leaned to, with the person where one position was not shared; **[note]** marks Sruly's 2026-12-02 note; everything else is the author's. A mark at the end of a paragraph covers it; a mark inside one covers its sentence. Section numbers such as 3.6.2 and ids such as U-11 refer to SPEC.md. The lean the call set for this document: few MUSTs and many optionals (Vasilije), guide rather than restrict (Gabe), binding signatures as guidance rather than spec. The MUSTs here sit in Part 1, the trust boundary and the three call shapes; count the rest against that lean.

## 0. The shape of the decision

The call leaned to the answer Sruly's note proposed: standardize the **agent runtime first (Option A)**, and build **store-to-store sync (Option B, PR #42)** on the same building blocks rather than as a competing track. Carman's hybrid is the structure of this document: agree the blocks both options need, then do A, with batching through the manifest as the step toward B. [call] Nobody withdrew a draft and nothing was adopted; Gabe's list at the end of the call was offered as tentative decisions to smith into words, which is what this document tries to be.

Sruly's Option A names three things: messages sent to the memory server as they arrive, memories injected into the model's context, and explicit saves. [note] This document makes the first two the optional passive profile (Part 6), since Gabe's draft recommends their fields without standardizing harness internals; that narrowing is the author's.

| Layer | Where | What it standardizes | Status |
|---|---|---|---|
| Memory object | SPEC.md | the record: fields, tiers, lifecycle, exchange | editors' draft v0.6 |
| Building blocks | Part 1 | identity, revisions, provenance on write, deletion, the trust boundary | proposed; shared by every surface below |
| Runtime surface (A) | Parts 2 and 3 | the shape of a memory at `remember` and `recall` time, `lookup`, the passive surfaces, the capability declaration | proposed; the spec part |
| Shared memory | Part 4 | permission at the connection or on the object; the function set | proposed; optional profile |
| Bindings | Part 5 and PR #42 | MCP, harness hooks, CLI/HTTP; store-to-store sync; federation; a bridge server | guidance, except PR #42 for sync peers |

What is spec and what is guidance follows the call: the shape of the memory crossing a runtime surface, the required/optional split, and the fields an agent may never set are spec; tool names, interceptor descriptors and endpoint paths are guidance. [call]

## Part 1. Building blocks

### 1.1 Identity

- `identifier` MUST be a UUID (RFC 9562) for every memory minted through a runtime surface. [call] It MUST NOT be derived from `path`, `title` or content (PR #42 §3.1): two stores that each name a memory `MEMORY.md` collide the moment they share. SPEC.md 1.3 says RECOMMENDED; this raises it to MUST for runtime-created memories.
- `origin` plus `identifier` is the global key (SPEC.md 1.3, I-8). An identifier is unique within its origin; the origin qualifier makes it unique across a federation. [call] Gabe placed how an identifier binds to an agent with the administration surface (Part 4).
- A receiver keeps a memory's `identifier` and, where it addresses it locally by another, keeps the mapping (I-8).

### 1.2 Revisions

- A revision is one immutable version of one memory, identified by `(origin, identifier, rev)`. `rev` is an opaque, non-empty string unique within the memory, never reused; a hash over the revision and its parents, or a random unique id, is RECOMMENDED (PR #42 §3.2). `rev` is outside the checksum (U-1); a hashed `rev` MAY cover it.
- A revision names the revisions it replaces with self-targeting `supersedes` links (`target` = the memory's own `identifier`, `rev` = the parent's). An initial revision has none, an ordinary one has one, a resolution has two or more. This is PR #42 §3.2 and it is how every surface in this document orders edits. Wall-clock time and arrival order MUST NOT decide order.
- `version` (SPEC.md I-4) stays optional and informational: a store MAY carry it for display or audit and sync preserves it untouched. The comparator question of I-4 does not arise on a runtime surface.
- A **head** is a revision no held revision supersedes. **Receiving rule.** Whatever surface a revision arrives by, the store applies, per space where it has spaces (Part 4), PR #42 §3.3 in order: forgotten (a tombstone covers it) → already held → stale (superseded by a current head) → apply. When the new revision supersedes no current head and none supersedes it, both stay heads, the store records a **conflict** with an opaque id, and reports it. A store MUST keep every concurrent head and MUST NOT pick a side on its own; resolution is a new revision whose `supersedes` names every head. [note: conflicts are listed, how a server detects or resolves them stays with implementations; PR #42 §3.4, PR #43 §3] PR #42 adds a step between the first and second for unattended automatic edits (`auto`, `auto_edits_allowed`) and an `ancestors` list on each revision; both are sync-only and a runtime surface need not carry them.

### 1.3 Provenance on write

- The agent never authors `provenance`. The harness is the source of truth for who is in the session; the memory system is responsible for the record. [call: Gabe] Gabe also raised a handshake between harness and memory system that agrees the session's participants and their kinds up front; this document leaves that to the binding (R-5).
- A write through a runtime surface MAY carry a **provenance hint**: `[{ id, contribution }]`, `contribution` one of `instructed`, `approved`, `edited`, `id` a human principal the harness reports in the session (`SessionContext.user_id`, 2.5). The system writes each as `kind: human`, writes the calling agent as `{ kind: agent, contribution: authored }` from the authenticated principal, and drops an entry naming anyone else, listing it in `receipt.ignored`. A runtime caller MUST NOT set `accountable`, `verified`, `corrected`, `forgot` or any `kind: system` entry.
- On entry from another origin the system records `{ id: <its own origin>, kind: system, contribution: imported, at }` and keeps the exporter's entries as the exporter's claims (SPEC.md 3.5.7). The imported entry is the receiver's own record of the revision, not a new `rev`, and never goes onto a sync wire (PR #42 §4.1, no phantom edits). Provenance therefore records the previous owner and the delta each system added. [call: the author's suggestion; Gabe said he had no settled view on who authors provenance]

### 1.4 Deletion

Two operations, as in PR #40 and PR #42 §5:

| | Local delete | Forget |
|---|---|---|
| Reach | this store only | every store the tombstone reaches |
| Travels | never | in every later export, sync and merge, ignoring any selection |
| Reversible | yes | no; content erased, tombstone kept, anti-resurrection (SPEC.md 3.3.6) |
| Needs | a local action (PR #42); `write` on the space where spaces exist | `forget` |

A forget tombstone is U-10's object with `origin` and the optional `rev` of PR #42 §5.2 (`rev` present covers that revision only). Neither operation has a call in Part 2: a local delete is the store's own, and forget is exposed only through the function set of 4.3 or not at all; an agent's `remember` cannot erase. `read`, `write`, `forget` and `share` are the four permissions of this document, granted per space (4.3) or, without spaces, per store.

### 1.5 The trust boundary

Some fields are the memory system's, never the agent's. They are the ones that would let a prompt-injected agent widen access, spoof who said what, or defeat integrity checks (threat model, PR #17). The call named scopes, roles, participants and provenance; the rows for `origin`, `created_at`, `rev`, `checksum`, `protocol_version` and `session_id`, and the declared ignore-or-reject choice, are the author's. [call]

| Field | Set by | On a runtime write | On a runtime read |
|---|---|---|---|
| `scope`, `access.*` (Part 4) | the system, from the caller's identity and the destination (U-11) | MUST be ignored or the call rejected; never honoured | `scope` and `access` MUST NOT be returned (U-12); a shared-memory server MAY return the space as the routing label `space` beside the result (2.2), outside the object |
| `provenance` | the system (1.3) | only the hint of 1.3 is read | a summary MAY be shown |
| `origin`, `created_at`, `rev`, `checksum`, `protocol_version` | the system | MUST be ignored or rejected | `checksum` MUST NOT be returned; the rest MAY |
| `session_id` | the harness, where it has one | an agent-supplied value is a grouping hint only; a system MUST NOT derive access from it | not a field of the memory |
| tombstones, audit records | the system | not writable | MUST NOT be returned |

"Ignored or rejected" means one of the two, declared as `system_fields` in the capability declaration (Part 3); an ignored field is named in `receipt.ignored`, so acceptance is never silent. A dot-prefixed extension field (I-21) is stored as sent.

## Part 2. The runtime surface (Option A)

Three calls. Their request and response shapes are the same in every binding (MCP tool, harness hook, CLI, HTTP); what differs per binding is only how the call is carried.

### 2.1 `remember`

```
request
{
  "body": string,                      // required
  "media_type": string,                // default text/plain
  "body_encoding": string,             // I-17, with body
  "title": string, "tags": [string], "path": string,
  "valid_from": string, "valid_until": string,
  "links": [{ "target", "rel", "rev"?, "origin"? }],                      // I-5b, rev for version
  "evidence": [{ "ref"?, "relation", "dangling"?, "at"?, "rev"?, "origin"? }],  // U-2, rev for version
  "identifier": string,                // present: revise this memory
  "origin": string,                    // with identifier: the origin it belongs to; default the system's own
  "supersedes": [string],              // revs this write replaces; required with identifier
  "space": string,                     // Part 4; default the narrowest space the principal may write to, as the server declares it
  "session_id": string,                // an opaque string the harness owns (2.5); MUST be accepted, MAY be ignored
  "provenance_hint": [{ "id", "contribution" }],   // 1.3
  "idempotency_key": string
}
response
{
  "identifier"?: string, "rev"?: string,            // absent on rejected
  "receipt": {
    "outcome": "created" | "updated" | "branched" | "queued" | "rejected",
    "heads"?: [string],                               // on branched: every current head
    "conflict"?: string,                              // on branched: the id recall and list_conflicts show (1.2)
    "reason"?: "unknown_identifier" | "forgotten" | "stale" | "forbidden" | "invalid",   // on rejected
    "ignored"?: [string]                              // fields dropped under system_fields: ignore
  }
}
```

Rules:

- A request MAY carry only the fields above. Every other standard field of SPEC.md 1.3 is the system's and is handled by 1.5; the system assigns `identifier` (1.1), `rev`, `scope`, `provenance`, `checksum` and `created_at`, and sets or leaves absent `version`, `weight` and `use_constraints`.
- `supersedes` is the only way a `remember` names parents; the system writes each entry as a self-targeting `supersedes` link on the new revision (1.2). A `links` entry targeting the request's own `identifier` with `rel: supersedes` is handled by 1.5 like a system field.
- `identifier` with `supersedes` is a revision and lands by the receiving rule of 1.2: `updated`, or `branched` with `heads` and `conflict` when another head remains; a `supersedes` naming a rev a current head already supersedes is `rejected` with `reason: stale`; a forgotten identifier is `rejected` with `reason: forgotten`. `identifier` unknown to the system is `rejected` with `reason: unknown_identifier`, since a caller does not mint identifiers. `identifier` without `supersedes`, or `supersedes` without `identifier`, is `rejected` with `reason: invalid`. `identifier` absent creates a memory.
- A system MAY accept the write and finish it later (indexing, embedding, a review queue). It then returns `queued` at once with final `identifier` and `rev`; until the work finishes `lookup` by the caller returns the revision and `recall` need not. The call asked that the signatures say which operations are non-blocking; making `remember` one of them, with the pending write of PR #43, is the author's answer. [call]
- `body` alone is a valid request: a bare string is read as `{ "body": <string>, "media_type": "text/plain" }`.
- A repeated call by the same principal with the same `idempotency_key`, within at least 24 hours, MUST return the first result and change nothing.

### 2.2 `recall`

```
request
{
  "query": string,                     // required
  "session_id": string,                // MUST be accepted, MAY be ignored
  "spaces": [string],                  // Part 4; default every space the caller can read
  "tags": [string], "path_prefix": string,
  "created_after": string, "created_before": string, "valid_at": string,
  "limit": integer, "cursor": string,
  "shape": object                      // optional JSON Schema the caller wants each result projected into
}
response
{
  "results": [{
    "memory": { ...runtime representation (SPEC.md 3.4)..., "rev": string },
    "space"?: string, "conflict"?: string,
    "data"?: object,                   // present only when the system supports `shape`
    "score"?: number, "highlight"?: string
  }],
  "next_cursor"?: string
}
```

Rules:

- The protocol fixes the request and response shape, not the retrieval. Ranking, the retrieval algorithm and the backend (vector, graph, text) stay with the implementation and MUST NOT leak into the request: a caller never writes Cypher, SQL or a traversal here. [note; call] This replaces the first sentence of 3.6.2 for runtime surfaces: the protocol fixes the shape of `recall` and still not its ranking or retrieval. The federation `search` (U-9) is this call with its own transport.
- Results are memory objects in the runtime representation, without the fields 1.5 withholds on read, plus `rev`. Results exclude superseded revisions and memories not valid at `valid_at`, or now when it is absent (3.3.4). A memory with unresolved heads is returned once per head, each carrying the same `conflict` id: the opaque string the store assigned when it recorded the branch (1.2), the id `remember` returned on `branched` and `list_conflicts` lists (4.3). A memory linked `contradicts` (I-23a) is a different memory and gets no conflict id here.
- `shape` is the structured-output parameter the author raised on the call: a system that supports it declares so and returns `data` conforming to the schema beside the memory; one that does not MUST ignore the field. The memory object itself is never reshaped. The author's own caution applies: do not adopt an LLM API's structured-output format (OpenAI's) as the mechanism, since it is designed for a model call, changes often and is limiting; a plain JSON Schema is proposed because it is tied to no vendor. [call: raised by the author, not discussed further]
- Any further parameter is implementation-defined, declared in the capability declaration, and MUST NOT carry a query language or traversal. Implementations SHOULD NOT add a parameter whose meaning overlaps one above under another name.

### 2.3 `lookup`

```
request  { "identifier": string, "rev"?: string, "origin"?: string }
response { "memories": [{ "memory": { ...runtime representation..., "rev": string }, "conflict"?: string }] }
         or not_found | unavailable
```

- Exact read by identity, for following `links` and `evidence`, reading back a memory `remember` created, and reading a pinned revision. It MUST NOT rank, substitute, follow links or expand stubs. A system MUST implement it, though it MAY keep it off the agent's tool list and expose it only to the harness or SDK. [call: Gabe]
- `rev` present returns that revision; `rev` absent returns the current head, one entry per head when several exist. A forgotten identifier is `not_found`. An unauthorized lookup is `not_found`, never a distinguishable error.
- Validity is not filtered: a link may point at an expired memory, and the caller sees `valid_until`.

### 2.4 Blocking and latency

| Call | On the agent's turn | Note |
|---|---|---|
| `remember` | only until the system accepts it; `queued` returns at once | the work behind it is asynchronous |
| `recall`, `lookup` | yes | latency is the implementation's; the protocol sets no budget |
| `observe` (2.5) | never | side effects only |
| `decorate` (2.5) | yes, behind a deadline the harness sets; fails open | an enhancement, never a gate |

Maciej (ElevenLabs) asked whether the protocol can guarantee low latency for voice, where recall runs inside the turn. The answer on the call was that it cannot: latency is the implementation's innovation surface (Gabe), most implementations will be too slow for that use and callers will pick the fast ones (Vasilije). What the protocol can do is say which operations are off the agent's turn, which the table does. [call]

### 2.5 Passive surfaces: `observe` and `decorate`

Guidance, from PR #44 Parts 4 and 5. A memory system that watches a session does so through two interceptors the harness invokes around each turn; neither is required.

- **`observe(turn, session) → none`.** Runs after a turn, never blocks it, and creates memories as side effects through the system's own `remember` path with provenance per 1.3, the agent being `session.agent_id` (`kind: agent, contribution: authored`); a human who confirms or edits adds `instructed`, `edited` or `approved`. It SHOULD skip small talk, transient output and content the system already holds. Its name is *observe*, not *audit*: functionally the same as SEP-2624's audit mode, semantically different. [call: Gabe]
- **`decorate(turn, session) → { turn, memories: [{ memory, reason, score? }] }`.** Runs before the agent sees a turn and attaches relevant memories, in the runtime representation, with a reason each. It MUST NOT return a memory that `recall` would not return for the same principal and `session_id`, SHOULD return nothing for turns that need nothing, and fails open: a timeout or error lets the turn through undecorated.

RECOMMENDED fields: `Turn { role, content, turn_number?, timestamp? }`; `SessionContext { session_id, user_id, agent_id, project_id?, origin }`. The harness, not the agent, supplies both; the memory scope is derived by the system (U-11), never passed in.

## Part 3. Capability declaration

A system that claims a profile of Part 6 MUST declare what it implements, in a JSON object the binding carries (an MCP server's instructions, an HTTP `GET /omp/info`, a CLI `info` command):

```json
{
  "protocol_version": "0.6",
  "runtime": {
    "calls": { "remember": true, "recall": true, "lookup": "harness-only", "observe": false, "decorate": true },
    "bindings": ["mcp", "http"],
    "system_fields": "reject",
    "recall": { "shape": false, "extra_parameters": ["language"] },
    "async_remember": true
  },
  "shared_memory": { "profile": "endpoint-per-space", "auto_commit": true },
  "sync": { "profile": "peer" }
}
```

`calls.*` is `true`, `false` or `"harness-only"`, `lookup` never `false`; `system_fields` is `"ignore"` or `"reject"` (1.5); `async_remember` says `queued` can be returned; `shared_memory.profile` is `"endpoint-per-space"` or `"functions"` and `auto_commit` says the server commits every write itself (4.3); `sync.profile` is PR #42's `reader`, `peer` or `server`.

## Part 4. Shared memory (optional profile)

The call did not defer this: Gabe proposed parking the administration surface until the runtime surface is settled, Vasilije objected that permissioning is the first question buyers ask, and Gabe agreed. [call] On the form it split: Vasilije, optional fields on the object with the mechanism left to implementers; Sruly, permissions at the URL or connection level and not as a field in the memory; Taylor, in the spec but beside the memory like a database's RBAC, not inside it. This part offers both, with the connection-level form as the floor and the fields above it for memories that cross a store boundary; whether the fields are ever required is R-6. That the agent does not hold the administration functions by default is PR #43 R-5.

### 4.1 Model

| Term | Meaning |
|---|---|
| **Space** | A named line of history inside one store, and the unit access is granted on: `agent:…`, `user:…`, `team:…`, `org:…`. Git: a branch |
| **Ladder** | agent → user → team → org, narrow to wide |
| **Head** | The head (1.2) a space serves for a memory; the same memory MAY have one head per space |
| **Promotion** | A gated copy of memories from a narrower space to a wider one |

**Endpoint-per-space.** A space MAY be nothing more than an endpoint: `…/omp/user/jordan` and `…/omp/team/paper` are two spaces, and OAuth decides who reaches which. [note; call: Sruly] A system that offers one endpoint per space, with `remember`, `recall` and `lookup` on each, claims the profile without implementing any function of 4.3 and without the fields of 4.2, since in this reading the permission lives at the connection, not on the memory.

### 4.2 Permission on the object

Functions bind only the server they run on; after an export the object is all that arrives (PR #43). A system whose memories cross a store boundary SHOULD carry these fields, interchange only and set by the server, never the agent (1.5):

| Field | Meaning |
|---|---|
| `scope` | existing field (a list, SPEC.md 1.3); under this profile one entry, the space the memory is served in |
| `access.owner` | the principal who decides how it is shared |
| `access.promotion` | `{ status, from, by, at }`, `status` one of `private`, `proposed`, `promoted` |
| `access.acl` | `{ ref, version }`: the space's grant list at the origin and the version that applied at export |
| `access.imported` | set by a receiver: `{ scope, owner, promotion, acl }` as the exporter claimed them, kept unchanged |

With `provenance` and `updated_at` these are the five fields the 2026-11-12 call asked for.

Rules:

1. **Narrow-only.** Imported `scope` and `access` are claims. They can restrict where a memory is served and never widen it. An imported memory enters the importer's own space as `private` and reaches a wider space only by a local `promote` or a mapping a local administrator approved beforehand.
2. **Principals do not match by name.** A principal or scope belongs to the export's `origin`; the receiver maps it to its own and reports the mapping. A matching name or email is never a mapping.
3. **Derived memories stay narrow.** A derived memory goes no wider than its narrowest input. A link the reader cannot follow is emitted as `dangling: true` with no `ref`.
4. **Narrowing travels.** A `demote` produces a withdrawal, `{ withdrawal: true, origin, identifier, space, at, by }`, which travels like a tombstone, erases nothing, and makes receivers stop serving their copy in that space. A `revoke` raises the grant list's version and receivers apply the higher one.
5. **The exporter's `scope` and `access` are covered by the checksum**: after the U-1 fields and before the body, the canonical JSON (RFC 8785) of `{ scope, access }` followed by `0x0A`. A receiver verifies against the exporter's values, keeps them unchanged under `access.imported`, and its own `scope` and `access` are outside the checksum.
6. **Grant lists travel in the manifest**, once per space with a version, never on each memory, and a receiver never creates local grants from them on its own.

These fields are a label and a duty on conforming receivers; they do not protect a memory from a store that ignores them (PR #43 §2). Taylor's point on the call cuts the other way and is recorded here: access control belongs beside the memory, like a database's RBAC, not inside it, and once a memory egresses a store its controls no longer reach it. The fields are kept because after an export the object is all that arrives; they carry claims, never grants (rule 1). [call: Taylor's analogy; the reading is the author's]

### 4.3 The function set (optional)

PR #43 splits these into agent functions (`commit`, `diff`, beside `remember` and `recall` of Part 2) and administration functions (`merge`, `list_conflicts`, `grant`, `revoke`, `promote`, `demote`, `forget`, `get_policy`, `set_policy`). The administration functions are signatures first; a server MAY expose them as tools, MUST mark `forget`, `demote`, `revoke`, `merge` and `set_policy` as destructive, and SHOULD confirm with a person before running a destructive one for an `agent` principal. Identity is the authenticated caller, never an argument. A server claiming the functions implements at least `list_conflicts`, `promote`, `demote` and `forget`; the rest are optional and declared. PR #43 has the short form of the signatures and the launch demo; the full TypeScript signatures, `get_policy` and `set_policy`, and thirteen conformance cases are in the author's longer draft, to be filed beside this document once the direction is accepted.

| Function | Needs | What it does |
|---|---|---|
| `commit(message, { space?, identifiers? })` | `write` | makes a caller's uncommitted writes visible to everyone with `read` on the space; a server MAY commit every write itself and declares `shared_memory.auto_commit` |
| `diff(from, to, { identifiers? })` | `read` | how one space or commit differs from another, `[old, new]` per field |
| `merge(from, into, { identifiers?, dry_run? })` | `read`, `write` | brings revisions into a space by the receiving rule of 1.2; never picks a side, reports conflicts |
| `list_conflicts({ space?, kind?, status? })` | `read` | returns `[{ id, kind, space, identifier, heads?, status }]`, `id` the `conflict` id of 2.1 and 2.2; `kind` is `concurrent` heads, `contradiction` (I-23a), unexpected `access`, or a `promotion` awaiting review |
| `grant` / `revoke(space, principal, permission)` | `share` | `read`, `write`, `forget` or `share` on a space; grants are not memory and never export as memory |
| `promote(identifiers, to, { from?, dry_run? })` | `read` on `from`; `write` on `to` to approve | a merge up the ladder with a gate: the space's policy runs first; a caller without `write` on `to` gets `pending_review`, the same call by one who has it approves; `branched` when another head remains in `to` |
| `demote(identifiers, from, { reason? })` | `write` | takes memories out of a wider space; nothing is erased |
| `forget(identifier, reason, { rev? })`, `reason` per U-10 | `forget` | true deletion (1.4) in every space where the caller holds `forget`; for the others it is listed by `list_conflicts` for a holder of `forget` there, and the content stays served until one approves |
| `get_policy` / `set_policy(from, to, { mode?, rules? })` | `read` / `share` | one policy per ladder step: `manual`, `review` or `auto` promotion, plus plain-language rules the server judges against |

There is no resolve function: a conflict is resolved by a `remember` whose `supersedes` names every head, or by `grant`, `revoke`, `promote` or `demote`. How a server detects conflicts and unexpected access is its own; the protocol requires only that they are listed.

### 4.4 The launch demo

The store in this demo commits every write itself (`auto_commit`), so no `commit` calls are shown.

```text
Admin   grant("team:paper", "user:sam", "write")
Jordan  remember("Section 3 uses the 2025 dataset, n=412")          r1 in user:jordan
Sam     recall("sample size")                                       nothing; Jordan's space is private
Jordan  promote([claim], "team:paper")                              promoted
Sam     recall("sample size")                                       the claim, from team:paper
Sam     remember("n=398 after exclusions", { identifier: claim, supersedes: [r1], space: "team:paper" })   r2a
Jordan  remember("n=412, two sites", { identifier: claim, supersedes: [r1] })                              r2b
Jordan  promote([claim], "team:paper")                              branched: two heads in team:paper
Either  list_conflicts({ space: "team:paper" })                     one concurrent conflict, both heads
Either  recall("sample size")                                       both heads, one conflict id
Sam     remember("n=398 after exclusions, two sites", { identifier: claim, supersedes: [r2a, r2b], space: "team:paper" })
Jordan  forget(claim, "user_request")                               erased where Jordan holds forget; tombstone kept
```

Exporting `team:paper` to another product lands the memories in the importer's own space there (rule 1) until an administrator approves a mapping; importing them back restores them to `team:paper`.

## Part 5. Bindings (guidance)

### 5.1 MCP

- `remember`, `recall` and `lookup` as tools with the schemas of Part 2; `lookup` MAY be omitted from the list the agent sees.
- `observe` as an interceptor of type `validation`, `mode: audit` (the SEP-2624 value; `observe` is this document's name for it), `failOpen: true`; `decorate` as an interceptor of type `mutation` on user turns, `mode: active`, `failOpen: true`.
- Administration functions as tools carry `destructiveHint` and use elicitation for a person's decision.

### 5.2 Harness hooks, CLI, HTTP

The same three calls as functions, subcommands or endpoints. Claude Code and similar harnesses expose hooks, a CLI or MCP [note]; an implementation targets whichever its harness has, and the shapes do not change. [call: binding signatures are guidance, not spec]

### 5.3 Store-to-store sync (Option B)

[PR #42](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/42) is the sync binding: stores push and pull revisions and tombstones directly, in the background, while agents keep using their own store's runtime surface. It uses the identity, `rev` graph, receiving rule and forget tombstone of Part 1 and adds its own loop-prevention step and `ancestors`. Nothing in Part 2 is required of a sync peer, and nothing in PR #42 is required of a runtime server; a system MAY claim both.

A **bridge server**, Gabe's reply to Sruly's note, is an implementation pattern on this binding, not a protocol element: a store that speaks each well-known vendor's native memory format on one side and this binding on the other, so vendors who do not sync can still be reached. Gabe offered it as the answer to B's main cost, that every vendor must sign on, so it is also why B stays on the table as a binding rather than being dropped. It belongs in a reference implementation, maintained in one place.

### 5.4 Federation

A federation layer fans `recall` out to several servers that implement Part 2 and merges the lists; identity passes through to each server unchanged (SPEC.md 3.6.4), each server enforces its own access before an object crosses, and the layer MUST NOT widen access (U-11). With the shape of `recall` fixed, a federation layer needs no further recall interface from the protocol, Sruly's reason for standardizing the runtime first. [note; call] The federation binding of SPEC.md 3.6.4 (upload, search, read, delete, capability) stands: `search` and `read` there are the `recall` and `lookup` of Part 2, and upload and delete remain that binding's.

## Part 6. Conformance

| Profile | Requires |
|---|---|
| **runtime** | Part 1; `remember`, `recall`, `lookup` of Part 2; a capability declaration where the binding carries one (Part 3) |
| **runtime + passive** | runtime, plus `observe` or `decorate` as described in 2.5 |
| **shared memory** | runtime, plus either endpoint-per-space (4.1), which needs no field of 4.2 on the object, or the fields and rules of 4.2 with the functions of 4.3; a system that exports memories across a store boundary SHOULD carry 4.2 |
| **sync** | PR #42's Reader, Peer or Server level |

## Part 7. What this supersedes and how it lands

| Document | Lands as |
|---|---|
| PR #44 (Gabe, runtime draft) | Parts 1.3, 1.5, 2 and 5.1; the `open-memory-observe` plug-in point named `observe` (its SEP descriptor keeps `mode: audit`); the passive creation surface stays an observer with side effects, as PR #44 §4.2 has it (its §5.6 and Appendix B still show the older form that returns a MemoryRequest); `lookup` kept required; `memory_scope` leaves `SessionContext` (the system derives it, U-11); `lookup`, links and the update path pin revisions by `rev` instead of `version` plus comparator, and a lookup with several heads returns each; `created_at` and `protocol_version` MAY be shown (1.5); receipts per 2.1 |
| PR #43 (Vasilije, shared memory) | Part 4; `recall` and `remember` fold into Part 2; endpoint-per-space added as the floor, needing no fields; the function set made optional; `commit` and `diff` kept as agent functions |
| PR #42 (Sruly, sync) | unchanged; referenced as the Option B binding; its `rev` graph and receiving rule adopted for all surfaces in 1.2 |
| PR #40 (tombstone record), PR #46 (receipts) | 1.4 and the receipts of 2.1 follow whichever text lands in SPEC.md |

Changes this implies for SPEC.md, to be proposed as v0.7 items once the group accepts the direction:

- UUID as MUST for runtime-minted identifiers (1.1), and the U-15 markdown stores minting a UUID in the sidecar for each file they serve at runtime.
- `rev` as a standard field and the pin on `links` (I-5b) and `evidence` (U-2) in place of `version`; `version` informational; U-5, U-6 and U-14 keyed on `rev` (1.2).
- An exception to the agreed 3.6.2: the runtime surface fixes the request and response shape of `recall` (2.2) while leaving ranking and retrieval to the implementation; U-9's `search` defined as 2.2's `recall`; 3.6.2 stands for every other surface.
- The receipt outcomes of 2.1 in 3.5.4.
- The `access` fields, the withdrawal record and the checksum coverage of 4.2.
- The trust-boundary table of 1.5 as the normative reading of U-11 and U-12.

**For the sprint.** Six questions, each a yes or no:

1. A first, B as a binding, on the shared blocks of Part 1.
2. UUIDs required for runtime-minted memories.
3. `rev` plus `supersedes` as the revision order on every surface; `version` informational.
4. The trust-boundary table of 1.5 as written.
5. A basic `recall` shape (2.2) as the runtime's own call, as an exception to 3.6.2.
6. Shared memory as an optional profile with endpoint-per-space (no fields on the object) as its floor and the 4.2 fields plus the function set above it.

## Part 8. Open questions

- **R-1.** `access.promotion.status` is a status field and I-14 proposes none is standard. Proposed: the exception, since a receiver cannot derive it once the memory has left the store.
- **R-2.** A withdrawal travels and erases nothing; PR #42 sends only forgets. Either #42 gains withdrawals or cross-store demotion is left to forget.
- **R-3.** Whether an agent may hold the administration functions at all. Proposed: a server MAY expose them with confirmation; the stricter reading refuses them to `agent` principals.
- **R-4.** Carman's "batching through the manifest" as the step from A toward B: which manifest fields a runtime server emits so that a sync peer can pick up its changes without a second write path.
- **R-5.** Whether the harness and the memory system negotiate the session's participants before the first write (Gabe's handshake), or the hint of 1.3 is enough.
- **R-6.** Whether the fields of 4.2 are ever required, or stay a SHOULD for memories that cross a store boundary, given Sruly's and Taylor's position that access control belongs beside the memory.

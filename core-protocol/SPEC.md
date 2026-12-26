# Open Memory Protocol: The Memory Object

**Editors' draft v0.6.1, 2026-11-25.**

This document is the top-level specification for the Open Memory Protocol (OMP), covering the minimal accepted core across **Exchange**, **Runtime**, and optional **Shared Memory / Admin** surfaces, with detailed per-area specifications linked as they are adopted. Open proposals are tracked as GitHub issues and pull requests.

## Part 1. The memory object

### 1.1 What is a memory object

Memory in the Open Memory Protocol is defined as a **body** plus **metadata**. The body is the part of the memory that contains information for the agent about the past. The metadata holds additional information alongside the body that defines how the agent and other memory systems can use the memory. It also helps the memory systems keep track of provenance and versioning, linking memories to each other, and controlling who can access them.

We do not enforce the size of a memory: it can be anything from a single fact to an entire document, and every field in 1.2 MUST work at any size. A receiving system MAY refactor, split, or merge an imported memory to fit its own format.

**Body Format**

The `body` MUST be a UTF-8 string, never a nested object. Structured formats such as JSON or XML are carried as serialized strings, with `media_type` declaring how to interpret them (for example `application/json`, `application/xml`, or `text/plain`).

Content whose bytes are not UTF-8 text, such as images or audio, MUST be carried either inline as a base64-encoded string with `body_encoding: base64`, or by reference as a stub: `stub: true`, `media_type` set to the content's own type, `body_uri` pointing to where the full content can be fetched, and `body` empty or a summary. Implementations are not required to interpret every media type.

Large text documents MAY also be carried as stubs using `stub: true` and an optional `body_uri` instead of inline text.

### 1.2 Field table

The table defines every standardized field within the Open Memory Protocol. Future versions of the protocol will aim to officially adopt commonly used extension fields.

Each field has one of four tiers, adopted as the v0.6 baseline:

- **required** (`identifier`, `rev`, `media_type`, `created_at`, `body`): carried by every memory.
- **audit-required** (`checksum`, `provenance`, plus `derived_from` or `supported_by` `links` for derived memories): required in the audit profile (Part 6) and optional otherwise.
- **ACL-required** (`scope`): required where access control applies; multi-user scoping, `access.*` permission fields, and the optional shared-memory profile are defined in the runtime and shared-memory specification.
- **optional** (all other fields): may be omitted in every profile.

| Field | Type | Tier | Definition |
|---|---|---|---|
| `identifier` | string | required | Identifies the memory within its origin system. MUST be a UUID (RFC 9562) written in lowercase. Each `identifier` (or `identifier` and `rev` combination) MUST be unique within the memory system. |
| `rev` | string | required | An opaque, non-empty identifier for this exact revision of the memory, unique within `(origin, identifier)` and never reused (3.3.1). |
| `ancestors` | list of strings | optional | Bounded, nearest-first list of earlier `rev` strings reachable through self-targeting `supersedes` links, so revision ordering survives dropped middle revisions (3.3.1). Omitted at runtime. |
| `path` | string | optional | Where the memory sits in the origin store, as a relative path with `/` separators, for example `team/preferences/status.md`. A receiver MAY rebuild folder structure from it. |
| `title` | string | optional | A human-readable label. May duplicate the body for fact-sized memories. |
| `protocol_version` | string | optional | The version of this protocol the memory was written in. A receiver MUST import a memory whose `protocol_version` it does not recognise, and preserve the field. |
| `media_type` | string | required | The media type of the body. MUST be a valid MIME type. All systems SHOULD support `text/plain` and `text/markdown`, and MAY support any other valid MIME type. |
| `stub` | boolean | optional | `true` when the body is a summary or pointer and the full body may be fetched. |
| `body_uri` | string (URI) | optional | Where the full body can be fetched when `stub` is `true`. |
| `body_encoding` | string | optional | How the body string is encoded. `base64` for non-text content; absent for text. |
| `tags` | list of strings | optional | Semantic tags, free-form or from a vocabulary declared elsewhere. |
| `scope` | list of strings | ACL-required | A list of scopes the user or agent needs to access memory. Interchange only; optional `access.*` permission fields are defined in the shared-memory profile. |
| `created_at` | ISO 8601 timestamp | required | When the system recorded the memory. |
| `valid_from` | ISO 8601 timestamp | optional | When the claim became true in the world. |
| `valid_until` | ISO 8601 timestamp | optional | When the claim stops being true. MAY be in the future. |
| `version` | number or string | optional | An informational revision label for display or audit. It does not decide revision order; `rev` and `supersedes` do (3.3.1). |
| `updated_at` | ISO 8601 timestamp | optional | When this revision was written. |
| `checksum` | string | audit-required | An integrity hash of the metadata-covered fields plus the body. |
| `provenance` | list of contributors | audit-required | Everyone and everything that contributed to the memory (3.1). |
| `links` | list of link objects | optional | References to other memories or external sources, including supporting evidence, lineage, and supersession (3.2). |
| `weight` | float | optional | A relative ordering of importance among memories from one `origin` (4.1). Values from different origins are not comparable. A receiving system MAY interpret `weight` however it wants. |
| `body` | string | required | The content of the memory, in the format `media_type` declares. A UTF-8 string (1.1). |


`checksum` is computed over the UTF-8 bytes of `identifier`, `version` (if present, as its string or shortest round-trip decimal representation, for example `2` or `2.5`), `created_at`, `updated_at` (if present) and `media_type`, each followed by a newline (`0x0A`), then the body bytes — decoded first if `body_encoding` is set, or the UTF-8 bytes of the body string as carried for a by-reference stub. `rev` and `ancestors` sit outside `checksum` (a hashed `rev` MAY cover `checksum`). Its value is `algorithm:hex`; implementations MUST support `sha256`.

Implementations MAY add fields. Unknown fields MUST be preserved on export and MUST NOT change the meaning of standard fields.

`identifier`, `origin` and a link's `target` compare as exact UTF-8 strings. A receiver MUST NOT fold case, trim whitespace or apply Unicode normalization before comparing.

### 1.3 Example memory object

```json
{
  "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31",
  "rev": "b7e1c0a4",
  "ancestors": ["a41c9d02"],
  "protocol_version": "0.6",
  "path": "team/preferences/status-update-day.md",
  "title": "Status updates move to Friday",
  "media_type": "text/markdown",
  "tags": ["preference", "team-process"],
  "scope": ["team:platform"],
  "created_at": "2026-09-15T09:30:00Z",
  "valid_from": "2026-09-15T00:00:00Z",
  "version": 2,
  "checksum": "sha256:9f2c1e0b6d4a8f3e2b1c7d5a9e0f4b3c8d2a6e1f7b9c3d5e8a0f2b4c6d1e3a5",
  "provenance": [
    { "id": "user:jordan", "kind": "human", "contribution": "instructed", "at": "2026-09-15T09:28:00Z" },
    { "id": "agent:notes-assistant", "kind": "agent", "contribution": "authored", "name": "Notes Assistant", "model": "example-model-1", "at": "2026-09-15T09:29:00Z" },
    { "id": "user:sam", "kind": "human", "contribution": "approved", "at": "2026-09-15T09:30:00Z" },
    { "id": "agent:review-judge", "kind": "agent", "contribution": "verified", "model": "example-judge-1", "at": "2026-10-01T12:00:00Z" }
  ],
  "links": [
    { "rel": "supersedes", "type": "memory", "target": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "rev": "a41c9d02" },
    { "rel": "supported_by", "type": "transcript", "target": "transcripts/2026-09-15-standup#turn-14" },
    { "rel": "supported_by", "type": "url", "target": "https://wiki.example.com/team/process", "dangling": true },
    { "rel": "contradicts", "type": "memory", "target": "4f1a0d22-8c3b-4e91-a210-7d6e5c4b3a29" }
  ],
  "weight": 1.7,
  "body": "Status updates are due Fridays from Sep 15. They were due Tuesdays before that."
}
```

## Part 2. Goals and scope

The protocol aims to enable a many-to-many mapping between agents, memory systems, and users without prescribing internal implementations. It standardizes three surfaces, each with a detailed specification linked from this document as it is adopted:

1. **Exchange.** Data interoperability through import, export, and server-to-server federation, giving users portability and sovereignty over their data.
2. **Runtime.** Agent interoperability, allowing a single memory system to serve multiple agents concurrently or interchangeably across core memory operations (create, semantic recall, lookup by identifier, delete, and forget), with recommended guidance for both active tools (such as MCP or CLI) and passive hooks rather than mandating a single binding.
3. **Shared memory and admin (optional profile).** Control-plane interoperability for multi-user spaces (with endpoint-per-space as the floor, and optional object-level `access.*` permission fields, a space visibility ladder, promotion/demotion, and space-management functions), defined as an optional profile in the runtime and shared-memory specification.

While memory systems can be complex and different systems have different requirements, our core goal is to allow memories to move cleanly across systems and agents.

Our aim is to enable:

1. **Easy adoption.** Adopting the Open Memory Protocol should be simple for memory systems of all types. We do this by separating the exchange, runtime, and optional shared-memory surfaces and making most metadata optional.
2. **Auditability.** Supporting primitives that make it easy to track and audit provenance of and changes in memories.
3. **Room for innovation.** The protocol standardizes interoperable surfaces and object shapes, not how memory is stored, ranked, or retrieved. We aim not to limit memory systems in any way.

We don't take a position on the following items:

1. The underlying storage format the memory system uses.
2. The size and semantic scope of a single memory.
3. Retrieval algorithms, ranking, or query languages (the runtime specification defines a suggested basic `recall` request and response shape without prescribing how memories are found or ranked).
4. Whether agents integrate via tools (such as MCP) or hooks.
5. Access-control policy languages or enforcement engines (the optional shared-memory profile defines an `agent → user → team → org` space ladder for promotion without requiring it for single-user or endpoint-per-space deployments).

## Part 3. Provenance, links, and lifecycle

### 3.1 Provenance

Tracking where a memory came from and who contributed to each memory is important to bring accountability to a memory system.

We therefore introduce the `provenance` field, which takes a list of contributor objects as follows:

| Key | Tier | Definition |
|---|---|---|
| `id` | required | An identifier for the contributor (a person, an agent, a system). |
| `kind` | required | `human`, `agent` or `system`. |
| `contribution` | optional | What the contributor did, for example `authored`, `instructed`, `approved`, `edited`, `imported`, `verified`, `corrected`, `contradicted`, `forgot`. |
| `ai_usage` | optional | How much AI was involved. Values to be aligned directly with EU AI Act terminology. |
| `name` | optional | The contributor's display name. |
| `model` | optional | For `kind: agent` only. The model identifier returned for the call that produced this contribution, as an opaque string. Omit it if unavailable. |
| `at` | optional | ISO 8601 timestamp for when this contributor acted. |

A receiver cannot infer a missing `model` from `name`.

In 1.3, Notes Assistant used `example-model-1`. A month later, the same agent writes another memory using a different model. Its entry in the new memory's `provenance` keeps the same `id` and `name`.

```json
{
  "id": "agent:notes-assistant",
  "kind": "agent",
  "contribution": "authored",
  "name": "Notes Assistant",
  "model": "example-model-2",
  "at": "2026-10-15T09:29:00Z"
}
```

Attribution is per revision and records who contributed to a revision and in what sequence, not who wrote each line. An implementation that needs line-level attribution MAY derive it from the diffs between revisions. Entries in `provenance` SHOULD be ordered chronologically (earliest first), with `at` giving the timestamp when available.

Any process that writes a memory, including consolidation and other maintenance agents, MUST appear in `provenance` like any other writer. Deletes are not required to list provenance on a tombstone but MAY.

A store that does not know who wrote a memory (for example a folder of markdown files) MUST leave `provenance` out rather than fill it with guesses. A receiving system MUST read a missing `provenance` as "author unknown". In particular, it MUST NOT read it as the user's own words.

### 3.2 Links and lineage

In addition to knowing who saved a memory, it is also important to know why a memory was saved and how it relates to other memories. The `links` field on a memory object records both what a memory is based on and how it connects to other memories and external sources:

| Key | Tier | Definition |
|---|---|---|
| `rel` | required | Relationship type, for example `supported_by`, `contradicts`, `derived_from`, `supersedes`, `relates_to`, or an implementation-defined value. |
| `target` | required | A memory `identifier`, URI, path, or plain string when the source is not addressable. MAY be omitted only when `dangling` is `true`. |
| `type` | optional | What the target is, for example `memory`, `file`, `transcript`, or `url`. |
| `origin` | optional | Origin store (4.1) when `target` is a memory in another store. |
| `rev` | optional | Pins a specific revision when `target` is a memory; omitted means current. |
| `dangling` | optional | `true` when the target cannot be resolved or was excluded from export (4.3). |
| `at` | optional | ISO 8601 timestamp for when the link was recorded. |

Memories can be based on anything — transcripts, articles, files, URLs, or other memories. Therefore a link entry MAY point outside the store and MAY link to anything from a URL or file to a specific turn in a chat transcript. A memory SHOULD link to a system of record rather than copy from it.

Links that point outside a memory store MAY be excluded from an export (see 4.3 for more details). A **derived memory** is one created from other memories or external sources (for example a summary, extracted claim, or consolidation); what the audit profile requires of its links is stated in Part 6.

Links form a graph whose nodes are memories and external sources. How the graph is built, stored and traversed is left to the implementation, and a system MAY leave nodes unconnected; the audit profile requires that the full chain behind a memory can be reconstructed (Part 6). When consolidating memories, links to all inputs SHOULD be preserved.

Implementations MAY add extension keys to a link object (for example citation metadata such as a source title or license); unknown keys MUST be preserved on export (1.2). Memories MAY also reference each other with inline links in the body (for example wiki syntax `[[identifier]]`, which works in any format that carries text). Inline links and metadata `links` are not exclusive.

### 3.3 Versioning and lifecycle

#### 3.3.1 Stores, revisions, and snapshots

Memory stores that edit memories in place and stores that keep a history of revisions are both supported. Each revision of a memory keeps the same `identifier` and carries an opaque, non-empty `rev` string unique within `(origin, identifier)` and never reused (a hash over the revision and its parents, or a random unique id, is RECOMMENDED). A revision that arrives without `rev` from an exporter that does not mint one is assigned a receiver-minted `rev` at import.

Revisions are ordered by self-targeting `supersedes` links (`rel: "supersedes"`, `target` equal to the memory's own `identifier`, and `rev` naming each replaced parent revision). An initial revision has none, an ordinary revision has one, and a branch resolution has two or more. To preserve ordering when intermediate revisions are dropped (such as in a snapshot export, after history pruning, or after a single-revision delete), a revision SHOULD also carry `ancestors`: a bounded, nearest-first list of earlier `rev` strings reachable through self-targeting `supersedes` links (at least 32 entries RECOMMENDED). Wall-clock time and arrival order MUST NOT decide revision order. The optional `version` field (number or string) stays informational for display or audit and does not decide order.

By default, an export is a `snapshot` as of the manifest's `exported_at` (4.1) and contains at most one object per `identifier` (or one per head if a memory has concurrent heads). A `history` export MAY include multiple revisions of the same memory, sharing an `identifier`, and each revision MUST have a distinct `rev`. A receiver MUST read objects sharing an `identifier` as revisions of one memory, never as duplicates. Importing a memory the receiver already holds, with the same `origin`, `identifier` and `rev`, MUST NOT create a second copy.

#### 3.3.2 Revision history (needs work)

A change SHOULD create a new revision that supersedes the old one rather than overwrite it in place, so history can be read as of a point in time (this is required in the audit profile, Part 6). A store that offers a verifiable history MUST still verify after a delete (3.3.4); a tombstone MAY carry the deleted revision's `checksum` for that purpose.

#### 3.3.3 Invalidation and supersession

A memory stops applying at its `valid_until` without being deleted or modified. A newer revision or another memory MAY supersede it with a `supersedes` link (3.2). Current reads SHOULD exclude memories past `valid_until` and superseded memories. Historical reads SHOULD be explicit.

#### 3.3.4 Removing and deleting memories

Because OMP transfers memories between systems, removing a memory from one store does not guarantee its deletion elsewhere. A store MAY remove a memory without retaining a record, but this is not a true delete as an older copy may later be imported and resurrect it. Preventing this requires a tombstone.

Tombstones are separate records, not memory objects, and are not subject to the required memory fields in 1.2. They are exported in a separate `tombstones` list alongside memories (4.1) and MUST NOT be served to agents at runtime.

Tombstones are defined as follows:

| Field | Tier | Definition |
|---|---|---|
| `identifier` | required | Identifier of the forgotten memory. |
| `rev` | optional | Identifies a forgotten revision. If absent, the entire identifier is retired. |
| `origin` | optional | Identifies the originating system if different from the export manifest's `origin`. |
| `checksum` | optional | Checksum of the forgotten revision for history verification (3.3.2). Only permitted with `rev`. |
| `forgotten_at` | optional | ISO 8601 timestamp of the delete. |
| `reason` | optional | One of `user_request`, `legal`, `retention_expiry`, or `error`. |
| `provenance` | optional | Identifies who performed the delete, using `contribution: forgot` and `at` (3.1). |

Apart from the optional `checksum`, a tombstone MUST NOT include the forgotten memory's body, title, tags, links or other fields derived from its content. Additional implementation-specific fields MAY be included as extensions, subject to the same restriction.

For example:

```json
{
  "tombstones": [
    {
      "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31",
      "rev": "a41c9d02"
    },
    {
      "identifier": "4f1a0d22-8c3b-4e91-a210-7d6e5c4b3a29"
    }
  ]
}
```

When deleting a memory a store SHOULD leave a tombstone to prevent it from being restored by a later import. A receiver MUST NOT import or restore a revision covered by a tombstone it has received, including from older archives or copies made before the delete.

A tombstone with a `rev` applies only to that revision. Other revisions MAY remain available, and new revisions MAY be created under the same identifier.

A tombstone without a `rev` retires the entire identifier, covering all existing and future revisions. A store MUST NOT create new revisions under a retired identifier, and receivers MUST NOT accept them.

A snapshot or full-history export SHOULD carry every tombstone the store holds. If the current revision of a memory is deleted and earlier revisions remain, a snapshot SHOULD export the latest remaining revision alongside the tombstone.

After a delete, the content of every covered revision MUST NOT be retrievable from the store or its exports. What the audit profile records about a delete is stated in Part 6.

Deleting a memory SHOULD NOT automatically delete memories derived from it. References to deleted memories or revisions become dangling references (4.3) and MUST be preserved and marked as such. Derived memories remain until the implementation's policy deletes them, invalidates them using `valid_until` (3.3.3), or re-derives them.

For example, store B has imported `r1`, the only revision of a daily recap from store A. The user retracts one of the three messages paraphrased in the recap. Even after the source message is deleted, the recap itself may still disclose what it said. If A sets `valid_until` on the recap, §3.3.3 recommends that B exclude it from current reads once that time passes. If B retains `r1`, its text can still appear in an explicit historical read or a `history` export (4.1). To propagate the deletion of `r1`, A sends `{ "identifier": "24feeca9-2073-42dc-8029-2cf24c2c01a8", "rev": "r1" }` in its `tombstones` list. Once B applies it, the content of `r1` is no longer retrievable from B or its exports. B can apply the tombstone before a replacement is ready. A can later write a clean `r2` under the same identifier.

Receivers identify forgotten memories by their `origin` and `identifier`, and by `rev` where provided. A tombstone applies to every copy of the covered revision, regardless of when that copy was exported. The `forgotten_at` timestamp is not required for anti-resurrection.

## Part 4. Exchange

### 4.1 Export manifest (needs work)

Every export begins with a manifest: a JSON object that describes the export as a whole, so that a receiver can read it before it reads any memory.

| Field | Type | Tier | Definition |
|---|---|---|---|
| `protocol_version` | string | required | The version of this protocol the export follows. |
| `origin` | string | required | An identifier generated once per store, for example `store:` followed by a UUID. `origin` plus `identifier` is the global key of a memory (1.2) and matches a tombstone to the memory it covers (3.3.4). A product or system name alone MUST NOT be used, since two stores of the same product would collide. |
| `origin_name` | string | optional | A human-readable name for the origin store. |
| `exported_at` | ISO 8601 timestamp | required | The instant the export is as of (3.3.1). |
| `profiles` | list of strings | optional | The profiles the export follows (Part 6). Absent means the minimal profile only. |
| `selection` | string | optional | `snapshot` (the current revisions as of `exported_at`), `selection` (a chosen subset) or `history` (every retained revision, including memories no longer valid). Absent means `snapshot`. |
| `intent` | string | required | The transfer intent: `copy`, `move` or `federation` (4.2). |
| `media_types` | list of strings | optional | The body formats present in the export (1.2). |
| `extensions_required` | list of strings | optional | Extensions a receiver SHOULD understand to import this export.  |
| `grants` | object or list | optional | Space grant lists with versions, used by the optional shared-memory profile; receivers never create local grants from them automatically. |
| `files` | list of file entries | bundle form | The files that carry the records (below). |
| `tombstones` | list of tombstone records | inline form | The tombstones of 3.3.4. |
| `memories` | list of memory objects | inline form | The memory objects of Part 1. |

An export takes one of two forms:

- **Inline.** One JSON object: the manifest with `tombstones` and `memories` carried inline, `tombstones` first. Suited to small exports such as a folder of markdown memories.
- **Bundle.** A directory, or a `.tar` or `.zip` archive of one, holding `manifest.json`, one or more `.jsonl` files of records and an optional `references/` directory of bodies carried by reference. The manifest lists every record file in `files` and carries no `tombstones` or `memories` of its own.

A receiver MUST accept both forms. An exporter SHOULD use the bundle form when the JSON object gets above a few megabytes.

A file entry has these keys:

| Key | Tier | Definition |
|---|---|---|
| `path` | required | The file's path relative to the manifest. |
| `kind` | required | `tombstones`, `memories` or `references`. |
| `count` | required | The number of records in the file, or of files in a `references` directory. |
| `checksum` | optional | `algorithm:hex` over the file's bytes, as for `checksum` in 1.2. |

Record files are JSON Lines: each line is one complete JSON object, a tombstone record or a memory object. A receiver MUST be able to process a record file one line at a time without holding the whole file in memory. A large store MAY split its memories across several files of the same `kind`.

Non-text and oversized bodies MAY be carried by reference in `references/` with the memory carrying `stub: true` and a `body_uri` relative to the manifest (1.1). The directory is listed in `files` as one entry of kind `references`, whose `path` is the directory.

An exporter MUST present a consistent view as of `exported_at`, or declare a `selection` other than `snapshot`. Absence from a `selection` export MUST NOT be read as deletion.

Example manifest:

```json
{
  "protocol_version": "0.6",
  "origin": "store:6f1c2a9e-4b7d-4e2a-9c1f-3d8e5a7b0c42",
  "origin_name": "Jordan's notes",
  "exported_at": "2026-12-03T18:00:00Z",
  "profiles": ["minimal", "audit"],
  "selection": "snapshot",
  "intent": "copy",
  "media_types": ["text/markdown", "application/json"],
  "files": [
    { "path": "tombstones.jsonl", "kind": "tombstones", "count": 12, "checksum": "sha256:25f8959b7480bd3dd7401d9670ba1705bd74dc0c2fe194d4e048abc3425a7695" },
    { "path": "memories.jsonl", "kind": "memories", "count": 1840211, "checksum": "sha256:29823c1b5d24abecbb757edc88608d3990da2f43664f355862924988af2681df" },
    { "path": "references/", "kind": "references", "count": 3402 }
  ]
}
```

### 4.2 Transfer intent (needs work)

An export MUST declare its `intent` in the manifest (4.1):
- **copy:** the source keeps its memories.
- **move:** the source removes its memories only after a durable, conforming import on the receiving side, and leaves no tombstones for them (3.3.4).
- **federation:** no transfer; memories are read where they reside.


### 4.3 Dangling references

A link (3.2) is dangling when the receiver cannot resolve its target. This happens when the target was deleted, left out of a partial export, lives outside the store (such as a file or external URL), or falls outside the reader's access scope.

An import MUST NOT fail because of a dangling link. A receiver MUST keep dangling links and mark them as dangling rather than dropping them, and MAY try to resolve them during import or later.

### 4.4 Credentials

Credentials (passwords, API keys, tokens, private keys) are not memory. Memory content SHOULD NOT contain credentials, and a system SHOULD NOT write a memory that contains a credential it recognizes. An exporter MUST NOT include in an export the credentials it holds for its own operation.

### 4.5 Trust on import

Receivers SHOULD treat imported provenance and links as claims made by the exporting `origin`, not as facts. `checksum` and a verifiable history (3.3.2) let a receiver check integrity, not truth. Receivers MAY review or sanitize imported memories before agents rely on them. A receiver MAY hold imported memories in a staging state that its recall does not return until a person or a policy releases them; whether it stages is its own choice, and the state is an implementation field under an extension key.

### 4.6 Internal representation

The protocol does not prescribe how a memory system stores memories internally. A receiving system MAY store imported memories in its own format, under its own internal IDs, and with its own internal versioning scheme.

When a system preserves an imported memory, it SHOULD keep a mapping to the original `identifier` and export the original `identifier` rather than its internal one, and SHOULD preserve `rev` (along with any `ancestors` and informational `version`) verbatim rather than remapping revisions to numeric counters.

When a system instead refactors, splits, or merges an imported memory to fit its own format (1.1), the resulting memories get their own identifiers and SHOULD link back to the original memory's `identifier`.

## Part 5. Runtime

The current runtime and shared-memory specification proposal is in [RUNTIME.md](RUNTIME.md).

## Part 6. Conformance (needs work)

What each profile requires. Rules that hold in every profile are stated in Parts 1 to 5 and pointed to from here; rules that hold only within one profile are stated here. An export's manifest declares the profiles it follows (4.1). Whether "markdown loading" and "federation binding" remain declarable profile names is open.

**Minimal profile.** The required fields of 1.2 (`identifier`, `rev`, `media_type`, `created_at`), a body, and an export that preserves unknown fields (1.2). Reachable from a folder of markdown memories whose front matter or sidecar carries those fields. Provenance and full revision history are not required (3.1, 3.3.2). A store that deletes a memory meets the requirements of 3.3.4, and a receiver honours the tombstones it receives (3.3.4).

> **Proposed (U-13).** The dangling-reference rules of 4.3 belong to the minimal profile: every conforming import MUST keep a reference it cannot resolve and MUST NOT fail because of it, and a kept reference whose target the receiver cannot resolve counts as marked; the explicit `dangling` marker on the entry and the evaluation note stay audit-profile items. Transfer intent is a rule on the export, not a field requirement of any profile, so a folder of markdown carrying the required fields stays conformant.

**Markdown loading profile.** The markdown loading profile is the directory and loading contract of a root `MEMORY.md`: deeper files deferred, deferred memory surfaced one level down, and selective reads. Metadata is carried as front matter or in a sidecar, and `path` (1.2) records each file's place. When a projection to this profile drops fields, it MUST declare the loss. Hierarchy metadata beyond `path` is open.

> **Proposed (U-15).** A file without front matter or sidecar derives its required fields: `path` is the file's relative path, `identifier` is a lowercase UUID and `rev` an opaque revision id the loader generates on first read and writes back to front matter or a sidecar so they stay stable, `media_type` follows the extension (`.md` is `text/markdown`, otherwise `text/plain`), and `created_at` is the file's creation time or, where unavailable, its modification time. Front matter is YAML between `---` lines at the top of the file; a sidecar is `<file>.meta.yaml` beside the file with the same keys; front matter wins where both exist.

**Federation binding.** The federation binding is an endpoint set of upload, search, read, delete and a required capability endpoint, carrying memory objects in the runtime representation (Part 5); each server declares its capabilities. Identity passes through the federation layer to each server unchanged.

> **Proposed (U-9).** The federation `search` endpoint aligns with the runtime specification's basic `recall` request and response shape for servers that claim both: a `search` request MUST carry a free-text `query` string and MAY carry `tags` (list, all must match), `path_prefix` (string), `created_after` / `created_before` (ISO 8601) and `valid_at` (ISO 8601: memories valid at that instant); any further parameter is server-defined and declared in the capability endpoint. A `search` response returns memory objects in the runtime representation (Part 5), in the order the server chose. Ranking, the retrieval algorithm and how the federation layer merges lists stay out of scope.

**Audit profile.** Everything in the minimal profile, plus:

- `provenance` on every memory, with an accountable human (below);
- `checksum` on every memory (1.2);
- immutable revisions with a verifiable history, for example a hash chain (3.3.2);
- on every derived memory (3.2), at least one `derived_from` or `supported_by` link to its source; if a source is unavailable or excluded from export, the link MUST NOT be silently dropped and is kept marked `dangling: true`;
- the full chain behind a memory can be reconstructed from its links (3.2);
- a record of when each delete occurred, who performed it and why (3.3.4); exporting this record is optional;
- fidelity on import: the receiving side MUST be able to check that it received the same memory with the same history, using `checksum` (1.2) and the verifiable history (3.3.2);
- dangling references kept and marked (4.3); when a system is evaluated against this profile, its dangling references are noted.

> **Proposed (U-5).** The immutable-revisions item above means that a store MUST keep every revision it has exported, and every revision a current revision supersedes, as a stored revision or a tombstone (3.3.4), and MUST be able to export them as a full history (3.3.1); a delete of a retained revision leaves a tombstone. A revision, once written, MUST NOT later appear under the same `identifier` and `rev` with a different `checksum`; how a store achieves that (append-only files, a database log, retained copies) is left to the implementation. The history SHOULD be verifiable by a hash chain: each revision MAY carry `previous_checksum` (string), the `checksum` of the revision it supersedes, which a receiver checks on import.

**Accountable human.** A memory is auditable if it can be traced to one or more accountable humans. In the audit profile every memory MUST carry at least one `provenance` entry with `kind: human`, and SHOULD mark which human is accountable when several appear (for example the person who gave the instructions and the person who approved).

> **Proposed (I-3b).** A `provenance` entry MAY carry `accountable: true`, meaningful only on an entry with `kind: human`. This replaces the SHOULD above with a MUST: in the audit profile a memory with more than one human entry MUST mark at least one of them `accountable: true`, a memory with exactly one human entry treats that entry as accountable, and several entries MAY carry it. A `kind: system` or `kind: agent` entry MUST NOT carry it; the operator who runs a maintenance agent appears as a human entry (3.1).

Accountability is assigned, not a sign-off on each memory. For a consolidation or other maintenance agent the accountable human MAY be the operator who runs it. A store that cannot name one does not claim the audit profile; it is still a conforming store.

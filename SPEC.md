# Open Memory Protocol: The Memory Object

**Editors' draft v0.6.1, 2026-11-25.**

This document is the top-level specification for the Open Memory Protocol (OMP), covering the minimal accepted core across its three surfaces (**Exchange**, **Runtime**, and **Admin**), with detailed per-area specifications linked as they are adopted. Open proposals are tracked as GitHub issues and pull requests; unadopted proposals from v0.6 are kept in [Notes J](working-group/exchange-and-runtime/2026-11-09-working-spec-v0.6-notes.md#j-proposals-not-yet-in-the-text) while they are moved to issues.

## Part 1. The memory object

### 1.1 What is a memory object

Memory in the Open Memory Protocol is defined as a **body** plus **metadata**. The body is the part of the memory that is relevant to an agent. The metadata is there to help transfer additional information alongside the body to other memory stores that the agent interacts with. It also helps the memory systems keep track of provenance and versioning, linking memories to each other, and controlling who can access them.

We do not enforce the size of a memory: it can be anything from a single fact to an entire document, and every field in 1.2 MUST work at any size. A receiving system MAY refactor, split, or merge an imported memory to fit its own format, as long as it maintains provenance back to the original memory's `identifier`.

**Body Format**

The `body` MUST be a UTF-8 string, never a nested object. Structured formats such as JSON or XML are carried as serialized strings, with `media_type` declaring how to interpret them (for example `application/json`, `application/xml`, or `text/plain`).

Content whose bytes are not UTF-8 text, such as images or audio, MUST be carried either inline as a base64-encoded string with `body_encoding: base64`, or by reference as a stub: `stub: true`, `media_type` set to the content's own type, `body_uri` pointing to where the full content can be fetched, and `body` empty or a summary. Implementations are not required to interpret every media type.

Large text documents MAY also be carried as stubs using `stub: true` and an optional `body_uri` instead of inline text.

### 1.2 Field table

The table defines every standardized field within the Open Memory Protocol. Future versions of the protocol will aim to officially adopt commonly used extension fields.

| Field | Type | Tier | Definition |
|---|---|---|---|
| `identifier` | string | required | Identifies the memory within its origin system. UUIDs are RECOMMENDED. MUST be unique among the memories in one export. |
| `path` | string | optional | Where the memory sits in the origin store, as a relative path with `/` separators, for example `team/preferences/status.md`. A receiver MAY rebuild folder structure from it. |
| `title` | string | optional | A human-readable label. May duplicate the body for fact-sized memories. |
| `protocol_version` | string | optional | The version of this protocol the memory was written in. A receiver MUST import a memory whose `protocol_version` it does not recognise, and preserve the field. |
| `media_type` | string | required | The media type of the body. MUST be a valid MIME type. All systems SHOULD support `text/plain` and `text/markdown`, and MAY support any other valid MIME type. |
| `stub` | boolean | optional | `true` when the body is a summary or pointer and the full body may be fetched. |
| `body_uri` | string (URI) | optional | Where the full body can be fetched when `stub` is `true`. |
| `body_encoding` | string | optional | How the body string is encoded. `base64` for non-text content; absent for text. |
| `tags` | list of strings | optional | Semantic tags, free-form or from a vocabulary declared elsewhere. |
| `scope` | list of strings | ACL-required | A list of scopes the user or agent needs to access memory. |
| `created_at` | ISO 8601 timestamp | required | When the system recorded the memory. |
| `valid_from` | ISO 8601 timestamp | optional | When the claim became true in the world. |
| `valid_until` | ISO 8601 timestamp | optional | When the claim stops being true. MAY be in the future. |
| `version` | opaque, with a declared comparator | audit-required | The current version of this memory. |
| `updated_at` | ISO 8601 timestamp | optional | When this revision was written. |
| `checksum` | string | audit-required | An integrity hash of the metadata-covered fields plus the body. |
| `provenance` | list of contributors | audit-required | Everyone and everything that contributed to the memory (3.1). |
| `links` | list of link objects | optional | References to other memories or external sources, including supporting evidence, lineage, and supersession (3.2). |
| `weight` | float | optional | A relative ordering of importance among memories from one `origin` (4.1). Values from different origins are not comparable. A receiving system MAY interpret `weight` however it wants. |
| `body` | string | required | The content of the memory, in the format `media_type` declares. A UTF-8 string (1.1). |


Each field has one of four tiers, adopted as the v0.6 baseline:

- **required** (`identifier`, `media_type`, `created_at`, `body`): carried by every memory.
- **audit-required** (`version`, `checksum`, `provenance`, plus `derived_from` or `supported_by` `links` for derived memories): required in the audit profile (Part 6) and optional otherwise.
- **ACL-required** (`scope`): required where access control applies; access control and its profile are deferred out of the base specification to the administrative specification.
- **optional** (all other fields): may be omitted in every profile.

`checksum` is computed over the UTF-8 bytes of `identifier`, `version` (if present), `created_at`, `updated_at` (if present) and `media_type`, each followed by a newline (`0x0A`), then the body bytes — decoded first if `body_encoding` is set, or the UTF-8 bytes of the body string as carried for a by-reference stub. Its value is `algorithm:hex`; implementations MUST support `sha256`.

Implementations MAY add fields. Unknown fields MUST be preserved on export and MUST NOT change the meaning of standard fields.

### 1.3 Example memory object

```json
{
  "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31",
  "protocol_version": "0.6",
  "path": "team/preferences/status-update-day.md",
  "title": "Status updates move to Friday",
  "media_type": "text/markdown",
  "tags": ["preference", "team-process"],
  "scope": ["team:platform"],
  "created_at": "2026-09-15T09:30:00Z",
  "valid_from": "2026-09-15T00:00:00Z",
  "version": { "value": 2, "comparator": "integer" },
  "checksum": "sha256:9f2c1e0b6d4a8f3e2b1c7d5a9e0f4b3c8d2a6e1f7b9c3d5e8a0f2b4c6d1e3a5",
  "provenance": [
    { "id": "user:jordan", "kind": "human", "contribution": "instructed", "at": "2026-09-15T09:28:00Z" },
    { "id": "agent:notes-assistant", "kind": "agent", "contribution": "authored", "name": "example-model-1" },
    { "id": "user:sam", "kind": "human", "contribution": "approved", "at": "2026-09-15T09:30:00Z" },
    { "id": "agent:review-judge", "kind": "agent", "contribution": "verified", "name": "example-judge-1", "at": "2026-10-01T12:00:00Z" }
  ],
  "links": [
    { "rel": "supersedes", "type": "memory", "target": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31", "version": 1 },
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
2. **Runtime.** Agent interoperability, allowing a single memory system to serve multiple agents concurrently or interchangeably across core memory operations (create, semantic recall, recall by identifier, and forget), with recommended guidance for both active tools (such as MCP or CLI) and passive hooks rather than mandating a single binding.
3. **Admin.** Control-plane interoperability for multi-user scoping, access control, and permissioning, deferred out of the base exchange specification into its own proposal.

While memory systems can be complex and different systems have different requirements, our core goal is to allow memories to move cleanly across systems and agents.

Our aim is to enable:

1. **Easy adoption.** Adopting the Open Memory Protocol should be simple for memory systems of all types. We do this by separating the exchange, runtime, and admin surfaces and making most metadata optional.
2. **Auditability.** Supporting primitives that make it easy to track and audit provenance of and changes in memories.
3. **Room for innovation.** The protocol standardizes interoperable surfaces and object shapes, not how memory is stored, ranked, or retrieved. We aim not to limit memory systems in any way.

We don't take a position on the following items:

1. The underlying storage format the memory system uses.
2. The size and semantic scope of a single memory.
3. The recall function signature, ranking, or retrieval algorithms.
4. Whether agents integrate via tools (such as MCP) or hooks.
5. Access-control policy languages or fixed scope hierarchies.

## Part 3. Provenance, links, and lifecycle

### 3.1 Provenance

Tracking where a memory came from and who contributed to each memory is important to bring accountability to a memory system.

We therefore introduce the `provenance` field, which takes a list of contributor objects as follows:

| Key | Tier | Definition |
|---|---|---|
| `id` | required | An identifier for the contributor (a person, an agent, a system). |
| `kind` | required | `human`, `agent` or `system`. |
| `contribution` | optional | What the contributor did, for example `authored`, `instructed`, `approved`, `edited`, `imported`, `verified`, `corrected`, `contradicted`. |
| `ai_usage` | optional | How much AI was involved. Values to be aligned directly with EU AI Act terminology. |
| `name` | optional | A name for the contributor, whether a human, an agent, a model or a system. |
| `at` | optional | ISO 8601 timestamp for when this contributor acted. |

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
| `version` | optional | Pins a specific revision when `target` is a memory; omitted means current. |
| `dangling` | optional | `true` when the target cannot be resolved or was excluded from export (4.5). |
| `at` | optional | ISO 8601 timestamp for when the link was recorded. |

Memories can be based on anything — transcripts, articles, files, URLs, or other memories. Therefore a link entry MAY point outside the store and MAY link to anything from a URL or file to a specific turn in a chat transcript. A memory SHOULD link to a system of record rather than copy from it.

Links that point outside a memory store MAY be excluded from an export (see 4.5 for more details). A **derived memory** is one created from other memories or external sources (for example a summary, extracted claim, or consolidation); what the audit profile requires of its links is stated in Part 6.

Links form a graph whose nodes are memories and external sources. How the graph is built, stored and traversed is left to the implementation, and a system MAY leave nodes unconnected; the audit profile requires that the full chain behind a memory can be reconstructed (Part 6). When consolidating memories, links to all inputs SHOULD be preserved.

Implementations MAY add extension keys to a link object (for example citation metadata such as a source title or license); unknown keys MUST be preserved on export (1.2). Memories MAY also reference each other with inline links in the body (for example wiki syntax `[[identifier]]`, which works in any format that carries text). Inline links and metadata `links` are not exclusive.

### 3.3 Versioning and lifecycle

#### 3.3.1 Stores and snapshots

Stores that change memories in place and stores that only write superseding revisions are both supported. By default an export is a snapshot as of the manifest's `exported_at`.  Exporting a fuller memory history means that  `identifier` MAY NOT be unique within a memory system in such a case version is used to diffrentiate and order memory revisions. A receiver MUST read objects sharing an `identifier` as revisions of one memory, never as duplicates. Versions should be floats and within one memory system SHOULD be directly comparible.

#### 3.3.2 Immutable revisions

A change SHOULD create a new revision that supersedes the old one, rather than overwrite it in place, so history can be read as of a point in time. This is RECOMMENDED, not required, outside the audit profile (Part 6). A store that offers a verifiable history MUST still verify after a delete (3.3.5); a tombstone MAY carry the deleted revision's `checksum` for that purpose.

Even where the body never changes, a system MAY update lifecycle metadata such as `valid_until` and supersession links.

#### 3.3.4 Invalidation and supersession

A memory stops applying at its `valid_until` without being deleted. A newer revision or another memory MAY supersede it with a `supersedes` link (3.2). Current reads SHOULD exclude memories past `valid_until` and superseded memories. Historical reads SHOULD be explicit.

#### 3.3.5 Removing and deleting memories

Because OMP transfers memories between systems, removing a memory from one store does not guarantee its deletion elsewhere. A store MAY remove a memory without retaining a record, but this is not a true delete as an older copy may later be imported and resurrect it. Preventing this requires a tombstone.

Tombstones are separate records, not memory objects, and are not subject to the required memory fields in 1.2. They are exported in a separate `tombstones` list alongside memories (4.1) and MUST NOT be served to agents at runtime.

Tombstones are defined as follows:

| Field | Tier | Definition |
|---|---|---|
| `identifier` | required | Identifier of the forgotten memory. |
| `version` | optional | Identifies a forgotten revision. If absent, the entire identifier is retired. |
| `origin` | optional | Identifies the originating system if different from the export manifest's `origin`. |
| `checksum` | optional | Checksum of the forgotten revision for history verification (3.3.3). Only permitted with `version`. |
| `forgotten_at` | optional | ISO 8601 timestamp of the delete. |
| `reason` | optional | One of `user_request`, `legal`, `retention_expiry`, or `error`. |
| `provenance` | optional | Identifies who performed the delete, using `contribution: forgot` and `at` (3.1). |

Apart from the optional `checksum`, a tombstone MUST NOT include the forgotten memory's body, title, tags, links or other fields derived from its content. Additional implementation-specific fields MAY be included as extensions, subject to the same restriction.

For example:

```json
{
  "tombstones": [
    {
      "identifier": "9b2e7c14-...",
      "version": 3
    },
    {
      "identifier": "4f1a0d22-..."
    }
  ]
}
```

When deleting a memory a store SHOULD leave a tombstone to prevent it from being restored by a later import. A receiver MUST NOT import or restore a revision covered by a tombstone it has received, including from older archives or copies made before the delete.

A tombstone with a `version` applies only to that revision. Other revisions MAY remain available, and new revisions MAY be created under the same identifier.

A tombstone without a `version` retires the entire identifier, covering all existing and future revisions. A store MUST NOT create new revisions under a retired identifier, and receivers MUST NOT accept them. Unversioned memories MUST use this form of tombstone.

A snapshot or full-history export SHOULD carry every tombstone the store holds. If the current revision of a memory is deleted and earlier revisions remain, a snapshot SHOULD export the latest remaining revision alongside the tombstone.

After a delete, the content of every covered revision MUST NOT be retrievable from the store or its exports. What the audit profile records about a delete is stated in Part 6.

Deleting a memory SHOULD NOT automatically delete memories derived from it. References to deleted memories or revisions become dangling references (4.5) and MUST be preserved and marked as such. Derived memories remain until the implementation's policy deletes them, invalidates them using `valid_until` (3.3.4), or re-derives them.

Receivers identify forgotten memories by their `origin` and `identifier`, and by `version` where provided. A tombstone applies to every copy of the covered revision, regardless of when that copy was exported. The `forgotten_at` timestamp is not required for anti-resurrection.

## Part 4. Exchange

### 4.1 Export manifest

Every export begins with a manifest: a JSON object that describes the export as a whole, so that a receiver can read it before it reads any memory.

| Field | Type | Tier | Definition |
|---|---|---|---|
| `protocol_version` | string | required | The version of this protocol the export follows. |
| `origin` | string | required | An identifier generated once per store, for example `store:` followed by a UUID. `origin` plus `identifier` is the global key of a memory (1.2) and matches a tombstone to the memory it covers (3.3.5). A product or system name alone MUST NOT be used, since two stores of the same product would collide. |
| `origin_name` | string | optional | A human-readable name for the origin store. |
| `exported_at` | ISO 8601 timestamp | required | The instant the export is as of (3.3.1). |
| `profiles` | list of strings | optional | The profiles the export follows (Part 6). Absent means the minimal profile only. |
| `selection` | string | optional | `snapshot` (the current revisions as of `exported_at`), `selection` (a chosen subset) or `history` (every retained revision, including memories no longer valid). Absent means `snapshot`. |
| `intent` | string | required | The transfer intent: `copy`, `move` or `federation` (4.2). |
| `media_types` | list of strings | optional | The body formats present in the export (1.2). |
| `version_comparator` | string | optional | How `version` values in the export are ordered, for example `integer` or `semver`. Required when any memory carries `version` (3.3.1). |
| `extensions_required` | list of strings | optional | Extensions a receiver MUST understand to import this export. A receiver that does not understand one MUST reject the export or import it in a restricted state (4.7), never import it silently. |
| `files` | list of file entries | bundle form | The files that carry the records (below). |
| `tombstones` | list of tombstone records | inline form | The tombstones of 3.3.5. |
| `memories` | list of memory objects | inline form | The memory objects of Part 1. |

An export takes one of two forms:

- **Inline.** One JSON object: the manifest with `tombstones` and `memories` carried inline, `tombstones` first. Suited to small exports such as a folder of markdown memories.
- **Bundle.** A directory, or a `.tar` or `.zip` archive of one, holding `manifest.json`, one or more `.jsonl` files of records and an optional `blobs/` directory. The manifest lists every record file in `files` and carries no `tombstones` or `memories` of its own.

A receiver MUST accept both forms. An exporter SHOULD use the bundle form above a size of its choosing.

A file entry has these keys:

| Key | Tier | Definition |
|---|---|---|
| `path` | required | The file's path relative to the manifest. |
| `kind` | required | `tombstones` or `memories`. |
| `count` | required | The number of records in the file. |
| `checksum` | optional | `algorithm:hex` over the file's bytes, as for `checksum` in 1.2. |

Record files are JSON Lines: each line is one complete JSON object, a tombstone record or a memory object. A receiver MUST be able to process a record file one line at a time without holding the whole file in memory. A large store MAY split its memories across several files of the same `kind`.

Tombstones come before memories, in `files` order and inline, so that a receiver knows what is retired before it meets a memory (3.3.5). In a `history` export the revisions of one `identifier` SHOULD be adjacent and in ascending `version` order, so that a receiver can verify a hash chain (3.3.2) as it reads.

Non-text and oversized bodies MAY be carried in `blobs/`, each file named by the body's `checksum`, with the memory carrying `stub: true` and a `body_uri` relative to the manifest (1.1).

An exporter MUST present a consistent view as of `exported_at`, or declare a `selection` other than `snapshot`. Absence from a `selection` export MUST NOT be read as deletion.

For example, the manifest of a bundle:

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
  "version_comparator": "integer",
  "files": [
    { "path": "tombstones.jsonl", "kind": "tombstones", "count": 12, "checksum": "sha256:..." },
    { "path": "memories.jsonl", "kind": "memories", "count": 1840211, "checksum": "sha256:..." }
  ]
}
```

### 4.2 Transfer intent

An export MUST declare its intent in the manifest (4.1): **copy**, the source keeps its memories; **move**, the source removes its memories only after a durable, conforming import on the receiving side, and leaves no tombstones for them (3.3.5); **federation**, no transfer, the memory is read where it resides (5.5). A receiving system that assigns its own identifiers MUST keep the origin-to-local mapping.

> **Proposed (I-8).** An imported memory MUST keep its `identifier`; `origin` plus `identifier` (1.2) names the same memory in every store it passes through, and a receiver MUST NOT mint a new `identifier` for a memory it preserves. A receiver MAY address the memory by a local identifier of its own, in which case it MUST keep the origin-to-local mapping and report it in the receipt (4.4), and on re-export it MUST emit the origin pair, carrying an optional per-memory `origin` field (string) wherever the memory's origin is not the manifest's. A receiver that re-derives rather than preserves MUST give the new memory its own `identifier` under its own `origin` and a `derived_from` link (3.2) to the origin pair.

> **Proposed (U-3).** Transfer intent is a requirement of the exchange, not of the memory, and this replaces the MUST of 4.2: it lives in the manifest as `intent`, one of `copy`, `move` or `federation` with the meanings in 4.2; an export with a manifest declares it there, and an export without a manifest or without the field is a `copy`, since copy obliges the source to nothing. No intent field is placed on the memory. This draft keeps what each intent means and the receiver's duties under it (the mapping in 4.2, the receipt in 4.4); the manifest proposal owns the field.

### 4.3 Fidelity

The receiving side SHOULD be able to check that it received the same memory with the same history; the audit profile requires it (Part 6).

### 4.4 Receipts

An import SHOULD produce a receipt that lists, per memory, whether it was accepted, transformed, omitted or rejected, with reasons and any identifier mappings (4.2). Retries MUST NOT duplicate memories.

> **Proposed (U-14).** The identity a retry is checked against is `origin` plus `identifier` (I-8) plus `version` where the memory carries one, and `checksum` where it does not. A receiver that already holds a memory with that identity MUST NOT create a second one; it MUST treat the re-import as the same memory and report it in the receipt as accepted without change. The same identity with different content is a conflict, which the receiver MUST report in the receipt rather than resolve silently, except a memory that carries neither `version` nor `checksum`, where the copy with the later `exported_at` replaces the earlier and the receipt lists it as transformed; `conflict` joins the receipt outcomes of 4.4.

> **Proposed (I-2b).** A receiving system MAY re-grain imported memories, splitting a document into claims or compiling claims into one memory, but only as new memories of its own: each MUST carry a `derived_from` link (3.2) to every imported memory it came from and a `provenance` entry with `contribution: imported` (3.1). The imported memories themselves MUST be kept as they arrived, or the receipt (4.4) MUST list each one as transformed. Whether a kept memory retains its origin `identifier` follows I-8.

### 4.5 Dangling references

A link (3.2) is dangling when the receiver cannot resolve it: the target was left out of a partial export or deleted, lives outside the store (a session log, a file, a system of record), or is outside the reader's scope, so a link that resolves for one person dangles for another. A system MUST be able to hold dangling references. It MUST keep them and mark them as dangling rather than drop them silently. An import MUST NOT fail because of a dangling reference. A system MAY try to resolve dangling references during import or later, including by asking a person.

### 4.6 Credentials

Credentials (passwords, API keys, tokens) are not memory and MUST NOT be exported as memory.

### 4.7 Trust on import

Receivers SHOULD treat imported provenance and links as claims made by the exporting `origin`, not as facts. `checksum` and a verifiable history (3.3.3) let a receiver check integrity, not truth. Receivers MAY review or sanitize imported memories before agents rely on them.

> **Proposed (I-22).** An imported body is data, not instruction; a receiver MUST NOT give it instruction authority because it becomes prompt-visible, and imported provenance and links remain the exporting `origin`'s claims. A receiver MAY hold imported memories in a staging state that its recall does not return until a person or a policy releases them; whether it stages is its own choice, and the state is an implementation field under an extension key (I-14). The import and any release MUST appear in `provenance` as contributors (`contribution: imported`, and `verified` or `corrected` for a review, 3.1), so a later reader can tell a reviewed import from an unreviewed one. Third-party chains of trust, signatures and a portable trust score stay out of scope (Notes E).

## Part 5. Runtime

### 5.1 Representations: interchange and runtime

There are two representations of the same memory. [agreed]

- **Interchange** (export and import, migration): the full metadata, including the operational fields a receiving system needs to integrate the memory.
- **Runtime** (what an agent sees): a projection of the interchange form that omits fields that would add noise to the agent's context or reveal how the store is organized. Metadata the agent does not need can make it perform worse.

Which fields reach the agent is left to each memory system. The table below is guidance, not a requirement.

> **Proposed (U-12).** The placement table is normative where it says `no` and guidance elsewhere: `checksum`, `scope`, tombstones and audit records MUST NOT reach the agent through a runtime surface, and `identifier`, `media_type` and `body` MUST reach it with every memory object. A runtime projection MAY drop any other field and SHOULD drop a field that adds noise to the agent's context. The `status` row is removed (I-14) and the derived `auditable` row is I-13. Appendix A is therefore one conforming projection, not the only one.

| Field | Interchange | Runtime |
|---|---|---|
| `identifier`, `media_type`, `body` | yes | yes |
| `stub` | yes | yes, when true |
| `title`, `tags`, `created_at` | yes | yes |
| `path` | yes | MAY be shown, for progressive disclosure |
| `protocol_version`, `version`, `updated_at`, `valid_from`, `valid_until`, `weight` | yes | when the implementation needs them |
| `provenance` | yes | a summary MAY be shown (for example the author) |
| `links` | yes | MAY be shown |
| `checksum` | yes | no |
| `scope` | yes | no |
| `status` (parked, Notes D.2) | yes, if kept | no |
| tombstones, audit records | yes | no |

> **Proposed (I-13).** `auditable` is an optional boolean of the runtime representation, computed by the serving system and never set by the agent or stored in interchange: `true` when the memory meets Part 6 (an accountable human) and, if derived, carries `derived_from` or `supported_by` `links` (3.2); `false` otherwise, including when `provenance` is missing (3.1). A retrieval response MAY carry one `auditable` for the whole result, which MUST be `true` only when every memory returned is auditable. The flag is derived from fields 1.2 already defines and adds no field or tier to the memory; the audit log that records retrievals stays out of scope. The 5.1 table gains the row `auditable` (derived): interchange no, runtime MAY be shown.

Runtime access control is enforced by the serving system using interchange fields (1.2, `scope` row).

### 5.2 What crosses the binding

At runtime, memory reaches an agent in three ways:

1. **File access**: the agent reads memory files with shell or file tools.
2. **Tools**: the agent calls explicit remember and recall tools exposed by a memory server.
3. **Hooks**: a supervisor observes or decorates the conversation without the agent knowing, deciding what to add to a session and what to store.

The protocol standardizes the shape of the memory objects that cross these surfaces, the runtime representation (5.1), not a new transport.

> **Proposed (I-10).** The protocol is binding-neutral: it fixes the object that crosses a runtime surface, the runtime representation (5.1), and no transport. A system that serves memories at runtime does so through one or more of the three surfaces of 5.2 and SHOULD declare which, in its capability declaration where it has one (5.5) and otherwise in its documentation; a store that only exports and imports needs no runtime surface. A memory served through two surfaces MUST be the same memory, the same `identifier` and the same body; which optional runtime fields each surface shows is the implementation's (5.1). Concrete bindings (MCP tools and interceptors, harness hooks, a CLI) are separate binding documents, like the federation binding, and none is required.

### 5.3 Recall

The protocol MUST NOT fix a signature for recall. Implementations provide their own recall and their own guidance on using it. The protocol defines what recall returns, memory objects in the runtime representation (5.1), not how it is called. [agreed]

> **Proposed (I-15a).** Federation needs no standard recall: a server joins a federation through the federation binding's endpoint set (Part 6), whose `search` call is defined only inside that binding (U-9), and on every other surface the recall rule of 5.3 stands. A federation layer MUST NOT require a server to expose any recall interface beyond the endpoints that server declares in its capability endpoint.

### 5.4 Writes

A write needs, at minimum, an author, a time, and whether it creates a memory or revises an existing one (3.3.2).

### 5.5 Federation

When several memory servers are connected, a federation layer MAY sit between them and the agent and present one unified memory. How it merges results and combines scopes is left to the implementation. Identity MUST pass through the federation layer to each server. [agreed] The federation binding, the endpoint set a federated server exposes, is defined in Part 6.

> **Proposed (I-15b).** Identity passes through the federation layer as the caller's principal identifier carried by the binding's own authentication (OAuth, MCP auth, or the transport's equivalent); the protocol defines no identity scheme and no identity field on the memory. Scope granularity is not fixed: a `scope` tag is an opaque string and a system MAY tag a memory at any granularity (user, agent, session, project, team, organization, or finer). A `scope` tag SHOULD use the qualified form `kind:value` (`team:platform`, `user:jordan`, as the example does), so a receiver can read the granularity of a tag without a shared vocabulary. A federation layer MUST present each server with the caller's identity unchanged.

> **Proposed (U-11).** A serving system MUST assign `scope` itself, from the caller's identity and the write destination, and MUST ignore or reject a `scope` value supplied through a runtime surface (a write, 5.4, or a tool argument); on import, `scope` values from the exporting origin are claims (4.7) that the importer MUST map to its own scopes or reject, never adopt as grants. Under federation each server enforces its own access control from its own interchange fields before an object crosses the layer, so `scope` never crosses it: the unified memory is the union of what each server served to the pass-through identity. A federation layer MUST NOT widen access: it MUST NOT serve a caller a memory that no member server served for that caller's identity.

### 5.6 Multiple memories

Whether a server returns several memories compiled into one payload or as separate objects, and whether memories can nest, is unsettled. If they are returned separately, each carries its own runtime metadata.

> **Proposed (I-12).** A server MAY return several memories as separate objects, each in the runtime representation (5.1), or compiled into one payload; separate is the default where a binding does not say otherwise. A compiled payload is itself a memory object in the runtime representation, with its own `identifier` (or none when it is not stored) and a `links` list of `derived_from` edges to every compiled memory, so an agent's trace and the lineage chain (3.2) reach the sources. Memories MUST NOT nest: a body carries no memory objects, and a memory that contains or summarizes others relates to them through `links` or `stub` (1.1).

## Part 6. Conformance

What each profile requires. Rules that hold in every profile are stated in Parts 1 to 5 and pointed to from here; rules that hold only within one profile are stated here. An export's manifest declares the profiles it follows (4.1). Whether "markdown loading" and "federation binding" remain declarable profile names is open (#51).

**Minimal profile.** The required fields of 1.2 (`identifier`, `media_type`, `created_at`), a body, and an export that preserves unknown fields (1.2). Reachable from a folder of markdown memories with no other metadata. Provenance and versioning are not required (3.1, 3.3.2). A store that deletes a memory meets the requirements of 3.3.5, and a receiver honours the tombstones it receives (3.3.5).

> **Proposed (U-13).** The dangling-reference rules of 4.5 belong to the minimal profile: every conforming import MUST keep a reference it cannot resolve and MUST NOT fail because of it, and a kept reference whose target the receiver cannot resolve counts as marked; the explicit `dangling` marker on the entry (U-2) and the evaluation note stay audit-profile items. Transfer intent is a rule on the export, not a field requirement of any profile (U-3), so a bare folder of markdown stays conformant.

**Markdown loading profile.** The markdown loading profile is the directory and loading contract of a root `MEMORY.md`: deeper files deferred, deferred memory surfaced one level down, and selective reads. Metadata is carried as front matter or in a sidecar, and `path` (1.2) records each file's place. When a projection to this profile drops fields, it MUST declare the loss. Hierarchy metadata beyond `path`: I-19 (1.2).

> **Proposed (U-15).** A file without front matter or sidecar derives its required fields: `identifier` and `path` are the file's relative path, `media_type` follows the extension (`.md` is `text/markdown`, otherwise `text/plain`), and `created_at` is the file's creation time or, where unavailable, its modification time. Front matter is YAML between `---` lines at the top of the file; a sidecar is `<file>.meta.yaml` beside the file with the same keys; front matter wins where both exist.

**Federation binding.** The federation binding is an endpoint set of upload, search, read, delete and a required capability endpoint, carrying memory objects in the runtime representation (5.1); each server declares its capabilities. Identity passes through the federation layer to each server (5.5).

> **Proposed (U-9).** The federation `search` endpoint is a binding call, not the recall of 5.3: it is required only of servers that claim the federation binding (Part 6), and a binding MAY fix the wire shape of its own query call. A `search` request MUST carry a free-text `query` string and MAY carry `tags` (list, all must match), `path_prefix` (string), `created_after` / `created_before` (ISO 8601) and `valid_at` (ISO 8601: memories valid at that instant); any further parameter is server-defined and declared in the capability endpoint. A `search` response MUST be a list of memory objects in the runtime representation (5.1), in the order the server chose. Ranking, the retrieval algorithm and how the federation layer merges lists stay out of scope (Notes E).

**Audit profile.** Everything in the minimal profile, plus:

- `provenance` on every memory, with an accountable human (below);
- `checksum` and `version` on every memory (1.2);
- immutable revisions with a verifiable history, for example a hash chain (3.3.2);
- on every derived memory (3.2), at least one `derived_from` or `supported_by` link to its source; if a source is unavailable or excluded from export, the link MUST NOT be silently dropped and is kept marked `dangling: true`;
- the full chain behind a memory can be reconstructed from its links (3.2);
- a record of when each delete occurred, who performed it and why (3.3.5); exporting this record is optional;
- fidelity on receipt: the receiving side MUST be able to check that it received the same memory with the same history, using `checksum` (1.2) and the verifiable history (3.3.2, 4.3);
- dangling references kept and marked (4.5); when a system is evaluated against this profile, its dangling references are noted.

> **Proposed (U-5).** The immutable-revisions item above means that a store MUST keep every revision it has exported, and every revision a current revision supersedes, as a stored revision or a tombstone (3.3.5), and MUST be able to export them as a full history (3.3.1); a delete of a retained revision leaves a tombstone. A revision, once written, MUST NOT later appear under the same `identifier` and `version` with a different `checksum`; how a store achieves that (append-only files, a database log, retained copies) is left to the implementation. The history SHOULD be verifiable by a hash chain: each revision MAY carry `previous_checksum` (string), the `checksum` of the revision it supersedes, which a receiver checks under 4.3.

**Accountable human.** A memory is auditable if it can be traced to one or more accountable humans. [agreed] In the audit profile every memory MUST carry at least one `provenance` entry with `kind: human`, and SHOULD mark which human is accountable when several appear (for example the person who gave the instructions and the person who approved).

> **Proposed (I-3b).** A `provenance` entry MAY carry `accountable: true`, meaningful only on an entry with `kind: human`. This replaces the SHOULD above with a MUST: in the audit profile a memory with more than one human entry MUST mark at least one of them `accountable: true`, a memory with exactly one human entry treats that entry as accountable, and several entries MAY carry it. A `kind: system` or `kind: agent` entry MUST NOT carry it; the operator who runs a maintenance agent appears as a human entry (3.1).

Accountability is assigned, not a sign-off on each memory. For a consolidation or other maintenance agent the accountable human MAY be the operator who runs it. A store that cannot name one does not claim the audit profile; it is still a conforming store.

## Appendix A. The example memory in runtime form (markdown with front matter)

```markdown
---
identifier: 9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31
protocol_version: "0.6"
path: team/preferences/status-update-day.md
title: Status updates move to Friday
media_type: text/markdown
tags: [preference, team-process]
created_at: 2026-09-15T09:30:00Z
version: 2
provenance:
  - { id: user:jordan, kind: human, contribution: instructed }
  - { id: agent:notes-assistant, kind: agent, contribution: authored }
---

Status updates are due Fridays from Sep 15. They were due Tuesdays
before that.
```

This is one possible projection (5.1): `scope`, `checksum` and the `approved` and `verified` provenance entries are omitted, the two provenance entries shown are a summary, and `version` is kept as a field the implementation needs. All remain in the interchange form.

## Appendix B. The smallest conforming memory (minimal profile)

```markdown
---
identifier: MEMORY.md
media_type: text/markdown
created_at: 2026-10-14T00:00:00Z
---

The user prefers concise answers.
```

No `provenance`, so the author is unknown (3.1). No `version`, so it cannot claim the audit profile (Part 6). No `protocol_version`: the minimal profile does not require it on the memory (1.2); the manifest carries it for the export as a whole (4.1).

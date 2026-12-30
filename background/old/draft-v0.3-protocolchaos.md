# Protocol Chaos proposal: a person's matters, shared by several agents and grounded in the user's own words

**Discussion draft v0.3 | December 9, 2026 | Protocol Chaos contribution to OMPI**

**Status:** Proposed for discussion; not an adopted OMP standard. Written against [SPEC.md](../../core-protocol/SPEC.md) (editors' draft v0.6.1, 2026-11-25) and the [RUNTIME.md](../../core-protocol/RUNTIME.md) v0.1 proposal (2026-12-06). Sections 2 and 3 describe Protocol Chaos draft 0.3 as implemented and tested. The mapping onto OMP in section 4 is not implemented: there is no OMP exporter yet. Contributed in a personal capacity.

**Spec:** [`chaos-xxl/protocol-chaos`](https://github.com/chaos-xxl/protocol-chaos), [`PROTOCOL.md`](https://github.com/chaos-xxl/protocol-chaos/blob/main/PROTOCOL.md) (draft 0.3, Apache-2.0). References of the form PC §n point at it. The implementation report, with measurements, is [#91](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/91).

## 1. Summary

People now use several AI assistants, and the same long-lived matters run through all of them: a trip next spring, a renovation, a job search, a five-year goal. Each assistant keeps its own memory of them. Protocol Chaos keeps one record per matter in a repository the user holds, which every assistant reads and writes: where the matter stands, what it is for, its constraints and plan, the larger matters it belongs to, and the user's own words that each of these rests on.

What we offer OMP, without changing its core object:

1. **A matter convention** (PC-1): a matter is an ordinary OMP memory with a few dot-prefixed custom fields, as [#50](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/50) proposes.
2. **Four runtime points from a running system** (PC-2 to PC-5): refusing a write made against an outdated revision, as a declared alternative to branching; a brief listing call; `decorate` and `observe` run in the binding, so that the conversation need not reach the memory system; and a way to say that a body is the user's own words.
3. **Evidence** (section 6): a conformance suite, an independent implementation written from the spec alone, four assistants sharing one store since October 2026, and measurements of model-called recall against pre-turn injection.

## 2. The record (implemented)

A repository holds one user's **Events**, our word for matters. An Event has:

- a `title` that names it on its own ("Lisbon trip, spring 2027");
- a `state`: `emerging`, `active`, `waiting`, `dormant`, `done` or `cancelled`. Only writers change it. A server never does, not even to mark a matter dormant (PC §4.3);
- three natural-language **facts**, `goal`, `constraint` and `plan`, and a `progress` with the time it held;
- `parents`, possibly several, each with a strength of `strong`, `normal` or `weak`; the links form a directed acyclic graph (PC §4.7);
- `refs` to the people, places and things involved: an Entity id, or a description in the user's terms such as "the old town" (PC §4.6).

The user's words are kept as **Accounts**: verbatim, append-only and never edited, each with a `source` of `user` (the user's own words), `agent_response` (the writer's own sentence, such as an inference) or `authorized_external` (relayed from another application the user authorized) (PC §4.4). What a writer infers is marked as an inference in the text, with its basis; when the user contradicts it, the writer rewrites the value without it (PC §3).

Every change is a **Revision**: immutable, one change each, naming its writer and the Accounts it rests on (`sourceAccountIds`), with the version it was based on and the version it produced (PC §4.8). A change is reversed by a later write, recorded the same way. Servers never merge, split, delete or re-link Events on their own (PC §3).

Optional levels add **Entities** with one-fact **Statements** (PC §6), per-client **Grants** that the owner can revoke at any time (PC §8.7), and **Uses**: which client read what, by reference, at which commit, never the words (PC §8.8).

## 3. Runtime behaviour (implemented)

**Writes and concurrency.** A writer that changes a field passes the version it read (`expectedVersion`). The server commits one write at a time per repository and compares that version inside the commit. On a mismatch the write fails with `VERSION_CONFLICT`, and the writer must read again and reconsider, never resend blindly (PC §5.1, §5.2). An Event never has more than one current version. Over a network every write is bound to the authenticated client: an `actor` other than the client's own name fails with `ACTOR_MISMATCH`, and `expectedVersion` is required (PC §9.2).

**The directory.** `context_pack` returns every Event in brief (id, title, state, parents, latest progress, time of the last update), most recently updated first, paged by cursor, with a repository version. A client that sends the version it cached gets `unchanged: true` back instead of the list (PC §8.1). Our clients read it once per session.

**Clients decide on their own side.** A client decides locally, from the directory and its own model, what a turn is about, and sends the server only what it decided to send: an id to read, a query it chose, the words it decided to record. A server must not require the conversation (PC §10).

**Passive steps in the binding.** The [Hermes Agent plugin](https://github.com/chaos-xxl/protocol-chaos/tree/main/integrations/hermes/protocol-chaos) runs both of RUNTIME's passive steps on the client. Before the model answers, it puts a map of the user's open matters into the system prompt, and it can also pick up to three matters and add them to the turn. After the answer, in a background thread, the user's own model decides whether the message changes a matter; if it does, the plugin records the user's words verbatim and folds them into that matter's fields. Both steps fail open. The server receives directory requests, reads by id and the recorded words, never the messages.

## 4. Mapping onto SPEC.md v0.6.1 (not implemented)

| Protocol Chaos (draft 0.3) | OMP | How it maps |
|---|---|---|
| Event id, an opaque server string such as `evt_0001` | `identifier`, a lowercase UUID (SPEC 1.2, RUNTIME 3.1) | A UUIDv5 of the origin and our id: stable across exports, and derived from neither path, title nor content. Our id goes in `protocolchaos.id`. |
| Revisions: immutable, one per change, each with an id | `rev`, a self-targeting `supersedes`, `ancestors` (SPEC 3.3.1) | One to one. Our integer `version` becomes the informational `version`. |
| `title` | `title` | Same. |
| `facts` (`goal`, `constraint`, `plan`) and `progress` | `body`, as `application/json` | Maps. Only a tag tells a receiver that the body is a matter ([#48](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/48)). |
| `state` | No standard field ([#50](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/50)) | `protocolchaos.state` (PC-1) |
| Parents, each with a strength | `links` with a custom `rel` (SPEC 3.2) | `rel: "protocolchaos.part_of"`, with the strength as a link extension key (PC-1) |
| Refs to people, places and things | `links` with `rel: "relates_to"` | To the Entity's memory, or a plain-string target for a description |
| Accounts, with their `source` | One `text/plain` memory per Account, linked from the matter with `supported_by` | Partly (PC-5) |
| The Accounts each change rests on (`sourceAccountIds`) | Attribution per revision; `links` describe the whole object | Partly. A snapshot can list every Account the matter rests on, but not which change rests on which. |
| The writer of each change, `{kind: "agent", id}` | `provenance`: `agent:<id>` as `authored` or `edited` | Maps |
| Undo: a Revision that reverts another | A new revision | Maps |
| No deletion (PC §13) | Tombstones (SPEC 3.3.4) and `forget` (RUNTIME 4.4) | We would export none. Importing an export that carries tombstones needs a forget we don't have. |
| Import only into an empty repository | The receiving rule (RUNTIME 3.2) | Importing into a store in use needs a merge path we don't have. |

[#91](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/91) has the full examples: a matter as one memory of a snapshot, and the Account its plan rests on.

## 5. Proposals

### PC-1. A matter convention under the dot-prefix rule

- `protocolchaos.state`, with the six values of section 2. It says where a matter stands in a person's life. Whether the record is still current is a separate question, which `valid_until`, `supersedes` and tombstones already answer, so we agree with [#50](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/50) that `status` stays out of the core. The value no lifecycle field can express is the most common one: on 2026-11-16, 62 of the author's 142 matters were `dormant`, open but untouched.
- `rel: "protocolchaos.part_of"`, with a link extension key `protocolchaos.strength` (`strong`, `normal` or `weak`).
- If other matter-grain or task-grain stores want the same fields, a shared convention could drop the prefix. We don't ask for them in the core.

### PC-2. Refusing, as a declared alternative to branching (RUNTIME 3.2, 4.7)

Under the receiving rule, a write whose `supersedes` names an older revision while a newer head exists is concurrent, so it lands as a second head and `remember` answers `branched`. Protocol Chaos refuses such a write, and so does ContextNest ([#89](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/89)). For a single value such as a matter's progress, a second head leaves two agents' versions to be reconciled later, usually without the user present.

Proposed: a capability in 4.7, for example `"concurrent_writes": "branch" | "refuse"`. With `refuse`, such a `remember` answers `rejected` with a reason such as `conflict` and `heads` naming the current head, and the caller reads again. As Part 7 stands, every runtime profile requires Part 3, so a store that refuses cannot conform. The trade-off is that a refusing store needs its writers online when they write; Protocol Chaos does not support offline creation (PC §13).

`refuse` alone reads as if every write to the store is checked. A store whose check covers only the writers that go through the runtime declares that as well, for example `"concurrent_writes_scope": "runtime"`; without it, `refuse` means `"store"`. ContextNest's bridge is such a store: its own lock covers the check and the write for writers that go through the bridge, while other `ctx` writers can still land in between until `ctx` has compare-and-swap ([#89](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/89#issuecomment-7568119717)). With `runtime`, a write that was not refused may still land on top of a change the caller never read.

### PC-3. A brief listing call (RUNTIME Part 4)

`recall` needs a query and `lookup` needs an identifier. At least three builds have a listing call they added on their own: the two noted in [#86](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/86), and Protocol Chaos's directory. Proposed, optional and declared in 4.7:

```ts
list(request: ListRequest): ListResponse

type ListRequest = {
  since?: string;                     // the store_version the caller cached
  spaces?: string[];                  // Part 5
  tags?: string[];
  limit?: number; cursor?: string;
};

type ListResponse =
  | { unchanged: true; store_version: string }
  | {
      items: { identifier: string; rev: string; title?: string; tags?: string[]; updated_at?: string }[];
      next_cursor?: string;
      store_version: string;          // changes whenever the store changes
    };
```

It returns no bodies, and only memories that `lookup` would return to the caller, most recently updated first. A cursor stays valid when the store changes, and a changed `store_version` tells the caller that items may have moved between pages (as PC §8.1 does).

### PC-4. Passive calls in the binding (RUNTIME 4.6, 6.1)

As written, `decorate` and `observe` each receive the `Turn`, so the conversation goes to the memory system. They can also run inside the binding, on top of `list`, `lookup` and `remember`: the binding decides locally what a turn needs and what to keep, and the store sees only reads and the words recorded. Proposed: Parts 4 and 6 say that a binding MAY implement `decorate` and `observe` this way, in which case the store receives no turns. A binding-side `decorate` still keeps 4.6's rule that its result is a `recall` result, because it reads only through `lookup`. Section 6 has measurements on how a binding should pick.

### PC-5. Saying that a body is the user's own words (RUNTIME 3.3, SPEC 3.1)

SPEC 3.1 says that a missing `provenance` must not be read as the user's own words, and RUNTIME 1.2 keeps an agent from spoofing who said what. A runtime write can still only hint that a person `instructed`, `approved` or `edited`. Protocol Chaos needs one thing more: this body is the user's words, verbatim, as the client asserts. We record that as the authenticated client's assertion, never as proof (PC §9.2). OMP could carry it in either of two ways:

- a hint value, which we would call `stated` to match the evidence relation, recorded by the system as `{ "id": <the human>, "kind": "human", "contribution": "stated" }` beside the agent's `authored`;
- or an evidence relation `stated` whose target may be a memory, not only a transcript turn.

## 6. Evidence

- **Conformance.** 92 tests check, over MCP and against a server in any language, every server requirement of draft 0.3 that can be checked from outside, at nine levels; the suite's README maps each requirement to its tests ([`conformance/`](https://github.com/chaos-xxl/protocol-chaos/tree/main/conformance)). An [independent Python implementation](https://github.com/chaos-xxl/protocol-chaos/tree/main/implementations/python), written from PROTOCOL.md and the suite's README without reading the reference server or the test source, passes all 89 tests of the eight levels it implements.
- **Use.** Four assistants have shared one store since October 2026. In one measured week, 45 entries were recorded, 41 of them by assistants other than Hermes; of the 54 changes the daily organizer made, 46 rested on words another assistant had recorded. Checked one by one, no wrong fact was found, and nothing was lost or edited across nine daily backups. One person, one week: an observation, not a benchmark.
- **Model-called recall.** With a directory in the prompt and tools to open memories, on [PersistBench](https://arxiv.org/abs/2602.01146), DeepSeek V4 Pro leaked half as often as with every memory in the prompt (6.5% against 12.5%) and missed three times as often (24% against 8%). Qwen3-235B read nothing for 68% of the samples that needed a memory, and a local Qwen3.5-4B read nothing in more than 99% of its answers.
- **Pre-turn picking.** The plugin's picker, which matches title words, attached every needed matter for 26 of 32 requests that needed one, and attached something to 7 of 16 requests unrelated to the user. On 109 labeled messages against the author's own store, the figures were 53 of 67 and 10 of 42 (approximate: the labels predate some of the store's current matters). It missed the 90% bar we set for both measures, and the plugin ships with it off. For `decorate`, returning nothing for a turn that needs nothing is the hard part.

Designs, decision rules written before each run, and later changes are in the READMEs linked from [#91](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/91).

## 7. Not covered

- Deletion and forgetting (PC §13). A mistaken Event is closed as `cancelled`, and nothing is deleted. OMP's tombstones (SPEC 3.3.4) and `forget` (RUNTIME 4.4) are the obvious starting point.
- Matters held by several people, and spaces wider than one user (RUNTIME Part 5).
- Exchange. Our export is our own format, import works only into an empty repository, and there is no OMP exporter or merge on import yet.
- Offline creation. Ids come from the server.

If the group thinks the mapping in section 4 is right, the next step on our side is an exporter that writes it.

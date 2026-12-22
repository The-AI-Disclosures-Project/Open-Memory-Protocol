# Background

The documents behind the Open Memory Protocol (OMP): the scoping note and prior-art survey that set out what a minimal protocol should cover, the essay that started the initiative, and the proposals the working group distilled into the current drafts. The current work is in [SPEC.md](../../core-protocol/SPEC.md) and [RUNTIME.md](../../core-protocol/RUNTIME.md).

## What existing memory systems share

The [scoping note](scoping-note-2026-09.pdf) finds five practices a minimal protocol can standardize; the [prior-art survey](prior-art/)'s convergence analysis reaches similar conclusions:

1. **Persistent memory across sessions.** Memory that survives the end of a conversation.
2. **Scope and ownership.** Every memory tied to a user, project, agent, team or organization.
3. **Lifecycle operations.** Create (remember), read (recall), update, delete (forget).
4. **Selective retrieval.** Agents request the memories relevant to the task, not the whole store.
5. **Controls and policy.** Privacy, access, retention, provenance, permission.

## Documents

| Document | |
|---|---|
| Scoping note, Strauss and Rosenblat, August 2026. Surveys memory implementations across coding harnesses, consumer assistants and enterprise systems, and names the shared primitives a minimal protocol can standardize. | [pdf](scoping-note-2026-09.pdf) |
| Prior-art survey, September 2026 | [prior-art/](prior-art/) |
| Agent Memory System Card, Mila and Mozilla. A documentation format for memory systems; template, reference card and evaluation framework at [`mila-iqia/agent-memory-system-card`](https://github.com/mila-iqia/agent-memory-system-card/). | [md](ams-card.md) |
| The Memory Walled Garden, October 2025 | [md](the-memory-walled-garden/the-memory-walled-garden.md) |

## Old proposals

The contributed proposals (Letta, IBM, AI Disclosures Project, Cognee, PromptOwl, Sapience Labs, and me.md from Block / goose) are in [`old/`](old/), with a summary of each and the superseded revisions. The [September 28 common-ground notes](../exchange-and-runtime/2026-09-28-common-ground.md) compare them.

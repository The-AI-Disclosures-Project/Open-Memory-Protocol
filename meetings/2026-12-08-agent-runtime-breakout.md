# Agent runtime breakout: read-out

Open Memory Protocol coding sprint, 2026-12-08. Breakout: "Agent runtime spec focused group (interaction between memory system and agent)". Members: Chris Riley, Siva Ragavan, Sruly Rosenblat, Taylor Dolezal.

Section numbers refer to [RUNTIME.md](../core-protocol/RUNTIME.md) v0.1 unless they name SPEC.md.

## 1. A runtime is each agent's own way of reaching memory

Two tiers:

- **Tools.** The agent calls the memory system through MCP tools, connectors or plugins. This works today with any agent, so even an agent that never adopts OMP gets a way in.
- **Hooks.** The memory system watches the agent's turns and injects memory. RUNTIME.md proposes both halves as `observe` and `decorate` (4.6). Coding agents have many hooks; web agents have almost none.

## 2. Memory can't be only a tool call

System prompt, then a **memory slot** (pinned memories and profiles, read before any work starts), then tool calls and work.

- Exploratory tool calls should not go out before the agent has read its memory.
- Harnesses load their own memory files at session start (`CLAUDE.md`, `AGENTS.md`, `MEMORY.md`), and some hooks can add context there, but nothing lets a memory system fill that slot in a standard way. `decorate` runs per turn, keyed to what the user just said.
- OMP shouldn't define system prompts, but an endpoint for "memories for your context" may be in scope.

## 3. Procedural memory matters most

Teach the agent to fish; don't hand it a fish.

Models treat a procedure that comes back in a tool result as information, not as steps to follow. Injected through the runtime, it steers far better.

- **Episodic:** what happened in a session.
- **Semantic:** facts and knowledge that hold across sessions.
- **Procedural:** how to do things, runbooks for the agent itself. Highest priority, and the hardest to get from tool calls.

## 4. Hook points beyond the turn

- **Session start:** load pinned memories and profiles, ahead of everything else.
- **Each turn:** watch and inject. Already in the runtime draft (4.6).
- **Sub-agent hand-off:** memory writes a better system prompt for the sub-agent.
- **Context compaction:** memory shapes what the summary keeps.

Adoption idea: build these hooks into an open-source agent library, with OMP as the first protocol to support them.

## 5. Open questions

- **Answers or data?** Does the agent ask memory for an answer, or for data it reasons over? We lean toward data, with the memory system making its contents discoverable.
- **Discoverability:** how does an agent learn what memory holds, without querying it on every turn?
- **Metadata to the agent:** who wrote a memory, when, and what other versions exist. Today's runtimes drop it.
- **Middleware and fan-out:** a standard interface lets one plugin add auth, or search every connected memory system (6.4).

## 6. Gaps we found in the protocol

- **Links into transcripts:** `evidence` can point at a transcript turn (1.1), but nothing says how to address one so another system can follow it. Full transcripts are mostly noise, so a reference back is the right balance.
- **Versioning sources:** we version memories, but not the files they were drawn from.
- **Tiered memory:** a small hot set, then pointers, then raw data. `stub`, `links` and `evidence` can express it, but nothing says how.

## 7. Next steps

1. Open issues for our proposals. The first, loading pinned and procedural memories at session start, is [#100](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/100). The others (sub-agent and compaction hooks, transcript references, tiered memory) stay in these notes for now.
2. Build a reference memory system with these hooks. The first reference implementation becomes what everyone copies.
3. Compare notes with the runtime owners: bring our opinion, then learn what they are building.

Easy sell: moving memory between assistants. Harder sell: runtime hooks that read and inject.

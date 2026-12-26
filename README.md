<p align="center">
  <img src="media/ompi-logo.png" alt="Open Memory Protocol Initiative" width="640">
</p>

<h3 align="center">Hosted at</h3>

<p align="center">
  <a href="https://ai-disclosures.org/"><img src="media/aidp-logo-centred.png" alt="AI Disclosures Project" height="72"></a><br>
  <sub><a href="https://www.codeforsociety.org/">Code for Science &amp; Society</a></sub>
</p>

<h3 align="center">Co-convened with</h3>

<p align="center">
  <a href="https://www.mozilla.org/"><img src="media/mozilla-logo.png" alt="Mozilla" height="51"></a>
  &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.ibm.com/"><img src="media/ibm-logo.png" alt="IBM" height="55"></a>
</p>

---

# Open Memory Protocol Initiative

The [Open Memory Protocol Initiative (OMPI)](https://openmemoryprotocol.org) is building the Open Memory Protocol (OMP), an open protocol for AI-agent memory with two jobs:

- **Moving memory between systems.** One agent or memory system exports its memories, with who wrote them, where they came from and what was forgotten, and another imports them without losing that history ([SPEC.md](core-protocol/SPEC.md), Part 4).
- **Sharing memory through a common runtime.** Agents write, read and forget memories through the same calls (`remember`, `recall`, `forget`), so several agents and tools can work from one memory, with shared memory as an optional profile ([RUNTIME.md](core-protocol/RUNTIME.md), Parts 4 and 5).

It is hosted at the [AI Disclosures Project](https://ai-disclosures.org/) ([Code for Science & Society](https://www.codeforsociety.org/)) and co-convened with IBM and Mozilla. This repository holds the core protocol specification in [`core-protocol/`](core-protocol/), the background documents and the governance documents.

## Supported by

<p align="center">
  <sub>Founding Partners</sub><br>
  <a href="https://elevenlabs.io/"><img src="media/supported-by/elevenlabs.svg" alt="ElevenLabs" height="53"></a>
</p>

<p align="center">
  <sub>Contributors and implementers</sub><br>
  <a href="https://www.cognee.ai/"><img src="media/supported-by/cognee.svg" alt="Cognee" height="52"></a>
  <a href="https://www.cloudflare.com/"><img src="media/supported-by/cloudflare.svg" alt="Cloudflare" height="52"></a>
  <a href="https://www.mastercard.com/"><img src="media/supported-by/mastercard.svg" alt="Mastercard" height="52"></a>
  <a href="https://huggingface.co/"><img src="media/supported-by/huggingface.svg" alt="Hugging Face" height="52"></a>
  <a href="https://www.oreilly.com/"><img src="media/supported-by/oreilly.svg" alt="O'Reilly Media" height="52"></a>
  <a href="https://www.baseten.co/"><img src="media/supported-by/baseten.svg" alt="Baseten" height="52"></a>
  <a href="https://www.langchain.com/"><img src="media/supported-by/langchain.svg" alt="LangChain" height="52"></a>
  <a href="https://neo4j.com/"><img src="media/supported-by/neo4j.svg" alt="Neo4j" height="52"></a>
  <a href="https://www.pinecone.io/"><img src="media/supported-by/pinecone.svg" alt="Pinecone" height="52"></a>
  <a href="https://macpaw.com/"><img src="media/supported-by/macpaw.svg" alt="MacPaw" height="52"></a>
  <a href="https://www.getzep.com/"><img src="media/supported-by/zep.svg" alt="Zep" height="52"></a>
  <a href="https://dare.cmu.edu/"><img src="media/supported-by/dare.png" alt="DARE: A Carnegie Mellon University Project" height="52"></a>
  <a href="https://dosu.dev/"><img src="media/supported-by/dosu.svg" alt="Dosu" height="52"></a>
  <a href="https://causality.ai/"><img src="media/supported-by/causality.svg" alt="Causality" height="52"></a>
  <a href="https://miso.ai/"><img src="media/supported-by/miso.svg" alt="Miso.ai" height="52"></a>
  <a href="https://koodos.com/"><img src="media/supported-by/koodos.svg" alt="Koodos Labs" height="52"></a>
  <a href="https://promptowl.ai/"><img src="media/supported-by/promptowl.png" alt="PromptOwl" height="52"></a>
  <a href="https://spnc.ai/"><img src="media/supported-by/sapience.png" alt="Sapience Labs" height="52"></a>
  <a href="https://speqq.com/"><img src="media/supported-by/speqq.svg" alt="Speqq" height="52"></a>
  <a href="https://egoistmachines.com/"><img src="media/supported-by/egoist-machines.svg" alt="Egoist Machines" height="52"></a>
  <a href="https://www.memoryplugin.com/"><img src="media/supported-by/memoryplugin.svg" alt="MemoryPlugin" height="52"></a>
  <a href="https://joinquantum.ai/"><img src="media/supported-by/quantum-ai-institute.svg" alt="Quantum AI Institute" height="52"></a>
</p>

<p align="center"><b>Block</b> · <b>goose</b> · <b>LlamaIndex</b> · <b>Letta</b> · <b>Basic Memory</b></p>

## Core specification

Start here. These two files are the protocol; everything else in the repository is process, history or code.

| File | What it specifies | Status and key open questions |
|---|---|---|
| **[SPEC.md](core-protocol/SPEC.md)** | **Moving memory.** The memory object (a body plus metadata), the standard fields, provenance, links and lineage, versioning, forgetting, and how a set of memories is exported and imported. | **Not yet v1.0.** Editors' draft v0.6.1, November 25, 2026 ([rendered](https://the-ai-disclosures-project.github.io/Open-Memory-Protocol/)). Open: how revision history is kept (3.3.2), what the export manifest must list (4.1), how copy, move and federation exports behave (4.2), and what each conformance profile requires (Part 6). |
| **[RUNTIME.md](core-protocol/RUNTIME.md)** | **Sharing memory.** The calls an agent uses to write and read memory (`remember`, `recall`, `lookup`, `forget`, `observe`, `decorate`), a capability declaration, shared memory as an optional profile, and conformance profiles. | **Not yet v1.0.** v0.1 proposal from Vasilije Markovic (Cognee), merged December 7, 2026 ([PR #53](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/53)). Open (Part 8): whether an agent may hold the administration functions (R-3), whether the harness and memory system agree on who is in a session before the first write (R-5), how a withdrawal or a risk rating travels to another store (R-2, R-7), and loading memory at session start ([#117](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/117)). |

A third file, BINDING.md (how a memory system is bound to an agent harness), is in review in [PR #109](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/109) and is due to merge before v1.0.

## Current work (as of December 22, 2026)

**Version 1.0 of the Open Memory Protocol is in progress**: Due at the end of December 2026 or the first week of January 2027. 
- OMP is pre-1.0 and has no reference implementation yet. The first target is coding-agent harnesses such as Claude Code, Codex, goose and Letta Code.

**Latest Minutes & Action Items:** Core contributor working session, December 21, 2026 ([minutes, pdf](meetings/2026-12-21-core-contributor-working-session.pdf)). 
- The call agreed on weekly rotating maintainers from January 1, with one approval from another maintainer enough to merge; on two repositories, this one for the specification and a second for reference code and an index of outside implementations; on human-written pull request descriptions; and on renaming "admin" to "binding" and merging it before v1.0.

*Action Items*:

- Vasilije updates [PR #113](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/113) (contributing rules) with the call notes; comments this week.
- Gabe renames "admin" to "binding" in [PR #109](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/109); Vasilije reviews it and tests it with a mock.
- Set up the second repository for reference code and the implementations index, and choose the listing format (owner needed).
- Add the agreed contribution rules to [PR #106](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/106), then prepare the PR template and the readability skill (owner needed).

*Under Discussion*:

- Pull requests: BINDING.md ([#109](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/109)); `prime`, loading memory at session start, RUNTIME 4.6 ([#117](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/117)); and review text for promoting a memory to a wider audience, RUNTIME 5.3 ([#105](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/105)). [All open pull requests](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pulls).
- Proposed protocol changes: what forgetting does to memories derived from the forgotten one ([#98](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/98), [#114](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/114)), signed exports and tombstones ([#97](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/97)), a minimal lifecycle event ([#110](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/110)), and a read-only conformance profile ([#107](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/107)). [All protocol-change issues](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues?q=is%3Aissue+is%3Aopen+label%3Aprotocol-change).

How the drafts came out of the contributed proposals: the [September 28 notes](meetings/2026-09-28-common-ground.md) and the [background documents](background/).

## Timeline

- **End of December 2026 / Early 2027:** Version 1.0 released.
- **January – February 2027:** Implementation and testing against v1.0.
- **March – April 2027:** Official protocol launch.
- **End of 2027:** OMP moves to the Agentic AI Foundation (AAIF), Linux Foundation.

## Implementations

### Reference implementations

*Coming soon. Watch this space.*

### Third-party implementations

*Coming soon. Watch this space.*

## Testing

### Conformance tests

*Coming soon. Watch this space.*

## Why an open memory protocol

Agent memory is persistent context that affects future model or agent behavior: user-provided facts, model- or agent-derived summaries, project instructions, prior decisions and actions, tool outputs, and references to underlying transcripts or artifacts. It is scoped to a user, project, organization, or shared group, and is distinct from a raw chat export. A memory system selects, transforms, organizes, retrieves, and expires information for future use.

The coding-agent harnesses surveyed (Claude Code, Codex, goose, OpenClaw, Letta Code, and others) all implement memory, but each uses a different convention: `AGENTS.md`, `MEMORY.md`, `USER.md`, `HUMAN.md`. Developers cannot move a stateful agent from one harness to another. Enterprises cannot switch memory providers without re-ingesting derived memory objects. Open-source memory projects duplicate one another because there is no shared object model, provenance format, or exchange format to converge on. Provenance is lost when memory is copied, and permissions that meant something in one system do not survive export. OMP aims to be the thinnest layer that addresses this while leaving storage backends, ownership models and internal architectures to implementers.

## Repository layout

Current first, history last. AI agents: start with [AGENTS.md](AGENTS.md).

```
core-protocol/SPEC.md        current: the memory object, export and import (editors' draft v0.6.1)
core-protocol/RUNTIME.md     current: the runtime and shared memory (v0.1 proposal)
core-protocol/README.md      the two core files, their status and open questions
core-protocol/schema/        PRE-v1 JSON Schemas of the memory object and an export, open fields marked
meetings/                    current: minutes, call notes and decisions for the drafts
community/contributing.md    how to take part: issues, pull requests, meetings
GOVERNANCE.md                how decisions are made
MAINTAINERS.md               who the maintainers are and whose week it is to triage
AI_POLICY.md                 rules for contributing with AI tools
background/                  history: scoping note, prior-art survey, AMS card, the Memory Walled Garden essay
background/old/              history: the contributed proposals that SPEC.md and RUNTIME.md replaced
community/history.md         history: dated events and convenings
AGENTS.md · CLAUDE.md        guide for AI agents (CLAUDE.md imports AGENTS.md and AI_POLICY.md)
SECURITY.md · LICENSE        security policy, license
media/ · tools/              logos, the HTML and EPUB build of SPEC.md, the schema check
.github/ · .claude/          the spec render workflow; the repository maintenance skill and link check
```

Code is not in this repository: reference code and the index of outside implementations go in [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations).

## How to contribute

- Issues and pull requests against the two core files, [SPEC.md](core-protocol/SPEC.md) and [RUNTIME.md](core-protocol/RUNTIME.md). Process and meetings: [community/contributing.md](community/contributing.md). Using AI tools? Read the [AI policy](AI_POLICY.md).
- Discussion: [Discord](https://discord.gg/7emZPWAjHf) (by application) or [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org).

## Governance

Decisions go through a Technical Steering Group under the rules in [GOVERNANCE.md](GOVERNANCE.md): lazy consensus among maintainers, simple-majority TSG votes for unresolved questions, two-thirds for breaking changes. Contributions use a DCO sign-off. OMP moves to the Agentic AI Foundation by the end of 2027; the AI Disclosures Project / CS&S stewards it until then. How the initiative got here: [community/history.md](community/history.md).

## License

- Specification documents: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Code in this repository: [Apache 2.0](LICENSE)

---

<p align="center">
  <sub><b>Specification</b></sub><br>
  <a href="core-protocol/SPEC.md"><strong>SPEC.md</strong></a> · <a href="core-protocol/RUNTIME.md"><strong>RUNTIME.md</strong></a>
</p>

<p align="center">
  <sub><b>Project</b></sub><br>
  <a href="https://openmemoryprotocol.org"><strong>Site</strong></a> · <a href="#implementations"><strong>Implementations</strong></a> · <a href="community/contributing.md"><strong>Contribute</strong></a> · <a href="background/"><strong>Background</strong></a>
</p>

<p align="center">
  <sub><b>Discord</b></sub><br>
  <a href="https://discord.gg/7emZPWAjHf"><strong>Join the Discord</strong></a>
</p>

<p align="center">
  <sub><b>Social</b></sub><br>
  <a href="https://www.linkedin.com/company/open-memory-protocol"><strong>LinkedIn</strong></a>
</p>

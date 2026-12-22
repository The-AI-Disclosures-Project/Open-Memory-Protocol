<p align="center">
  <img src="media/ompi-logo.png" alt="Open Memory Protocol Initiative" width="640">
</p>

<p align="center">
  <a href="https://openmemoryprotocol.org"><strong>Site</strong></a> ·
  <a href="https://the-ai-disclosures-project.github.io/Open-Memory-Protocol/"><strong>Working spec (v0.6)</strong></a> ·
  <a href="working-group/background/"><strong>Background</strong></a> ·
  <a href="prototypes/"><strong>Prototypes</strong></a> ·
  <a href="https://ompi.fly.dev"><strong>Live demo</strong></a> ·
  <a href="GOVERNANCE.md"><strong>Governance</strong></a> ·
  <a href="docs/contributing.md"><strong>Contribute</strong></a> ·
  <a href="https://discord.gg/7emZPWAjHf"><strong>Discord</strong></a>
</p>

<p align="center">
  <sub><b>Hosted at</b></sub><br>
  <a href="https://ai-disclosures.org/"><img src="media/aidp-logo-centred.png" alt="AI Disclosures Project" height="72"></a>
</p>

<p align="center">
  <sup><b>Co-convened with</b></sup><br>
  <a href="https://www.mozilla.org/"><img src="media/mozilla-logo.png" alt="Mozilla" height="51"></a>
  &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.ibm.com/"><img src="media/ibm-logo.png" alt="IBM" height="55"></a>
</p>

---

# Open Memory Protocol Initiative

The [Open Memory Protocol Initiative (OMPI)](https://openmemoryprotocol.org) is building the Open Memory Protocol (OMP), an open protocol for AI-agent memory with two jobs:

- **Moving memory between systems.** One agent or memory system exports its memories, with who wrote them, where they came from and what was forgotten, and another imports them without losing that history ([SPEC.md](SPEC.md), Part 4).
- **Sharing memory through a common runtime.** Agents write, read and forget memories through the same calls (`remember`, `recall`, `forget`), so several agents and tools can work from one memory, with shared memory as an optional profile ([RUNTIME.md](RUNTIME.md), Parts 4 and 5).

It is hosted at the [AI Disclosures Project](https://ai-disclosures.org/) ([Code for Science & Society](https://www.codeforsociety.org/)) and co-convened with IBM and Mozilla. This repository holds the working specification, the contributed proposals, prototypes and the governance documents.

## Current work

**Version 1.0 is in progress**, due at the end of December 2026 or the first week of January 2027. OMP is pre-1.0 and has no reference implementation yet. The first target is coding-agent harnesses such as Claude Code, Codex, goose and Letta Code.

**Latest call:** core contributor working session, December 21, 2026 ([minutes, pdf](working-group/exchange-and-runtime/2026-12-21-core-contributor-working-session.pdf)). The call agreed on weekly rotating maintainers from January 1, with one approval from another maintainer enough to merge; on two repositories, this one for the specification and a second for reference code and an index of outside implementations; on human-written pull request descriptions; and on renaming "admin" to "binding" and merging it before v1.0.

Two drafts are open for review:

- **The memory object:** [SPEC.md](SPEC.md), editors' draft v0.6.1 of November 25, 2026 ([rendered](https://the-ai-disclosures-project.github.io/Open-Memory-Protocol/)). It defines a memory as a body plus metadata, the standard fields, provenance, links and lineage, versioning, forgetting, and how a set of memories is exported and imported. Revision history, the export manifest, transfer intent and conformance are still marked "needs work".
- **The runtime:** [RUNTIME.md](RUNTIME.md), the runtime and shared-memory v0.1 proposal from Vasilije Markovic (Cognee), merged December 7, 2026 ([PR #53](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/53)). It proposes the calls an agent uses to write and read memory (`remember`, `recall`, `lookup`, `forget`, `observe` and `decorate`), a capability declaration, shared memory as an optional profile, and conformance profiles. Its open questions are in Part 8.

Under discussion:

- Pull requests: binding a memory system to an agent harness, a third spec surface due before v1.0 ([#109](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/109)); `prime`, loading memory at session start, RUNTIME 4.6 ([#117](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/117)); and review text for promoting a memory to a wider audience, RUNTIME 5.3 ([#105](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/105)). [All open pull requests](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pulls).
- Proposed protocol changes: what forgetting does to memories derived from the forgotten one ([#98](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/98), [#114](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/114)), signed exports and tombstones ([#97](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/97)), a minimal lifecycle event ([#110](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/110)), and a read-only conformance profile ([#107](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/107)). [All protocol-change issues](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues?q=is%3Aissue+is%3Aopen+label%3Aprotocol-change).

Timeline:

- **End of December 2026 or first week of January 2027:** version 1.0 of the specification.
- **January–February 2027:** implementation and testing against v1.0.
- **March–April 2027:** launch.
- **By the end of 2027:** OMP moves to the Agentic AI Foundation.

How the drafts came out of the contributed proposals: the [September 28 notes](working-group/exchange-and-runtime/2026-09-28-common-ground.md) and the [background documents](working-group/background/).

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

## Why an open memory protocol

Agent memory is persistent context that affects future model or agent behavior: user-provided facts, model- or agent-derived summaries, project instructions, prior decisions and actions, tool outputs, and references to underlying transcripts or artifacts. It is scoped to a user, project, organization, or shared group, and is distinct from a raw chat export. A memory system selects, transforms, organizes, retrieves, and expires information for future use.

The coding-agent harnesses surveyed (Claude Code, Codex, goose, OpenClaw, Letta Code, and others) all implement memory, but each uses a different convention: `AGENTS.md`, `MEMORY.md`, `USER.md`, `HUMAN.md`. Developers cannot move a stateful agent from one harness to another. Enterprises cannot switch memory providers without re-ingesting derived memory objects. Open-source memory projects duplicate one another because there is no shared object model, provenance format, or exchange format to converge on. Provenance is lost when memory is copied, and permissions that meant something in one system do not survive export. OMP aims to be the thinnest layer that addresses this while leaving storage backends, ownership models and internal architectures to implementers.

## Code

| Prototype | Targets | |
|---|---|---|
| Cloudflare example, OMP gateway and memory stores on Workers with Cloudflare Artifacts storage | v0.5 minimal profile | [irvinebroque/omp-cloudflare](https://github.com/irvinebroque/omp-cloudflare) |
| omp-live, three memory systems and a coding agent kept in sync | OMP interchange records | [ompi.fly.dev](https://ompi.fly.dev) · [source](https://github.com/SrulyRosenblat/ompi-foo-camp/tree/main/omp-live) |
| Python loader / validator | Letta v0.2 draft | [prototypes/python-loader-validator/](prototypes/python-loader-validator/) |

## Repository layout

```
working-group/exchange-and-runtime/   decisions, open questions and call notes for the current draft
working-group/background/             scoping note, prior-art survey, AMS card, the Memory Walled Garden essay; old/ holds the contributed proposals
prototypes/                           experimental code
docs/                                 contributing guide, history
media/                                logos
SPEC.md · GOVERNANCE.md · SECURITY.md · LICENSE · README.md
```

## How to contribute

- Issues and pull requests against the latest version, the [runtime and shared-memory v0.1 proposal](RUNTIME.md); proposals go in `working-group/background/old/`. Process, meetings and code conventions: [docs/contributing.md](docs/contributing.md).
- Discussion: [Discord](https://discord.gg/B8Fhcech4) (by application) or [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org).

## Governance

Decisions go through a Technical Steering Group under the rules in [GOVERNANCE.md](GOVERNANCE.md): lazy consensus among maintainers, simple-majority TSG votes for unresolved questions, two-thirds for breaking changes. Contributions use a DCO sign-off. An external governance review in months 12–24 assesses the long-term home, with continued AI Disclosures Project / CS&S stewardship as the default. How the initiative got here: [docs/history.md](docs/history.md).

## License

- Specification documents: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Code in this repository: [Apache 2.0](LICENSE)

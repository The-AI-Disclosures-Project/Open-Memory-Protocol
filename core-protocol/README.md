# Core protocol

The Open Memory Protocol (OMP) specification. These files are the protocol; everything else in the repository is process, history or context.

| File | What it specifies | Status and key open questions |
|---|---|---|
| [SPEC.md](SPEC.md) | Moving memory: the memory object, provenance, links, versioning, forgetting, export and import | **Not yet v1.0.** Editors' draft v0.6.1, November 25, 2026 ([rendered](https://the-ai-disclosures-project.github.io/Open-Memory-Protocol/)). Open: how revision history is kept (3.3.2), what the export manifest must list (4.1), how copy, move and federation exports behave (4.2), and what each conformance profile requires (Part 6). |
| [RUNTIME.md](RUNTIME.md) | Sharing memory: the calls an agent uses to write, read and forget memories, and shared memory as an optional profile | **Not yet v1.0.** v0.1 proposal from Vasilije Markovic (Cognee), merged December 7, 2026 ([PR #53](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/53)). Open (Part 8): whether an agent may hold the administration functions (R-3), whether the harness and memory system agree on who is in a session before the first write (R-5), how a withdrawal or a risk rating travels to another store (R-2, R-7), and loading memory at session start ([#117](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/117)). |

BINDING.md, how a memory system is bound to an agent harness, is in review in [PR #109](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pull/109) and goes in this folder when it merges.

Machine-readable PRE-v1 JSON Schemas of these drafts, with every unfinished or ambiguous field marked, are in [`schema/`](schema/).

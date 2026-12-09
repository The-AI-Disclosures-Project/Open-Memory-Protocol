# OMP Gemini CLI Adapter

Export/import adapter for **[SPEC.md v0.6](../../../SPEC.md)** targeting **Gemini CLI's saved-memory
file** (`~/.gemini/GEMINI.md`) as its backend. It reads and writes an OMP export in bundle form
(`manifest.json` + `memories.jsonl`, SPEC 4.1). Standard library only.

Profile claimed: **`minimal`** (SPEC 3.7). No runtime calls (`remember` / `recall` / `lookup` /
`forget`) and no MCP server; see *Gaps vs full spec* below.

## What it bridges

| Gemini CLI reality | OMP concept | Adapter behavior |
|---|---|---|
| `- <fact>` bullet under `## Gemini Added Memories` | **Memory object** | One bullet = one memory; `body` = the fact text |
| No ids | `identifier` | UUID5 of the normalized fact text (a repeated fact gets `#2`, `#3` in the key) |
| No revisions | `rev` | Content hash of the record |
| Every other line of GEMINI.md (project context, other headings, blank lines) | Not a memory | Kept verbatim with its line position on the first record (`gemini.other_lines`), so import rebuilds the file byte for byte |
| File mtime | `created_at` | Set on export, restored on import |
| No kinds, tags, links, history | `tags`, `links`, revisions | Absent; see *Gaps vs full spec* |

Records from another store (no `gemini.*` fields) are appended under a new
`## Gemini Added Memories` heading, one bullet each; multi-line bodies are collapsed to one line,
as Gemini CLI's own `sanitizeFact` does.

## Install

```bash
pip install -e tools/adapters/gemini-cli
```

No dependencies. Python 3.10+.

## Quick start

```bash
omp-gemini-cli export ~/.gemini/GEMINI.md ./bundle   # GEMINI.md -> bundle directory
omp-gemini-cli import ./bundle ./GEMINI.md           # bundle directory or inline-form .json -> GEMINI.md
```

Without installing: `PYTHONPATH=tools/adapters/gemini-cli/src python -m gemini_cli_adapter --help`.

## Files on disk

```
~/.gemini/
  GEMINI.md               # Gemini CLI global context file; memories are the bullets under the heading
  .omp-origin-gemini      # store origin, minted once on first export (SPEC 4.1) and reused after

<bundle>/
  manifest.json           # protocol_version, origin, profiles: [minimal], intent: copy, file checksum
  memories.jsonl          # one memory object per line
```

## Source format

Confirmed by reading `google-gemini/gemini-cli` source (no Gemini code was run):

| What | Value | Source |
|---|---|---|
| Heading | `## Gemini Added Memories` (`MEMORY_SECTION_HEADER`) | `packages/core/src/tools/memoryTool.ts` |
| Bullet | `- ${processedText}`, one line per fact | same file, `computeGlobalMemoryContent` |
| Fact sanitising | `\r`/`\n` -> space, trim, leading `-` runs stripped, `<` `>` -> space | same file, `sanitizeFact` |
| Section extent | from the first heading to the next `\n## ` (or end of file); new bullets go at the end of the section; a missing heading is appended after a blank line | same file |
| File | `GEMINI.md` in `~/.gemini/` | same file; `packages/core/src/config/storage.ts` |

Commit read: `41599ce29f4f088afd0126fa5ae7103ea943e946`. Later commits (`7504259d`, building on
google-gemini/gemini-cli#25716) removed the `save_memory` append code in favour of prompt-driven
editing; `getGlobalMemoryFilePath()` still returns `~/.gemini/GEMINI.md`. So the format above is
what every GEMINI.md written by `save_memory` contains; the adapter reads and writes it and keeps
any other content verbatim.

## Gaps vs full spec

| Spec element | Status | Notes |
|---|---|---|
| Stable `identifier` | Derived | A bullet has no id; editing its text mints a new identifier |
| `type`, `tags`, `links`, `evidence` | Absent | A `[[name]]` in a fact stays text |
| Revision history (`ancestors`, `supersedes`) | Absent | GEMINI.md keeps only the current text |
| `forget` | Not claimed | The native format has no delete beyond editing the file |
| Runtime calls, MCP | Not implemented | Export/import only |
| Conformance-kit checks | Not run | Left to #67 |

## Development

Both scripts run in Docker (`python:3.12-slim`, override with `IMAGE=`) as the calling user, with
HOME and all output under `tools/adapters/gemini-cli/out/` (gitignored); the source tree is
mounted read-only.

```bash
tools/adapters/gemini-cli/scripts/roundtrip.sh [GEMINI.md]   # offline; default examples/GEMINI.md
tools/adapters/gemini-cli/scripts/test.sh                    # ruff format/check + pytest
```

`test.sh` fetches pinned `pytest` and `ruff` wheels once, then runs with `--network none`.
Outside Docker: `pip install -e 'tools/adapters/gemini-cli[dev]'`, then
`pytest tools/adapters/gemini-cli/tests`.

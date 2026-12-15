---
name: omp-gemini-cli
description: Move Gemini CLI saved memories (the bullets under "## Gemini Added Memories" in ~/.gemini/GEMINI.md) to and from an Open Memory Protocol (OMP) v0.6 export bundle. Use when the user asks to export, back up, migrate or import Gemini CLI memories, or to work with the omp-gemini-cli CLI. Triggers on "Gemini memories", "GEMINI.md", "export memories", "import memories", "omp".
---

# OMP Memory — Gemini CLI Adapter (Skill)

CLI for OMP export/import (SPEC 4.1 bundle form) over Gemini CLI's saved-memory file. There is no
MCP server and no runtime calls; this adapter moves whole stores, it does not search or edit them.

## Quick start

The binary is `omp-gemini-cli` (installed via `pip install -e tools/adapters/gemini-cli`), or run
`PYTHONPATH=tools/adapters/gemini-cli/src python -m gemini_cli_adapter` without installing.

```bash
omp-gemini-cli --help
omp-gemini-cli export ~/.gemini/GEMINI.md ./bundle   # -> bundle/manifest.json + bundle/memories.jsonl
omp-gemini-cli import ./bundle ./GEMINI.md           # bundle dir or inline-form .json -> GEMINI.md
```

## Command reference

| CLI | Purpose |
|---|---|
| `export <GEMINI.md> <outdir>` | One memory per bullet under `## Gemini Added Memories`; every other line rides on the first record so the file can be rebuilt byte for byte. Prints the memory count. |
| `import <export> <GEMINI.md>` | Rebuilds GEMINI.md from a bundle directory or an inline-form JSON file. Records from another store are appended under a new `## Gemini Added Memories` heading. Overwrites the target file. |

## Recipes

```bash
# inspect what would move
omp-gemini-cli export ~/.gemini/GEMINI.md ./bundle
jq -r '.body' ./bundle/memories.jsonl

# restore into a scratch file first, then diff before replacing the real one
omp-gemini-cli import ./bundle ./GEMINI.restored.md
diff ~/.gemini/GEMINI.md ./GEMINI.restored.md
```

## Output guidance for agents

- `import` overwrites its target. Import to a new path and diff before touching `~/.gemini/GEMINI.md`.
- Identifiers are derived from fact text, so an edited fact exports under a new identifier.
- `memories.jsonl` is one JSON object per line; use `jq` rather than parsing by hand.

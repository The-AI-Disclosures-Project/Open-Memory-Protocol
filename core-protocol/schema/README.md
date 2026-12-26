# JSON Schemas (PRE-v1)

Machine-readable versions of the current drafts, for checking an implementation's data. They are **PRE-v1**: written from [SPEC.md](../SPEC.md) editors' draft v0.6.1 and the [RUNTIME.md](../RUNTIME.md) v0.1 proposal, with the December 21, 2026 [minutes](../../meetings/2026-12-21-core-contributor-working-session.pdf), and not an adopted standard. They will be replaced by v1 schemas when version 1.0 is published. Where a schema and SPEC.md or RUNTIME.md disagree, the draft text wins and the schema is the bug.

| File | What it checks |
|---|---|
| [`memory-object-PRE-v1.schema.json`](memory-object-PRE-v1.schema.json) | One memory object (SPEC.md Part 1), plus the fields RUNTIME.md proposes (`consent`, `risk`, `access`) |
| [`export-PRE-v1.schema.json`](export-PRE-v1.schema.json) | An export: the manifest (SPEC.md 4.1) in inline or bundle form, tombstone records (3.3.4), and the audit-profile rules a schema can check (Part 6) |

Every top-level field carries two annotations that validators ignore and readers should not:

- `x-omp-status`: `draft` (in SPEC.md, no open question found), `needs-work` (SPEC.md marks the section needs work), `proposed` (in a Proposed block or in RUNTIME.md, not yet in SPEC.md's field table) or `ambiguous` (the text is unclear, or SPEC.md and RUNTIME.md disagree).
- `x-omp-open`: what is unsettled, with the section or issue that holds it.

The biggest open points: SPEC.md makes `media_type` required and RUNTIME.md makes it optional; RUNTIME.md uses `evidence` where SPEC.md uses `supported_by` links, and makes `created_at` optional at runtime; RUNTIME.md names a `body_schema` field SPEC.md does not have; `intent` is required in 4.1 but not under Proposed U-13; profile names are not fixed; no format is defined for `protocol_version`, `scope`, contributor `id` or `origin`; and exports have no signature or encryption yet (#96, #97).

A schema checks the shape of data, not behaviour: what `forget` does, how a move export completes, or whether a `checksum` is correct. Those need the conformance tests, which are not written yet.

To check the schemas against every example in the drafts: `pip install jsonschema && python3 tools/schema-check/check_schemas.py .` Every JSON example in SPEC.md and RUNTIME.md validates.

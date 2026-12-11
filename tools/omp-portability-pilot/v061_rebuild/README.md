# OMP v0.6.1 exchange fixture (rebuild candidate)

This directory contains small, synthetic bundle-form inputs for a corrected portability run. It replaces the obsolete assumptions in `../conformance_fixture.json` for any new v0.6.1-oriented work. It is a fixture and scenario plan, **not** a conformance test suite or a result.

## Spec baseline

Built against the repository's `SPEC.md` editors' draft v0.6.1, fetched from `main` on 2026-12-09 (blob SHA `dfabe850c6655c6a12990fbd9bdcfe660b44710b`). Re-fetch and record the spec revision before publishing results. The workspace's `omp-sprint/` checkout is older than this baseline.

## Files and order of operations

Each `case-*` directory is a separate bundle export. Import and exercise them in order against one receiving store:

1. `case-01-history/`: import two revisions of one memory plus a second memory from `store:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa`. The history is declared in `selection`; the receiver must use `rev` and self-targeting `supersedes` links to interpret revision ancestry, not file order, timestamps, or the informational `version` label.
2. Re-import `case-01-history/` and record whether the same `(origin, identifier, rev)` records are duplicated.
3. `case-02-forgets/`: import a revision tombstone for the first memory and a whole-identifier tombstone for the second.
4. Re-import `case-01-history/`. The forgotten revision must not be restored; the later revision of the first memory remains available; the retired second identifier must not be restored.
5. `case-03-other-origin/`: import a memory with the same UUID identifier as the retired second memory, but from `store:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb`. Its global identity is distinct because the origin differs.

The fixtures use the minimal profile. They intentionally omit checksums, which are audit-profile requirements, and omit signatures, which are not required by the v0.6.1 tombstone shape. The objects include provenance, a standard link, and an `x_fixture` extension as optional preservation probes; they do not claim audit-profile coverage. No API, transport, access-control policy, derived-store cleanup, or agent utility is specified by these files.

## What to record in a run

Record the adapter and store versions, the exact `SPEC.md` revision, each import/export operation, the receiver-local IDs if assigned, and a field-level comparison for `identifier`, `rev`, `version`, body, links, provenance, `x_fixture`, and tombstones. Report unsupported behavior as unsupported rather than treating it as data loss without context. A second independently authored implementation must run the same inputs and sequence before describing the result as cross-implementation interoperability evidence.

| Step | Input / operation | Expected invariant |
|---|---|---|
| 1 | Import `case-01-history/` | Keep the two revisions of UUID `1111…` as one memory history; interpret `rev-b` as superseding `rev-a`; preserve the optional extension. |
| 2 | Import `case-01-history/` again | Do not create duplicate copies of an already-held `(origin, identifier, rev)`. |
| 3 | Import `case-02-forgets/` | Forget only `rev-a` for UUID `1111…`; retire all revisions of UUID `2222…` for origin A. |
| 4 | Replay `case-01-history/` | Do not resurrect `rev-a` or the retired UUID `2222…`; keep the unaffected `rev-b`. |
| 5 | Import `case-03-other-origin/` | Keep UUID `2222…` from origin B as a distinct global identity. |

## Fixture status

This is a local rebuild candidate. It has not been run against the FMP prototype, Portable Memory, Ben's eval adapter interface, or a second implementation. Do not cite it as a passing conformance result.

# OMP portability pilot

This is a small, synthetic fixture pack for a follow-up portability experiment. It is not a conformance suite, reference implementation, or result. It is intentionally separate from the earlier FMP v0.1 pilot, whose scripts and outputs use legacy test assumptions documented in `omp_portability_eval/OMP_V06_ALIGNMENT.md` in the local working notes.

## Contents

- `v061_rebuild/`: bundle-form OMP exchange inputs and an operation sequence for a corrected portability run.
- `adapter.py`: a local FMP-backed storage adapter candidate. It keeps OMP origin/revision/tombstone bookkeeping in SQLite side tables and stores each full OMP object in FMP inference metadata. This is a custom adapter convention, not native FMP v0.1 support.
- `run_eval.py` and `run_fixture_scenario.py`: repeatable runners for Ben's conformance/fuzz routines and the local fixture sequence.
- `run_portable_memory_interop.py`: checks the same fixture against MacPaw Portable Memory's published OMP adapter.
- `RUN_REPORT.md`: results from the local evaluation against harness commit `f7f871c`.
- `FOLLOWUP_REPORT_DRAFT.md`: concise summary of the follow-up evaluation, also posted as a comment on issue #80.
- `vendor/fmp_v01/fmp/`: the small FMP v0.1 schema and SQLite store copied from the earlier local pilot so this candidate can be run independently of that scratch package.

The adapter now follows the `ExchangeCapable` method signatures from Ben's `omp-eval` branch (`ben/mussel`, `tools/omp-eval/omp_eval/adapter.py`, commit `f7f871c`): inline and bundle import/export, `ImportReport`, `format_style="spec_flat"`, and archive selection. It preserves imported record objects and deduplicates by `(origin, identifier, rev)`: identical repeats count as duplicates, while a differing object with the same key is reported as an error and leaves the stored copy unchanged. It stores string-valued `body` fields as FMP inference content; it does not materialize external `body_uri` assets. Runtime access control and signatures are outside this adapter, and audit-profile checksum enforcement is not implemented. The adapter was exercised against the pinned conformance and fuzz routines; see `RUN_REPORT.md` for exact results and limitations. This is a bounded local evaluation, not full protocol conformance or independent end-to-end interoperability.

For a local harness checkout, put the `omp-eval` package, this directory, and `vendor/fmp_v01` on `PYTHONPATH`, then pass `--adapter adapter:FMPExchangeAdapter`. To reproduce the recorded evaluation from the workspace root:

```bash
PYTHONPATH=omp-eval-review/tools/omp-eval:omp-sprint/tools/omp-portability-pilot/vendor/fmp_v01:omp-sprint/tools/omp-portability-pilot \
  python omp-sprint/tools/omp-portability-pilot/run_eval.py --bundle-count 50 --seed 1337
```

The class uses an in-memory FMP database by default. Use an explicit path when constructing it directly for a persistent store.

The independent Portable Memory comparison is reproducible with its SDK checkout on `PYTHONPATH`:

```bash
PYTHONPATH=portable-memory-review:omp-sprint/tools/omp-portability-pilot \
  python omp-sprint/tools/omp-portability-pilot/run_portable_memory_interop.py
```

## Spec baseline

The fixture follows the Open Memory Protocol `SPEC.md` editors' draft v0.6.1 as fetched from the repository's `main` branch on 2026-12-09 (file blob SHA `dfabe850c6655c6a12990fbd9bdcfe660b44710b`). Re-fetch and record the spec revision before publishing any result. The local `omp-sprint/` checkout used during preparation may lag behind `main`.

The inputs declare the minimal profile. They use a bundle manifest for origin, lowercase UUID identifiers, opaque revision IDs, self-targeting `supersedes` links, informational `version` labels, and separate tombstone records. Checksums and signatures are deliberately omitted because this fixture does not claim audit-profile coverage and the spec does not require signed tombstones.

## Evaluation status

The adapter has now been run against Ben's conformance and fuzz routines, and the rebuilt fixture has been checked against MacPaw's independent OMP adapter. The independent result is mixed: a single record round-trips, but history loses an older revision and the separate tombstone-file case is not accepted. See `RUN_REPORT.md` for details and limits. The files in this directory are proposed for inclusion in the repository; merge will make the results reproducible directly from GitHub.

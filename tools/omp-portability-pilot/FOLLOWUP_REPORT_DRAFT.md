# Follow-up: OMP exchange adapter and independent implementation check

This follow-up extends the exploratory FMP v0.1 report. It is a bounded exchange pilot, not a full OMP conformance claim.

## Method

- Implemented a local FMP-backed adapter against Ben's `ExchangeCapable` interface and interchange codec at `EconoBen/Open-Memory-Protocol`, branch `ben/mussel`, commit `f7f871c`.
- Ran the corrected three-bundle fixture under `v061_rebuild/`.
- Ran Ben's capability-gated conformance and fuzz routines against the adapter.
- Independently exercised MacPaw Portable Memory's published OMP adapter from `MacPaw/portable-memory` `main`, commit `f79de2f`.

## Results

- **FMP-backed adapter:** 14 conformance checks passed, 0 failed, 18 N/A. This includes 11 minimal-profile and 3 audit-profile checks. Shared-memory, Markdown, runtime, and passive capabilities were outside the adapter's scope.
- **Fuzz:** 6 passed, 0 failed at seed 1337 and 50 bundles. The 50-record in-memory run reported about 12,046 imports/second; this is a small pilot measurement, not a general throughput claim.
- **Fixture lifecycle:** first import stored 3 records; repeat import counted all 3 as duplicates; 2 tombstones were applied; replay skipped both forgotten identities; the same UUID under another origin remained distinct.
- **Portable Memory independent check:** a one-record bundle round-tripped with fields preserved after normalizing the manifest's default origin. The three-record history bundle imported into a valid `.mem` bundle but re-exported only 2 records: `rev-a` was lost while `rev-b` and the unrelated record remained. The tombstone-only bundle was rejected because this adapter expected a memories file and did not read the separate `tombstones.jsonl` fixture file.

## Interpretation

The FMP adapter passes the exercised checks, but this is not full OMP conformance. The independent comparison is mixed: it confirms single-record object preservation and identifies two concrete boundaries around revision history and separate tombstone files. The SDK's published 24-record round-trip result in [issue #54](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/54) used its own fixture and operation sequence, so these findings do not contradict that result.

The adapter keeps OMP identity, revision, and tombstone state in FMP-specific SQLite tables; that is not native FMP v0.1 support. Runtime behavior, shared-memory semantics, body-URI materialization, audit checksum enforcement, and independent end-to-end interoperability remain unestablished. The harness CLI's dynamic `--adapter` loader was not separately exercised; the adapter factory was passed directly to the same conformance and fuzz functions.

## Reproduction

The run commands and full results are in `RUN_REPORT.md`. The adapter, fixtures, and runners are included in the proposed repository change and are not yet part of the default branch.

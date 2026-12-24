# Local adapter evaluation report

**Date:** 2026-12-09
**Adapter:** local FMP v0.1 `FMPExchangeAdapter`
**Harness:** `EconoBen/Open-Memory-Protocol`, branch `ben/mussel`, commit `f7f871c`
**Environment:** Python 3.12.16, Pydantic 2.13.4

## Results

| Run | Result | Scope |
|---|---:|---|
| `run_conformance_suite` | 14 PASS, 0 FAIL, 18 N/A | 11 minimal-profile and 3 audit-profile checks passed; 1 audit check was N/A because shared memory is unsupported. Markdown (5), runtime (9), and passive (3) checks were N/A. |
| `run_fuzz_suite(seed=1337, bundle_count=50)` | 6 PASS, 0 FAIL | Revision-order permutations, pruned ancestors, cyclic links, malformed JSONL atomic rejection, Unicode/opaque revisions, and a 50-record bundle round trip. |
| Rebuilt five-step fixture sequence | PASS | Duplicate import, two tombstones, anti-resurrection on replay, and same UUID under a different origin all matched the fixture expectations. |

The 50-record run reported about **12,046 imported memories/second** in this environment. This is a small in-memory pilot measurement, not a general FMP or OMP throughput claim.

The fixture's final live records were `(origin A, UUID 1111…, rev-b)` and `(origin B, UUID 2222…, rev-d)`. The revision tombstone prevented `rev-a` from returning, and the whole-identifier tombstone prevented UUID `2222…` from returning under origin A.

## Independent implementation comparison

The public MacPaw Portable Memory Python SDK was checked out at `main`, commit `f79de2f`, and its `OMPAdapter.from_omp` / `to_omp` path was exercised directly:

- `case-03-other-origin/` round-tripped the single memory with all fields preserved after normalizing the equivalent representation of the manifest's default `origin` (omitted on input, redundantly explicit on output).
- `case-01-history/` imported all three objects into a valid `.mem` bundle, but its OMP re-export contained two: the older `rev-a` was lost while `rev-b` and the unrelated memory survived. This adapter's foreign-memory mapping keys local episodes by `(origin, identifier)`, so it does not retain multiple revisions of one identifier in this path.
- `case-02-forgets/` was rejected with `ValueError: no memories file found`: this fixture stores tombstones in a separate `tombstones.jsonl`, while this SDK's OMP reader searches for a memories stream and handles tombstones found there. This is a bundle-shape compatibility difference; the two adapters target slightly different v0.6-era exchange conventions.

So the independent comparison is **mixed**, not a full interoperability pass: one-record object preservation works, while history and the separate tombstone stream do not. This pinpoints follow-up questions for the working group around retaining revision history and aligning the tombstone stream shape. The SDK's own reported 24-record fixture result remains valid for its own fixture and operation sequence; it does not answer these two cases.

## Limits

These results show that this adapter passed the exercised exchange checks in this harness revision. They do **not** establish full OMP conformance, runtime support, shared-memory profile support, or end-to-end independent interoperability; the independent comparison surfaced the limits above. The adapter is not FMP-native OMP support: it stores OMP identity/revision/tombstone state in adapter-side SQLite tables and copies string-valued bodies into FMP inferences. It does not materialize external `body_uri` assets or enforce audit-profile checksums. The harness's CLI `--adapter` dynamic loader was not separately exercised; the adapter factory was passed directly to the same conformance and fuzz functions. The adapter, fixtures, and runners are included in the proposed repository change but are not yet part of the default branch.

## Reproduction

From the workspace root, with the harness branch available at `omp-eval-review/`:

```bash
PYTHONPATH=omp-eval-review/tools/omp-eval:omp-sprint/tools/omp-portability-pilot/vendor/fmp_v01:omp-sprint/tools/omp-portability-pilot \
  python omp-sprint/tools/omp-portability-pilot/run_eval.py --bundle-count 50 --seed 1337
```

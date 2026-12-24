# Contributed proposals

The proposals the working group distilled into the [editors' draft](../../core-protocol/SPEC.md). They are kept for the record; the current work is in [SPEC.md](../../core-protocol/SPEC.md) and [RUNTIME.md](../../core-protocol/RUNTIME.md). This folder keeps the latest revision of each; earlier revisions are in [`archive/`](archive/). The [September 28 common-ground notes](../../meetings/2026-09-28-common-ground.md) compare them primitive by primitive.

## Latest revisions

- **Letta draft v0.2** — Charles Packer (Letta), August 2026. A `MEMORY.md` directory with progressive disclosure and a four-rule harness contract; ownership, versioning and sync are out of scope. [`draft-v0.2-packer.pdf`](draft-v0.2-packer.pdf)
- **IBM proposal v0.1** — An immutable memory record (body, id, author, AI provenance, created/invalidated, version comparator, source, semantic and scope tags) and the runtime verbs remember, recall, observe and decorate. [`draft-v0.1-ibm.pdf`](draft-v0.1-ibm.pdf)
- **Federated Memory Protocol draft v0.2** — Sruly Rosenblat (AI Disclosures Project), October 13, 2026. Many memory servers behind one plugin, over native, plugin + MCP, or plain MCP endpoints. [`draft-v0.2-aidp.pdf`](draft-v0.2-aidp.pdf)
- **Cognee proposal v0.1** — Cognee, September 9, 2026. A semantic core for portable agent memory: identity, evidence, authority, lineage, lifecycle and exchange fidelity, with COGX as an implemented reference input. [`draft-v0.1-cognee.md`](draft-v0.1-cognee.md)
- **Context Nest proposal v0.1** — PromptOwl, September 22, 2026. A governed Markdown profile: front-matter keys and in-prose links as the atomic unit, `contextnest://` addressing, scoped selectors, append-only hash-chained history, and a forget protocol. [`draft-v0.1-contextnest.md`](draft-v0.1-contextnest.md)
- **Knowledge object v0.2** — Sapience Labs, October 15, 2026. The knowledge object as a portable memory unit: confidence carried in provenance, two timestamps, supersession as a first-class relation; mapped onto editors' draft v0.2. [`draft-v0.2-sapience.md`](draft-v0.2-sapience.md)
- **me.md** — David Hamilton (Block / goose). A user-owned, plain-file protocol for what agents know about you; agents may only propose additions. Maintained outside this repository at [`block/me.md`](https://github.com/block/me.md).
- **Protocol Chaos draft v0.3** — Chaos Xue (independent), December 9, 2026. One record per matter that several agents keep together, with a state, goal, constraints, plan, progress and parents with a strength, and the user's words kept verbatim for every change to cite; mapped onto editors' draft v0.6.1 and the RUNTIME v0.1 proposal. [`draft-v0.3-protocolchaos.md`](draft-v0.3-protocolchaos.md)

## Superseded revisions

| Revision | Superseded by | When |
|---|---|---|
| [`archive/draft-v0.1-sapience.md`](archive/draft-v0.1-sapience.md) (mapped onto editors' draft v0.1) | [`draft-v0.2-sapience.md`](draft-v0.2-sapience.md) | October 15, 2026 |

The editors' drafts themselves (v0.1 of October 2, v0.2 of October 14) were revised in place; their change logs are in the [v0.6 notes document](../../meetings/2026-11-09-working-spec-v0.6-notes.md), section H.

## Early code

Prototypes written against earlier drafts, formerly listed on the front page. New code goes to [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations).

| Prototype | Targets | |
|---|---|---|
| Cloudflare example, OMP gateway and memory stores on Workers with Cloudflare Artifacts storage | v0.5 minimal profile | [irvinebroque/omp-cloudflare](https://github.com/irvinebroque/omp-cloudflare) |
| omp-live, three memory systems and a coding agent kept in sync | OMP interchange records | [ompi.fly.dev](https://ompi.fly.dev) · [source](https://github.com/SrulyRosenblat/ompi-foo-camp/tree/main/omp-live) |
| Python loader / validator | Letta v0.2 draft | [removed December 22, 2026; last version](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/tree/8c562a03d3c5178801fd0daf9341b6d8727808af/prototypes/python-loader-validator) |

## Adding or revising a proposal

1. Name the file `draft-vX.Y-<org>.md` (Markdown preferred; a PDF only when there is no source). Start it with a status line that says it is proposed for discussion and which editors' draft it was written against.
2. When revising, `git mv` the previous revision to `archive/` and add a row to the table above. Only the latest revision stays in this folder.
3. Update the entry above.
4. Do not edit another author's draft beyond fixing links.

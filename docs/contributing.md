# Contributing to the Open Memory Protocol

How to shape the specification, report on an implementation, or join the working group. The rules below say what the repository holds, how issues are triaged, what gets worked on first, how a proposal becomes spec text, and how to use AI tools. Decision rights are in [GOVERNANCE.md](../GOVERNANCE.md); this page is the day-to-day process under them.

## 1. What this repository holds

| Where | What | Changed by |
|---|---|---|
| `SPEC.md`, `RUNTIME.md` | the normative drafts: the memory object and exchange, the runtime surface and shared memory | a `protocol-change` issue that reached a decision (section 5); an editorial change by a PR (section 6) |
| `working-group/exchange-and-runtime/` | dated decisions, open questions, call notes and proposals in review | maintainers, after each call; proposal authors, on their own file |
| `working-group/past-proposals/` | contributed proposals, one latest revision per author, superseded ones in `archive/` | the author, by a PR that adds a revision and moves the old one |
| `tools/` | maintainer-owned spec tooling (`tools/spec-render/`) | maintainers |
| `README.md` | the front page: what the protocol is, partners, events, links | maintainers, as an editorial change; a time-sensitive edit on one approval (section 6) |
| `docs/` | this guide, history, prior art, essays | maintainers |

Shared code assets (prototypes, adapters, SDKs, conformance tooling) and the implementations registry live in [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations), which has its own contributing guide and triage cadence. Independent implementations live in their authors' repositories and are registered in `omp-implementations/registry/`. This repository stays focused on the normative drafts, proposals and governance so spec review stays small enough to manage.

## 2. Issues and Discussions

Issues in this repository are for concrete spec work and open questions:

| Label | Use it for | Must include |
|---|---|---|
| `protocol-change` | a correction, an extension, a new field or a conformance change to `SPEC.md` or `RUNTIME.md` | the section, the problem, the proposed text, and the implementation evidence if any |
| `Discussion` | a question or a direction that is not yet a concrete change | the question in the first paragraph |

Every issue opens with a summary of about a hundred words: the problem, the proposed change, the evidence. The body is not capped; a reviewer who is short of time reads the summary and decides whether to read on. One proposal per issue. The issue template under `.github/ISSUE_TEMPLATE/` sets the label and asks for the fields.

**Implementation reports live in Discussions.** If you build against the drafts, post in the [Implementation Report](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/discussions/categories/implementation-report) Discussions category using the form (spec version, link to code, what mapped cleanly, what did not). If a gap needs a spec change, open a separate `protocol-change` issue here and link back to your discussion.

## 3. Triage

- One maintainer triages each week, by rotation. Triage means: set the one kind label, link duplicates, ask for a missing field, and set a priority (section 4) or `parked`.
- Every new issue gets a first reply within 7 days; every PR within 14. The reply is one of **merge**, **change** (what has to change), **park** (why, and what would unpark it) or **close** (why). The reason stays on the thread.
- `parked` is not a judgment on the idea. It means the evidence or the milestone is not there yet; the issue stays open and is re-read when either arrives.
- A PR whose author has not replied in 30 days is closed with a note that it can be reopened.

## 4. What gets worked on first

Review time is the scarce resource. The order:

| Priority | What | Example |
|---|---|---|
| **P0** | anything that stops an implementer building against the current drafts: a contradiction between `SPEC.md` and `RUNTIME.md`, an ambiguity an implementation report hit, a broken link or build | "current reads and a future `valid_from`" (#108) |
| **P1** | a `protocol-change` backed by at least one implementation report and touching an open question (U-n, I-n, R-n) or the current milestone | a tombstone rule two adapters implemented differently |
| **P2** | a `protocol-change` with no implementation behind it | parked until someone builds it; the author is told so in the triage reply |
| **P3** | new fields, profiles or bindings outside the current milestone | listed under the next milestone, not reviewed now |

Tie-breakers, in order: the number of independent implementations the change affects; then age. An open question on which two implementations disagree is put on the next working-group call; one on which no implementation exists is not.

**One milestone at a time.** The working group names the current milestone (for example "v0.7: shared memory and the manifest") and lists its open questions in the decisions file. Work inside the milestone is reviewed; work outside it is labelled `parked` or `later` with the milestone it belongs to. The milestone changes at a call, and the change is recorded.

## 5. From proposal to spec text

1. Open a `protocol-change` issue (section 2). Discussion runs in the open for at least 14 days.
2. A maintainer summarises the discussion in a comment on the issue: the exact text, the section, the evidence, the alternatives considered.
3. The author or the maintainer opens a PR against `SPEC.md` or `RUNTIME.md` carrying that text and nothing else. The PR links the issue. It may be opened while the discussion is still running, so the 7 days of step 4 can run inside the 14 days of step 1; it merges no earlier than 14 days after the issue was opened.
4. Lazy consensus among maintainers for 7 days, two maintainer approvals for normative text (one for docs). A breaking change needs a migration plan and a two-thirds TSG vote ([GOVERNANCE.md](../GOVERNANCE.md)).
5. On merge, the same PR adds a line to the decisions file (date, issue, decision, who) and to the change log. A decision without that line is not a decision.

**Issues that depend on each other.** Each stays its own issue, but one PR may close several when they cannot land separately (a versioning change that needs a checksum change, for example). The PR lists every issue it closes and says why they belong together.

**Ending a waiting period early.** Any waiting period on this page ends early once a majority of maintainers, from at least two organizations, have approved and no maintainer has objected. This does not apply to a breaking change, which keeps its migration plan and two-thirds TSG vote.

The drafts hold only agreed text. Proposals live in issues and PRs; how a decision was made is recorded in the decisions file.

## 6. Pull requests

- Address only one concern with the PR. Issues that depend on each other may share one PR (section 5).
- Normative text changes come only through section 5. A PR that changes what a conforming implementation must do, with no linked issue, is parked.
- **Editorial changes.** A clarification, an example or a rewording that does not change what a conforming implementation must do needs no issue. Open a PR labelled `editorial` and say in its description that the meaning is unchanged. It merges after 7 days of lazy consensus and one maintainer approval. If a maintainer says it changes the meaning, it becomes a `protocol-change` and goes through section 5. A typo or broken-link fix merges on one approval with no wait.
- **README.** An edit to `README.md` is an editorial change. A time-sensitive edit (a new partner, an event link) merges at once on one other maintainer's approval, with the reason in the PR description.
- Do not edit another author's dated proposal. Open an issue on it, or add a revision of your own and list it.
- Every commit carries a DCO sign-off (`git commit -s`).
- Describe the change, how you tested it, and your AI use (section 8). The PR template asks for the three.
- Run the link checker before opening a docs PR; a PR with broken relative links is sent back without review.

## 7. Implementations and shared code

Shared code assets (prototypes, adapters, SDKs, conformance tooling) live in [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations), not in this repository. Keep independent implementations in your own repository and open a PR to register them in `omp-implementations/registry/`.

Code in this repository is limited to maintainer-owned spec tooling under `tools/` (such as `tools/spec-render/`).

## 8. AI tools

You can use them; most of us do. The rules exist so that what you post costs the reader less than it cost you to produce.

1. **Read it before anyone else does.** Every line of prose you post, in an issue, a PR, a review or a comment, you have read yourself.
2. **Code has to run.** You need not read every generated line, but you ran it and it does what the PR says.
3. **Say how you used AI** in the issue or PR description: the tool and what it did. An `Assisted-by:` commit trailer is welcome and optional. Autocomplete, spell-check and translation need no disclosure.
4. **No unattended agents.** Nothing is opened or posted here that a person has not read and decided to post.
5. **Check what it claims.** Every section number, field name, issue number, link and test result in the text exists and says what you say it says.
6. **Trim AI reviews.** Before posting an AI-generated review of someone else's work, check what it found and cut it to what a reader needs.

A maintainer may park an issue or PR under these rules with a one-line reason, and will say what would unpark it. Closing follows section 3 and records the reason.

## 9. Working-group meetings

Technical working meetings are announced on Discord. Decisions are folded into the drafts and the decisions file within a week of each meeting ([GOVERNANCE.md](../GOVERNANCE.md), transparency). Past convenings are listed in [`history.md`](history.md). To join, email [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org) or apply on [Discord](https://discord.gg/7emZPWAjHf).

## 10. Code of conduct and contact

The Initiative operates under the [Contributor Covenant v2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). Working-group coordination, security disclosures and code-of-conduct reports: [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org).

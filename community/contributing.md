# Contributing to the Open Memory Protocol

How to shape the specification, report on an implementation, or join the working group. The rules below say what the repository holds, how issues are triaged, what gets worked on first and how a proposal becomes spec text. Decision rights are in [GOVERNANCE.md](../GOVERNANCE.md); this page is the day-to-day process under them.

If you use AI tools, read the [AI policy](../AI_POLICY.md) first.

We assume good intent. Everyone here has a day job and sees the problem from a different side. When someone does something you disagree with, say so on the thread and work it out there.

## 1. What this repository holds

The specification, and nothing that has to be run.

| Where | What | Changed by |
|---|---|---|
| `core-protocol/SPEC.md`, `core-protocol/RUNTIME.md` | the normative drafts: the memory object and exchange, the runtime surface and shared memory | a `protocol-change` issue that reached a decision (section 5); an editorial change by a PR (section 6) |
| `meetings/` | dated decisions, open questions, minutes and call notes | maintainers, after each call |
| `background/`, `background/old/` | history: the scoping note, prior art, and the contributed proposals the drafts replaced | the author of a proposal, on their own file |
| `README.md` | the front page: what the protocol is, partners, events, links | maintainers, as an editorial change; a time-sensitive edit on one approval (section 6) |
| `MAINTAINERS.md` | who the maintainers are and whose week it is | maintainers (section 3) |
| `community/` | this guide and the history of the initiative | maintainers |
| `tools/spec-render/`, `media/` | the HTML and EPUB build of SPEC.md, logos | maintainers |

Code is not here. Reference code, adapters and the index of outside implementations go in [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations). That repository has its own triage, so the maintainer looking after the specification this week is not also reviewing code. How an implementation gets listed there is not decided yet.

## 2. Issues: two kinds, one label each

| Label | Use it for | Must include |
|---|---|---|
| `protocol-change` | a correction, an extension, a new field or a conformance change to `SPEC.md` or `RUNTIME.md` | the section, the problem, the proposed text, and the implementation evidence if any |
| `Discussion` | a question or a direction that is not yet a concrete change | the question in the first paragraph |

Every issue opens with a summary of about a hundred words: the problem, the proposed change, the evidence. The body is not capped; a reviewer who is short of time reads the summary and decides whether to read on. One proposal per issue. The `protocol-change` template under `.github/ISSUE_TEMPLATE/` sets the label and asks for the fields.

An implementation report is not an issue. If you build against the drafts, post what mapped cleanly and what did not in the [Implementation Report discussions](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/discussions/categories/implementation-report), and link the report from the issue it supports: a report is what moves a proposal from P2 to P1 (section 4).

## 3. Triage

**The triager.** One maintainer is the triager each week, by rotation, starting January 1, 2027. The maintainers and the rotation are listed in [MAINTAINERS.md](../MAINTAINERS.md); the first triager is drawn at random.

The triager's job in one sentence: every open issue and pull request ends the week with a label, a reply and a next step.

- For that week the triager owns the queue. They set the kind label, link duplicates, ask for a missing field, set a priority (section 4) or `parked`, and decide **merge**, **change**, **park** or **close** without waiting for the rest of the group. Normative text still goes through section 5, and a breaking change through [GOVERNANCE.md](../GOVERNANCE.md).
- The rotation does not stop anyone else from reviewing. It means one person is answerable for the queue.
- Every new issue gets a first reply within 7 days; every PR within 14, counted from when it leaves Draft. The reply is one of **merge**, **change** (what has to change), **park** (why, and what would unpark it) or **close** (why). The reason stays on the thread.
- `parked` is not a judgment on the idea. It means the evidence or the milestone is not there yet; the issue stays open and is re-read when either arrives.
- A PR whose author has not replied in 30 days is closed with a note that it can be reopened.

**One approval merges.** A pull request merges on one approval from a maintainer other than its author, once its waiting period (sections 5 and 6) has run. A maintainer who wants to weigh in and has not had the time says so on the thread and names a date; the PR waits until that date and no longer.

**Disagreeing with a decision.** A maintainer who disagrees with a triage decision says so on the thread and asks for a 30-minute call. The maintainers on the call decide by simple majority, and the outcome is recorded on the thread. What that cannot settle goes to the Technical Steering Group under [GOVERNANCE.md](../GOVERNANCE.md).

**Reviewing these rules.** The triager's duties are reviewed at the first call of each month, and this section is changed to match what the work turned out to be.

## 4. What gets worked on first

Review time is the scarce resource. The order:

| Priority | What | Example |
|---|---|---|
| **P0** | anything that stops an implementer building against the current drafts: a contradiction between `SPEC.md` and `RUNTIME.md`, an ambiguity an implementation report hit, a broken link or build | "current reads and a future `valid_from`" (#108) |
| **P1** | a `protocol-change` backed by at least one implementation report and touching an open question (U-n, I-n, R-n) or the current milestone | a tombstone rule two adapters implemented differently |
| **P2** | a `protocol-change` with no implementation behind it | parked until someone builds it; the author is told so in the triage reply |
| **P3** | new fields, profiles or bindings outside the current milestone | listed under the next milestone, not reviewed now |

Tie-breakers, in order: the number of independent implementations the change affects; then age. An open question on which two implementations disagree is put on the next working-group call; one on which no implementation exists is not.

**One milestone at a time.** The working group names the current milestone and lists its open questions in the decisions file. The current one is v1.0, due the first week of January 2027. Work inside the milestone is reviewed; work outside it is labelled `parked` or `later` with the milestone it belongs to. The milestone changes at a call, and the change is recorded.

## 5. From proposal to spec text

1. Open a `protocol-change` issue (section 2). Discussion runs in the open for at least 14 days.
2. A maintainer summarises the discussion in a comment on the issue: the exact text, the section, the evidence, the alternatives considered.
3. The author or the maintainer opens a PR against `SPEC.md` or `RUNTIME.md` carrying that text and nothing else. The PR links the issue. It may be opened while the discussion is still running, so the 7 days of step 4 can run inside the 14 days of step 1; it merges no earlier than 14 days after the issue was opened.
4. Lazy consensus among maintainers for 7 days, then one approval from a maintainer other than the author (section 3). A breaking change needs a migration plan and a two-thirds TSG vote ([GOVERNANCE.md](../GOVERNANCE.md)).
5. On merge, the same PR adds a line to the decisions file in [`meetings/`](../meetings/) (date, issue, decision, who). A decision without that line is not a decision.

**Issues that depend on each other.** Each stays its own issue, but one PR may close several when they cannot land separately (a versioning change that needs a checksum change, for example). The PR lists every issue it closes and says why they belong together.

**Ending a waiting period early.** Any waiting period on this page ends early once a majority of maintainers, from at least two organizations, have approved and no maintainer has objected. This does not apply to a breaking change, which keeps its migration plan and two-thirds TSG vote.

The drafts hold only agreed text. Proposals live in issues and PRs; how a decision was made is recorded in the decisions file.

## 6. Pull requests

- Address only one concern with the PR. Issues that depend on each other may share one PR (section 5).
- Keep a PR in Draft until you have read all of it and are ready to defend it ([AI policy](../AI_POLICY.md), rule 2). Triage starts when it leaves Draft.
- Normative text changes come only through section 5. A PR that changes what a conforming implementation must do, with no linked issue, is parked.
- **Editorial changes.** A clarification, an example or a rewording that does not change what a conforming implementation must do needs no issue. Open a PR labelled `editorial` and say in its description that the meaning is unchanged. It merges after 7 days of lazy consensus and one maintainer approval. If a maintainer says it changes the meaning, it becomes a `protocol-change` and goes through section 5. A typo or broken-link fix merges on one approval with no wait.
- **README.** An edit to `README.md` is an editorial change. A time-sensitive edit (a new partner, an event link) merges at once on one other maintainer's approval, with the reason in the PR description.
- Do not edit another author's dated proposal in `background/old/`. Open an issue on it instead.
- Every commit carries a DCO sign-off (`git commit -s`).
- Describe the change, how you tested it, and your AI use. The PR template asks for the three, and the description is yours to write ([AI policy](../AI_POLICY.md), rule 1).
- Run the link checker (`python3 .claude/skills/ompi-repo-maintenance/check_links.py`) before opening a docs PR; a PR with broken relative links is sent back without review.

## 7. Working-group meetings

Technical working meetings are announced on Discord. Minutes and call notes go in [`meetings/`](../meetings/), dated in the file name; decisions are folded into the drafts in [`core-protocol/`](../core-protocol/) and the decisions file within a week of each meeting ([GOVERNANCE.md](../GOVERNANCE.md), transparency). Past convenings are listed in [`history.md`](history.md). To join, email [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org) or apply on [Discord](https://discord.gg/7emZPWAjHf).

## 8. Code of conduct and contact

The Initiative operates under the [Contributor Covenant v2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). Working-group coordination, security disclosures and code-of-conduct reports: [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org).

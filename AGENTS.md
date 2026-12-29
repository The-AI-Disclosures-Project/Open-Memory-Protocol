# Reading this repository: a guide for AI agents

OMP is pre-1.0. Nothing in this repository is an adopted standard, and every MUST, SHOULD and MAY in the drafts is a proposal. Version 1.0 is due at the end of December 2026 or the first week of January 2027.

## Current: read these first, in this order

1. [`SPEC.md`](core-protocol/SPEC.md): the memory object and how memories are exported and imported. Editors' draft v0.6.1.
2. [`RUNTIME.md`](core-protocol/RUNTIME.md): the calls an agent uses to write, read and forget memories, and shared memory as an optional profile. v0.1 proposal, merged December 7, 2026.
3. Open [pull requests](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/pulls) and [protocol-change issues](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues?q=is%3Aissue+is%3Aopen+label%3Aprotocol-change): proposed changes to the two drafts. They are not adopted until merged.
4. [`meetings/`](meetings/): decisions, call notes and minutes that go with the drafts, dated in the file name. The newest file is the latest decision.

## Process

- [`GOVERNANCE.md`](GOVERNANCE.md): how decisions are made.
- [`community/contributing.md`](community/contributing.md): how to open an issue or pull request. Commits need a DCO sign-off (`git commit -s`).
- [`.claude/skills/ompi-repo-maintenance/`](.claude/skills/ompi-repo-maintenance/SKILL.md): rules for editing the README and docs, and the link check to run before pushing.
- [`.claude/skills/ompi-readability/`](.claude/skills/ompi-readability/SKILL.md): required readability pass for tightening prose, issues, PRs, and reviews before posting.

## Rules for AI agents

Full policy: [`AI_POLICY.md`](AI_POLICY.md). These rules apply to issues, pull requests, review comments and discussion threads:

- **Do not post unattended.** Never open an issue or PR, or post a comment, unless a human has read the exact text and approved posting it.
- **Do not write the PR description for the human.** Ask the human to write the short summary of what changed, why, and how they tested it (translation and minor text cleanup are fine).
- **Keep unreviewed PRs in Draft.** If you open a PR with the human's approval before they have read every line of prose, open it as a Draft until they are ready to defend it.
- **Verify every claim and run code.** Check that every spec section, field name, issue number, link and test result you cite actually exists and says what you claim. Run any code you change and confirm it works.
- **Disclose AI use.** Include a short note in the issue or PR description saying which tool was used and what it did (an `Assisted-by: <tool and model>` commit trailer is optional).
- **Keep it short and readable.** Put the problem and proposed change in the first paragraph, stick to one proposal per issue, put long tables/logs in a linked file or gist, and run the [readability skill](.claude/skills/ompi-readability/SKILL.md) to tighten prose and AI-generated reviews for a busy reviewer.

## Not current: history and context only

- [`background/`](background/): the scoping note, prior-art survey, Agent Memory System Card and the Memory Walled Garden essay. Its [`old/`](background/old/) subfolder holds the contributed proposals (Letta, IBM, AI Disclosures Project, Cognee, PromptOwl, Sapience Labs) that SPEC.md and RUNTIME.md replaced. Do not describe OMP from these files, and do not cite their field names or verbs as OMP's.
- Code is not in this repository. Reference code and the index of outside implementations go in [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations).
- [`community/history.md`](community/history.md): dated events.
- `media/` (logos) and `tools/spec-render/` (the HTML and EPUB build of SPEC.md).

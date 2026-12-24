---
name: ompi-readability
description: Review and tighten prose in Open Memory Protocol issues, pull requests, spec edits, and review comments so busy human maintainers can read and verify them quickly. Use before finalizing any contributor prose in this repository.
---

# Readability rules for Open Memory Protocol contributions

Reviewer time is the scarcest resource in this repository. What you post should cost a busy human reviewer less time to read than it cost to produce.

## Before you draft or edit

1. **One concern per submission.** Split unrelated changes or proposals into separate issues or pull requests.
2. **Read the current draft first.** Only cite `core-protocol/SPEC.md`, `core-protocol/RUNTIME.md`, `core-protocol/BINDING.md` (once merged), and `meetings/`. Never cite `background/old/` proposals as current OMP behavior.
3. **Never write the PR description for the human.** Under the repository's AI policy, the human author writes the short PR summary (what changed, why, how it was tested). Draft the spec or doc changes, then hand the summary back to the human.

## Structure rules

- **Summary first (~100 words).** Open every issue or proposal with a short paragraph stating: (1) the problem, (2) the proposed change, and (3) the implementation evidence (or "none yet").
- **Short paragraphs, plain words.** Prefer 2–4 sentence paragraphs and concrete terms ("memory store", "agent harness", "export manifest") over abstract architecture prose.
- **Keep tables and logs out of the main pitch.** Put long benchmark dumps, raw transcripts, or multi-page comparisons in a linked file or gist and summarize the takeaway in 3–5 bullets.
- **Trim AI-generated reviews.** Before posting a review comment, cut filler, restatements of the PR body, and low-value nits. Lead with concrete defects, contradictions, or tested edge cases.

## Verification checklist (run before handing to the human)

- [ ] Every spec section number, field name, profile name, and issue/PR number mentioned actually exists in the current repository and says what the text claims.
- [ ] Normative keywords (`MUST`, `SHOULD`, `MAY`) appear only where intended and do not contradict another section of `SPEC.md`, `RUNTIME.md`, or `BINDING.md`.
- [ ] No invented rationale, unverified benchmarks, or claims about partner support not backed by a file in the repository.
- [ ] Any relative Markdown links pass `python3 -I .claude/skills/ompi-repo-maintenance/check_links.py`.
- [ ] If the human has not yet read every line of prose, the PR stays in **Draft** until they have reviewed it and are ready to defend it.

## Signs a draft is too dense (rewrite before posting)

- More than three nested bullet levels or walls of bold-prefixed bullets repeating the same point.
- Long motivational preambles before stating what file or field actually changes.
- Hedging filler ("It is worth noting that...", "In the broader context of...", "This enables a paradigm shift..."). Cut on sight.

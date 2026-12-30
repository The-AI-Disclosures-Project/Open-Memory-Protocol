# Open Memory Protocol: review of a promotion, proposed text for RUNTIME.md 5.3

**Proposal, 2026-12-11.** DARE (Carnegie Mellon University), for the exchange-and-runtime working group. It takes [RUNTIME.md](../core-protocol/RUNTIME.md) v0.1 as given and proposes text for one step of its optional shared-memory profile: the review a promotion waits for (5.3). Not an adopted OMP standard. Discussion: [#76](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/76).

**How to read.** MUST, SHOULD and MAY are RFC 2119 keywords and every one of them is a proposal. Section numbers and R-n are RUNTIME.md's.

## Why

5.3 gives the review one sentence: "a caller without `write` on `to` gets `pending_review`, the same call by one who has it approves". We built that step in DARE, where a group member offers one of their memories to the group and the group's owner decides (Evidence, below). The sentence left four things for us to decide:

| | Open in 5.3 | What goes wrong |
|---|---|---|
| 1 | `promote` needs `read` on `from`, and approving is "the same call" | Whoever approves for a team must be able to read the member's private space, or cannot approve at all |
| 2 | There is no way to say no | A promotion nobody wants stays open |
| 3 | The approval is not tied to a revision | Text edited after proposing reaches the wider space unread |
| 4 | Nothing returns to the proposer | They cannot tell "declined" from "not looked at yet" |

## Proposed text

Nothing here adds a function or a required field. All of it stays inside the optional profile, and a ladder step whose policy is `auto` involves no person.

**1. The `promote` row of 5.3**, in place of the current one:

| Function | Needs | What it does |
|---|---|---|
| `promote(identifiers, to, { from?, dry_run? })` | `read` on `from` to propose; `write` on `to` to decide | a merge up the ladder with a gate: the space's policy runs first. A caller without `write` on `to` opens a review and gets `pending_review`; the review pins the `rev` that is the head in `from` at that moment. The same call by a holder of `write` on `to` approves the pinned revision and returns `promoted`, or `branched` when another head remains in `to`. If the head in `from` has moved since the review opened, nothing lands, the review closes and the call returns `stale` |

**2. One paragraph after the table of 5.3:**

> **Review of a promotion.** A review is decided by a holder of `write` on `to`. Deciding does not need `read` on `from`: the server MUST show the decider the pinned revision and MUST NOT show them anything else from `from`. It SHOULD also show who proposed it and how many principals hold `read` on `to`. A decider declines with `demote`, naming the review's `to` as the space, `demote(identifiers, to, { reason? })`: the review closes as `declined`, nothing enters `to`, the memory is unchanged in `from`, and no withdrawal is produced (5.2 rule 4), since nothing was served. The proposer closes their own open review with the same call, for which they need no `write`, as `withdrawn`. An approved revision carries the decider in `provenance` with `contribution: approved` (3.3) and in `access.promotion.by` (5.2). An approval belongs to the revision it was given for. A later revision from `from` reaches `to` only by a new `promote` and a new review, and until then `to` serves the approved revision. A revision written in `to` by a holder of `write` needs no review and does not carry the earlier revision's `approved` entry. While a review is open, `access.promotion.status` in `from` is `proposed`; it returns to `private` when the review closes without a promotion. A `forget` of the memory (4.4) closes its open reviews.

**3. The `list_conflicts` row of 5.3**, one sentence added:

> A row of kind `promotion` adds `{ rev, from, by, at, outcome?, reason?, decided_by?, decided_at? }`, `outcome` one of `promoted`, `declined`, `stale`, `withdrawn`. A caller is returned the reviews they opened, open and resolved, whatever they hold on `space`; a holder of `write` on `space` is returned every open one.

**4. The policy modes of `set_policy`**, which 5.3 names and does not define:

| Mode | Who decides |
|---|---|
| `manual` | a holder of `write` on `to` other than the proposer |
| `review` | any holder of `write` on `to`; a proposer who holds it is promoted at once |
| `auto` | no one: the promotion lands when the policy's rules pass |

**5. R-3, for this step only.** A principal of kind `agent` MAY call `promote` to propose and MUST NOT decide a review. Under `manual` and `review`, an agent that holds `write` on `to` gets `pending_review` like any other proposer.

## Example

In the style of 5.4. The store commits every write itself, and the policy for this step is `manual`.

```text
Admin   grant("team:stats201", "user:ta", "write"); grant("team:stats201", "user:maya", "read")
Maya    remember("The dataset has 412 usable rows")                       r1 in user:maya
Maya    promote([rows], "team:stats201")                                  pending_review; the review pins r1
TA      list_conflicts({ space: "team:stats201", kind: "promotion" })     one row: r1, from user:maya; nothing else of Maya's
TA      promote([rows], "team:stats201")                                  promoted; provenance gains user:ta, approved
Maya    remember("Office hours are Tuesdays at 3")                        q1 in user:maya
Maya    promote([hours], "team:stats201")                                 pending_review; the review pins q1
Maya    remember("Office hours are Wednesdays at 2", { identifier: hours, supersedes: [q1] })   q2
TA      promote([hours], "team:stats201")                                 stale; nothing lands
Maya    promote([hours], "team:stats201")                                 pending_review; the review pins q2
TA      demote([hours], "team:stats201", { reason: "Already in the syllabus" })   declined; q2 stays in user:maya
Maya    list_conflicts({ kind: "promotion" })                             three rows: promoted, stale, declined with the reason
```

## Evidence

DARE implements this behind a flag that is off by default: [dare-backend#589](https://github.com/cmudco/dare-backend/pull/589) and [dare-frontend#421](https://github.com/cmudco/dare-frontend/pull/421), with 24 tests for the feature and a [recorded walk-through](https://www.loom.com/share/85c0126438f64a9cbbce98ae356c105d?t=67). A group is a `team` space, its owner holds `write`, and a member proposes from their own `user` space.

- **Gap 1.** The owner sees one memory's text, who offered it and how many members will be able to read it, and none of the member's other memories.
- **Gap 2.** The owner declines with an optional reason, and the memory stays with the member.
- **Gap 3.** In testing, a member edited a memory after offering it. The owner's approval returned `stale`, nothing was shared, and the member offered the new text.
- **Gap 4.** The member sees each offer as waiting, shared, declined with the owner's reason, or changed since it was offered.

One point needs no text. When a DARE member forgets a memory, the copy their group holds is erased too. Under 4.4 that is the member holding `forget` over their own contributions in the group's space, which is a grant, not a new rule.

## Not proposed here

- **The word.** In many memory systems "promote" means moving a memory from cold to hot. Whether this move is renamed is raised in #76 and left to the editors.
- **Holds on a memory already being served.** [#102](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/102) covers a memory that is paused in place. A review here is about a memory not yet admitted to a space.
- **Signatures and conformance cases.** 5.3 files those in a companion document once the direction is accepted; the text above is meant to fit there.

Related: [#72](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/72) (the hub this step gates) and [#73](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues/73).

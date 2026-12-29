# AI policy

You can use AI tools to contribute to the Open Memory Protocol. Most of us do. With so many people now contributing, review time is the scarcest thing this project has. These rules help your contribution get reviewed quickly.

It applies to issues, pull requests, review comments and discussion threads. It applies to maintainers too.

## The rules

1. **Write PR descriptions yourself, and read all other prose before posting.** Write the pull request description yourself: the short summary of what changed, why, and how you tested it. Using AI for language translation (for example, if English is not your first language) or minor text cleanup is fine. For everything else you expect someone else to read (documentation, spec text, issues, review comments and code comments), you must have read every line yourself before you post it.

2. **Keep unreviewed work in Draft.** You may open a pull request before finishing your own review, as long as it stays in Draft until you have verified it and are ready to defend what it contains.

3. **Code has to work.** You don't need to read every line of generated code, but run it and make sure it does what you say it does.

4. **Say how you used AI.** If an AI tool wrote a meaningful part of the text or code, say so in the issue or PR description: which tool, and what it did (for example "Claude drafted the tests; I wrote the adapter and rewrote the README"). An `Assisted-by: <tool and model>` commit trailer is welcome and optional. Autocomplete, spell-check and translation don't need a disclosure.

5. **No unattended agents.** An agent may not open issues or PRs, or post comments, unless a person has read what it is about to post and decided to post it.

6. **Keep it short.** Write issues and PR descriptions for a busy reader:
   - Put the problem and the proposed change in the first paragraph.
   - One proposal per issue.
   - Put long background, tables and logs in a linked file or gist.

7. **Check what it claims.** Before you submit, check every spec section, field name, issue number, link and test result the text mentions. Every one has to exist and say what you say it says.

8. **Keep AI reviews readable.** Before you post an AI summary or review on someone else's issue or PR, check what it found. Then either write it up yourself or trim it until it's easy to read. Agents and contributors can use the [readability skill](.claude/skills/ompi-readability/SKILL.md) to tighten dense drafts before posting.

## What maintainers will do

- Review time is limited, and the onus is on the contributor to make a submission understandable. If a PR or issue is too dense to parse, or looks unreviewed or undisclosed, a maintainer may push back or **park** it with a one-line reason and say what is needed to unpark it (such as clearer, simpler language), without doing a detailed review first. This applies even when no AI was used.
- If a contributor disagrees with a pushback, they may ask for a second opinion from another maintainer.
- Parking or closing under this policy is about reviewer bandwidth, not a judgment on the idea. Closing records the reason on the thread under [GOVERNANCE.md](GOVERNANCE.md). Fix it, check it, and bring it back.

## Changes to this policy

Proposals to change this policy go through an issue like any other change, under [GOVERNANCE.md](GOVERNANCE.md).

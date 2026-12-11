# AI policy

You can use AI tools to contribute to the Open Memory Protocol. Most of us do. This policy exists because review time is the scarcest thing this project has. A contribution that takes a minute to generate and an hour to review costs the project more than it gives back.

It applies to issues, pull requests, review comments and discussion threads. It applies to maintainers too.

## The rules

1. **If you expect someone else to read it, read it first.** That covers documentation, spec text, issues, PR descriptions, review comments and code comments: you must have read every line yourself before you post it.

2. **Code has to work.** You don't need to read every line of generated code, but run it and make sure it does what you say it does.

3. **Say how you used AI.** If an AI tool wrote a meaningful part of the text or code, say so in the issue or PR description: which tool, and what it did (for example "Claude drafted the tests; I wrote the adapter and rewrote the README"). In commits, add a trailer:

   ```
   Assisted-by: <tool and model>
   ```

   Autocomplete, spell-check and translation don't need a disclosure.

4. **No unattended agents.** An agent may not open issues or PRs, or post comments, unless a person has read what it is about to post and decided to post it.

5. **Keep it short.** Write issues and PR descriptions for a busy reader:
   - Put the problem and the proposed change in the first paragraph.
   - One proposal per issue.
   - Aim for under 500 words. Put long background, tables and logs in a linked file or gist.

6. **Keep PRs reviewable.**
   - Over about 500 changed lines (not counting fixtures or lock files), open an issue first and get a maintainer to agree before you send it.
   - A full implementation of OMP belongs in your own repository. Tell us about it with an implementation report issue that links to it. [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations) is for code the maintainers have agreed to host and keep working.
   - Don't bundle unrelated changes, mass reformatting or drive-by rewrites of other people's text.

7. **Check what it claims.** Before you submit, check every spec section, field name, issue number, link and test result the text mentions. Every one has to exist and say what you say it says.

8. **Keep AI reviews readable.** Before you post an AI summary or review on someone else's issue or PR, check what it found. Then either write it up yourself or trim it until it's easy to read.

## What maintainers will do

- A maintainer may close or lock anything that looks unreviewed, undisclosed, or too large to review, and link to this policy. They don't need to give a detailed review first.
- A close under this policy is not a judgment on the idea. Cut it down, check it, and open it again.

## Changes to this policy

Proposals to change this policy go through an issue like any other change, under [GOVERNANCE.md](GOVERNANCE.md).

# Contributing to the Open Memory Protocol

How to shape the specification, report on an implementation, or join the working group. Code is moving to a separate repository, [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations), with its own [contributing guide](https://github.com/The-AI-Disclosures-Project/omp-implementations/blob/main/CONTRIBUTING.md).

If you use AI tools, read the [AI policy](../AI_POLICY.md) first.

## Ways to contribute

- **Specification feedback.** Read the [editors' draft v0.6](../SPEC.md) and open an issue or pull request. Contributed proposals live in [`working-group/past-proposals/`](../working-group/past-proposals/); when you revise one, move the previous revision to [`working-group/past-proposals/archive/`](../working-group/past-proposals/archive/) so only the latest is listed.
- **Code.** Prototypes, adapters and tools go to [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations), or stay in your own repository and get listed in [IMPLEMENTATIONS.md](../IMPLEMENTATIONS.md).
- **Working group participation.** Attend the technical working meetings. Email [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org) or apply on [Discord](https://discord.gg/B8Fhcech4) to be added.
- **Implementation reports.** If you build against the editors' draft, open an issue describing what mapped cleanly and what did not, link your code, and add a row to [IMPLEMENTATIONS.md](../IMPLEMENTATIONS.md).

## Proposing a protocol change

Substantive changes to the protocol go through public discussion and implementation evidence. See [`GOVERNANCE.md`](../GOVERNANCE.md) for the full process. In brief:

1. Open an issue in this repository describing the problem and a proposed direction.
2. Include: problem statement, proposed change, implementation sketch or link, and (where possible) evidence from usage or adoption.
3. Maintainers decide by lazy consensus, with the rationale recorded on the issue.
4. Unresolved decisions go to a simple majority of the Technical Steering Group; breaking changes need a migration plan and a two-thirds TSG vote.

## Experimental code development

Until the prototypes move to omp-implementations:

- Install: `pip install -e prototypes/python-loader-validator/`
- Run tests: `pytest prototypes/python-loader-validator/tests/`
- Style: `ruff format` and `ruff check`

Run the tests before opening a pull request; a maintainer reviews and merges.

## Code of conduct

The Initiative operates under the [Contributor Covenant v2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). Behavior violating the covenant should be reported to [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org).

## Working-group meetings

Technical working meetings are announced on Discord. Decisions are folded into the editors' draft in [`working-group/`](../working-group/) (see its change log). Past convenings are listed in [`history.md`](history.md).

## Contact

Working-group coordination, security disclosures, and code-of-conduct reports: [ompi@aidisclosures.org](mailto:ompi@aidisclosures.org).

# Implementations

Code that implements the Open Memory Protocol. None is a reference implementation yet.

To add yours, open a PR that adds one row: a name, one sentence on what it does, the spec version it targets, and a link. Also open an [implementation report](https://github.com/The-AI-Disclosures-Project/Open-Memory-Protocol/issues?q=is%3Aissue+%22Implementation+report%22) issue saying what mapped cleanly and what did not.

## Hosted by the initiative

These are in [`prototypes/`](prototypes/) for now and will move to [omp-implementations](https://github.com/The-AI-Disclosures-Project/omp-implementations), each with a named owner.

| Name | What it does | Targets | Link |
|---|---|---|---|
| python-loader-validator | Python loader, validator and harness-contract sketch | Letta v0.2 draft | [prototypes/python-loader-validator/](prototypes/python-loader-validator/) |
| acp_memory_server | MCP server that indexes and searches session history across twelve coding-agent harnesses | pre-OMP | [prototypes/acp_memory_server/](prototypes/acp_memory_server/) |

## Elsewhere

| Name | What it does | Targets | Link |
|---|---|---|---|
| omp-cloudflare | OMP gateway and memory stores on Cloudflare Workers, with Cloudflare Artifacts storage | v0.5 minimal profile | [irvinebroque/omp-cloudflare](https://github.com/irvinebroque/omp-cloudflare) |
| omp-live | Three memory systems and a coding agent kept in sync | OMP interchange records | [ompi.fly.dev](https://ompi.fly.dev) · [source](https://github.com/SrulyRosenblat/ompi-foo-camp/tree/main/omp-live) |

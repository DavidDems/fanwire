---
type: changelog
---

# Pipeline changelog

- 2026-11-24 | 1.0.0 | Pipeline declared live; `.ai/VERSION` and this changelog introduced, enforced by `agentctl version check` | [metrics reference](docs/metrics.md)
- 2026-11-24 | 1.1.0 | Added `agentctl metrics report`: by-week, by-mode, by-version table of the section 9 metrics from unit records | [metrics reference](docs/metrics.md)
- 2026-11-24 | 1.2.0 | `agentctl task validate` and `selfcheck` now reject an acceptance criterion with no observable predicate, naming its index | [backlog](../TODO/02-backlog.md)
- 2026-11-24 | 1.3.0 | Added `agentctl selfcheck --workspaces` (node_modules installed, local only), `agentctl preflight ports`, and a Claude Code PreToolUse hook refusing `git stash` and `docker compose run` port collisions | [backlog](../TODO/02-backlog.md)
- 2026-11-25 | 1.3.1 | Observable-criterion rule accepts invoke, exist and proof so merged specs such as POSTS-010 validate | [backlog](../TODO/02-backlog.md)
- 2026-11-27 | 1.4.0 | Added `agentctl docs graph`: writes `.ai/graph.json`, a typed, deterministic graph of links, mentions, citations and spec paths between docs, task specs and code | [doclint reference](docs/doclint.md)
- 2026-11-27 | 1.5.0 | `agentctl docs graph --of`, `--within` and `--task` query the committed graph: edges of a file, its neighbourhood, and a task's required_context closure | [doclint reference](docs/doclint.md)
- 2026-11-27 | 1.6.0 | `agentctl docs graph --orphans` lists unlinked docs and dangling edges, and `--check` (a docs-lint step in CI) fails on a stale `.ai/graph.json` or orphans/dangling edges beyond `.ai/graph-baseline.json` | [doclint reference](docs/doclint.md)
- 2026-11-27 | 1.7.0 | `agentctl docs graph`: a dangling edge from a decision (`type: decision`) is frozen history, not graph debt; `--orphans` lists it apart and the baseline drops such entries | [doclint reference](docs/doclint.md)
- 2026-11-27 | 1.8.0 | `docs graph` reads a Markdown path mention relative to the mentioning file's folder when it is not a root path, so skill references count as linked | [graph reference](docs/docgraph.md)
- 2026-11-28 | 1.9.0 | `agentctl docs graph`: an unfinished task's `allowed_paths` and `required_context` edges to files its unit will create are planned, not graph debt, until the task is COMPLETE; `--orphans` lists them apart | [graph reference](docs/docgraph.md)
- 2026-11-28 | 1.10.0 | `agent-guard` admits `.ai/graph.json` on an `agent/*` PR as task bookkeeping, since docs-lint holds it to a fresh build; the baselines stay forbidden | [graph reference](docs/docgraph.md)
- 2026-12-19 | 1.11.0 | `code_agent` may write `frontend/vite.config.ts`, build code a unit's build-level test pins (FRONTEND-085) | [permissions](docs/permissions.md)
- 2026-12-26 | 1.12.0 | `test_agent` may write `perf/tests/**`; `code_agent` is denied it and the performance budgets, scenarios, approved baselines and k6 workload, which CODEOWNERS now covers (ADR 0061) | [permissions](docs/permissions.md)
- 2026-12-26 | 1.12.1 | `metrics-publish` collects a unit whose recorded PR merged into a track branch, instead of failing the whole nightly batch | [metrics reference](docs/metrics.md)

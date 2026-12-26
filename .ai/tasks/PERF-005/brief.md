# PERF-005: ranking, reports and checks

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Notes

- Needs PERF-003 merged for the analysis and PERF-004's `run.json` for its input.
- `perf/budgets.json` is the Director's. Tests use fixture budgets.
- The ranking is a way to choose what to look at first, not a prediction of the gain. Say so in the report's own text.
- `perf/annotations.json` starts absent, and an absent file is a normal case.
- Standard library only, like the rest of the analysis.

Read first: `perf/README.md` and `wiki/GeneralContext/Decisions/0061-performance-measurement-infrastructure.md`.

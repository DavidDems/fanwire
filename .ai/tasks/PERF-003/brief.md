# PERF-003: trace analysis

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Notes

- Suggested modules under `perf/analysis/`: `traces.py` (load, validate, tree), `critical_path.py`, `aggregate.py`. No third-party import: this runs in CI with no install.
- Critical path: walk back from the root's end. At each moment the span to blame is the child that finished last before it, and time no child covers is the parent's own. Recurse into that child. Integer nanoseconds throughout, so the total can be exact.
- The browser and the backend run on different clocks. A backend span's duration is trustworthy and its position inside the browser's request is not. Say so in the output instead of hiding it.
- PERF-002 writes the records and PERF-004 adds the browser's. The record in criterion 2 is the whole interface; do not import either.

Read first: `perf/README.md` and `wiki/GeneralContext/Decisions/0061-performance-measurement-infrastructure.md`.

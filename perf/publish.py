"""Files one report in a checkout of the `perf-data` branch.

    python -m perf.publish <report dir> <perf-data checkout> [--keep 100]

The report directory holds what `perf.report` wrote plus the run's `run.json`, and nothing else:
raw traces never reach the branch (ADR 0061 item 7). It writes files only. The workflow commits
and pushes them.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

REQUIRED = ("run.json", "summary.md", "bottlenecks.json")
WATERFALL = re.compile(r"waterfall-[a-z0-9-]+\.txt")
MAX_FILE_BYTES = 2_000_000
COMMIT = re.compile(r"[0-9a-f]{40}")
STARTED_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


class PublishError(Exception):
    """The report may not be published."""


def publish(report: Path, data: Path, keep: int = 100) -> Path:
    files = _checked_files(report)
    target = data / "runs" / _run_name(report / "run.json")
    if target.exists():
        raise PublishError(f"{target.name} is already published")
    _copy(files, target)

    # Names start with the time, so name order is time order.
    names = sorted(path.name for path in target.parent.iterdir())
    for name in names[:-keep]:
        shutil.rmtree(target.parent / name)
    names = names[-keep:]

    latest = data / "latest"
    if latest.exists():
        shutil.rmtree(latest)
    shutil.copytree(target.parent / names[-1], latest)
    (data / "README.md").write_text(_index(names), encoding="utf-8", newline="\n")
    return target


def _checked_files(report: Path) -> list[Path]:
    files = sorted(report.iterdir())
    for path in files:
        if path.name not in REQUIRED and not WATERFALL.fullmatch(path.name):
            raise PublishError(f"{path.name} is not part of a report")
        if path.is_symlink() or not path.is_file():
            raise PublishError(f"{path.name} is not a plain file")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise PublishError(f"{path.name} is over {MAX_FILE_BYTES} bytes")
    missing = set(REQUIRED) - {path.name for path in files}
    if missing:
        raise PublishError(f"the report has no {', '.join(sorted(missing))}")
    return files


def _run_name(run_json: Path) -> str:
    meta = json.loads(run_json.read_text(encoding="utf-8"))["meta"]
    commit, started_at = str(meta["commit"]), str(meta["started_at"])
    if meta["dirty"] is not False:
        raise PublishError("the run was not made from a clean commit")
    if not COMMIT.fullmatch(commit) or not STARTED_AT.fullmatch(started_at):
        raise PublishError("run.json names no valid commit and start time")
    return f"{re.sub('[-:]', '', started_at)}-{commit[:12]}"


def _copy(files: list[Path], target: Path) -> None:
    target.mkdir(parents=True)
    for path in files:
        shutil.copyfile(path, target / path.name)


def _index(names: list[str]) -> str:
    rows = [f"- [{name}](runs/{name}/summary.md)" for name in reversed(names)]
    return "\n".join(
        [
            "# Performance reports",
            "",
            "Written by `.github/workflows/perf-publish.yml`. Do not edit by hand.",
            "How to read one: `perf/README.md` on `main`. The newest is [latest](latest/summary.md).",
            "",
            *rows,
            "",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="File one report in a perf-data checkout.")
    parser.add_argument("report", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--keep", type=int, default=100)
    args = parser.parse_args(argv)
    try:
        print(publish(args.report, args.data, args.keep))
    except PublishError as error:
        print(f"not published: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

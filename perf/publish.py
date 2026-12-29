"""Files one report in a checkout of the `perf-data` branch.

    python -m perf.publish <report dir> <perf-data checkout> [--keep 100]
    python -m perf.publish --suites <suite report dir> <perf-data checkout>
    python -m perf.publish --live <probe file> <perf-data checkout>

The report directory holds what `perf.report` wrote plus the run's `run.json`, and nothing else:
raw traces never reach the branch (ADR 0061 item 7). A suite report is what `perf.suite_report`
wrote. It writes files only. The workflow commits
and pushes them.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

REQUIRED = ("run.json", "summary.md", "bottlenecks.json")
SUITES_REQUIRED = ("suites.json", "summary.md")
WATERFALL = re.compile(r"waterfall-[a-z0-9-]+\.txt")
# The weekly run (20 iterations) writes a run.json of 3.5 MB, a run of 5 iterations 1.2 MB.
MAX_FILE_BYTES = 5_000_000
LIVE = Path("live/cold-start.jsonl")
LIVE_SHOWN = 30
COMMIT = re.compile(r"[0-9a-f]{40}")
STARTED_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


class PublishError(Exception):
    """The report may not be published."""


def publish(report: Path, data: Path, keep: int = 100) -> Path:
    files = _checked_files(report, REQUIRED, WATERFALL)
    meta = _read_meta(report / "run.json")
    if meta["dirty"] is not False:
        raise PublishError("the run was not made from a clean commit")
    return _file(files, meta, data, "runs", "latest", keep)


def publish_suites(report: Path, data: Path, keep: int = 100) -> Path:
    files = _checked_files(report, SUITES_REQUIRED)
    meta = _read_meta(report / "suites.json")
    return _file(files, meta, data, "suites", "latest-suites", keep)


def publish_live(probe: Path, data: Path) -> Path:
    row = json.loads(probe.read_text(encoding="utf-8"))
    times = [row.get("first_ms"), row.get("next_ms")]
    if set(row) != {"at", "first_ms", "next_ms"} or not all(type(t) is int for t in times):
        raise PublishError("the probe holds something other than its three values")
    if not STARTED_AT.fullmatch(str(row["at"])):
        raise PublishError("the probe names no valid time")
    history = data / LIVE
    history.parent.mkdir(exist_ok=True)
    with history.open("a", encoding="utf-8", newline="\n") as lines:
        lines.write(json.dumps(row) + "\n")
    (data / "README.md").write_text(_index(data), encoding="utf-8", newline="\n")
    return history


def _file(files: list[Path], meta: Any, data: Path, kind: str, newest: str, keep: int) -> Path:
    target = data / kind / _run_name(meta)
    if target.exists():
        raise PublishError(f"{target.name} is already published")
    _copy(files, target)

    # Names start with the time, so name order is time order.
    names = _names(data, kind)
    for name in names[:-keep]:
        shutil.rmtree(target.parent / name)

    latest = data / newest
    if latest.exists():
        shutil.rmtree(latest)
    shutil.copytree(target.parent / names[-1], latest)
    (data / "README.md").write_text(_index(data), encoding="utf-8", newline="\n")
    return target


def _names(data: Path, kind: str) -> list[str]:
    directory = data / kind
    return sorted(path.name for path in directory.iterdir()) if directory.exists() else []


def _checked_files(
    report: Path, required: tuple[str, ...], also: re.Pattern[str] | None = None
) -> list[Path]:
    files = sorted(report.iterdir())
    for path in files:
        if path.name not in required and not (also and also.fullmatch(path.name)):
            raise PublishError(f"{path.name} is not part of a report")
        if path.is_symlink() or not path.is_file():
            raise PublishError(f"{path.name} is not a plain file")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise PublishError(f"{path.name} is over {MAX_FILE_BYTES} bytes")
    missing = set(required) - {path.name for path in files}
    if missing:
        raise PublishError(f"the report has no {', '.join(sorted(missing))}")
    return files


def _read_meta(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))["meta"]


def _run_name(meta: Any) -> str:
    commit, started_at = str(meta["commit"]), str(meta["started_at"])
    if not COMMIT.fullmatch(commit) or not STARTED_AT.fullmatch(started_at):
        raise PublishError("the report names no valid commit and start time")
    return f"{re.sub('[-:]', '', started_at)}-{commit[:12]}"


def _copy(files: list[Path], target: Path) -> None:
    target.mkdir(parents=True)
    for path in files:
        shutil.copyfile(path, target / path.name)


def _index(data: Path) -> str:
    runs = [f"- [{name}](runs/{name}/summary.md)" for name in reversed(_names(data, "runs"))]
    suites = [
        f"- [{name}](suites/{name}/summary.md): {_suite_times(data / 'suites' / name)}"
        for name in reversed(_names(data, "suites"))
    ]
    lines = [
        "# Performance reports",
        "",
        "Written by `.github/workflows/perf-publish.yml`. Do not edit by hand.",
        "How to read them: `perf/README.md` on `main`.",
    ]
    if (data / LIVE).exists():
        lines += ["", "## The first call to the live site each day", "", *_live_rows(data / LIVE)]
    if runs:
        lines += ["", "## The app ([latest](latest/summary.md))", "", *runs]
    if suites:
        lines += ["", "## The test suites ([latest](latest-suites/summary.md))", "", *suites]
    return "\n".join([*lines, ""])


def _live_rows(history: Path) -> list[str]:
    rows = [json.loads(line) for line in history.read_text(encoding="utf-8").splitlines()]
    return [
        "Milliseconds, from a GitHub computer. The difference is about what a cold start costs.",
        "",
        "| When | First call | Next calls |",
        "| --- | ---: | ---: |",
        *(
            f"| {r['at']} | {r['first_ms']} | {r['next_ms']} |"
            for r in rows[: -LIVE_SHOWN - 1 : -1]
        ),
    ]


def _suite_times(directory: Path) -> str:
    suites = json.loads((directory / "suites.json").read_text(encoding="utf-8"))["suites"]
    return ", ".join(f"{name} {suite['wall_s'] / 60:.1f} min" for name, suite in suites.items())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="File one report in a perf-data checkout.")
    parser.add_argument("report", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--keep", type=int, default=100)
    parser.add_argument("--suites", action="store_true", help="the report is a suite report")
    parser.add_argument("--live", action="store_true", help="the report is a live probe's file")
    args = parser.parse_args(argv)
    try:
        if args.live:
            print(publish_live(args.report, args.data))
        else:
            file_report = publish_suites if args.suites else publish
            print(file_report(args.report, args.data, args.keep))
    except PublishError as error:
        print(f"not published: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

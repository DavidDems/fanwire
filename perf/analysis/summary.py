"""Writes summary.md for a reader who has never seen a report."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
from statistics import median_low

from perf.analysis.aggregate import Aggregate
from perf.analysis.bottlenecks import Bottleneck
from perf.analysis.evidence import Number, Page, Run, Sample, Statement
from perf.analysis.metrics import judged, routes, show, statements, values
from perf.analysis.sql import shorten, without_literals

NOT_MEASURED = ("CloudFront", "API Gateway", "Lambda", "RDS", "React components")
MAX_STATEMENTS = 10
SQL_LENGTH = 120

COMPONENTS = {
    "browser": "the page's own work and waiting while no request was running",
    "runner": "the test program's own time between requests",
    "network": "the part of a request outside the backend: sending, waiting and receiving",
    "framework": "FastAPI's work around the endpoint: dependencies, validation and serialization",
    "handler": "the endpoint's own Python code, without its database statements",
    "connection": "waiting for a database connection",
    "statement": "running one database statement; all its runs for the route are added up",
}
KINDS = {
    "measured": "read from a clock or a counter during the run",
    "derived": "calculated from measured values",
    "estimated": "calculated with an assumption: the browser and the backend have different "
    "clocks, so a backend step is placed in the middle of its request",
    "uninstrumented": "nothing recorded it, so there is no value",
    "uncorrelated": "recorded, but it fits nowhere in its iteration, so no total includes it",
}


@dataclass(frozen=True, slots=True)
class Report:
    run: Run
    aggregates: Mapping[str, Aggregate]
    bottlenecks: Sequence[Bottleneck]
    weights: Mapping[str, Number]
    notes: Mapping[str, str]
    statement_texts: Mapping[str, str]
    waterfalls: Mapping[str, str]


def summary(report: Report) -> str:
    sections = (
        _intro,
        _what_was_run,
        _bottlenecks,
        _durations,
        _pages,
        _routes,
        _slowest_statements,
        _not_measured,
        _kinds,
        _notes,
    )
    return "\n".join(line for section in sections for line in section(report)).rstrip() + "\n"


def _intro(_: Report) -> list[str]:
    return [
        "# Performance report",
        "",
        (
            "Where the time went when the scenarios below ran on one computer against a local copy of "
            "the app. A scenario is a scripted visit, and each repetition of it is an iteration. "
            "The times are not those of the live site; compare them only with another run on the "
            "same computer."
        ),
        "",
    ]


def _what_was_run(report: Report) -> list[str]:
    scenarios = [
        [
            _code(scenario.id),
            str(scenario.version),
            scenario.kind,
            _text(scenario.auth),
            _text(scenario.cache),
            _text(scenario.network),
            f"{len(report.run.samples_of(scenario.id))} of {report.run.attempts[scenario.id]}",
            _weight(report, scenario.id),
            _code(scenario.sha256[:12]),
        ]
        for scenario in report.run.scenarios.values()
    ]
    return [
        "## What was run",
        "",
        *_table(["", "Value"], _facts(report.run)),
        *_table(
            [
                "Scenario",
                "Version",
                "Driven by",
                "Visitor",
                "Cache",
                "Network limit",
                "Iterations completed",
                "Weight",
                "File hash",
            ],
            scenarios,
        ),
        (
            "Only completed iterations are used below. The weight says how much a scenario counts in "
            "the ranking."
        ),
        "",
    ]


def _facts(run: Run) -> list[list[str]]:
    meta, unavailable = run.meta, run.meta["unavailable"]
    memory, dirty = meta["memory_bytes"], meta["dirty"]
    facts = {
        "commit": ("Commit", meta["commit"]),
        "dirty": (
            "Working tree",
            None if dirty is None else "dirty: it had uncommitted changes" if dirty else "clean",
        ),
        "started_at": ("Started", meta["started_at"]),
        "os": ("Operating system", meta["os"]),
        "cpus": ("CPUs", meta["cpus"]),
        "memory_bytes": ("Memory", None if memory is None else f"{show(memory / 2**30, 1)} GiB"),
        "postgres_version": ("PostgreSQL", meta["postgres_version"]),
        "workers": ("Backend worker processes", meta["workers"]),
        "seed_counts": ("Rows in the test database", _pairs(meta["seed_counts"])),
        "images": ("Container images", _pairs(meta["images"])),
        "instrumentation_version": ("Instrumentation version", meta["instrumentation_version"]),
    }
    rows = [
        [name, _text(f"not read: {unavailable[key]}" if value is None else str(value))]
        for key, (name, value) in facts.items()
    ]
    # A reason can also be about a part of a value, such as one table's row count.
    rows += [
        [_text(key), _text(f"not read: {reason}")]
        for key, reason in sorted(unavailable.items())
        if key not in facts
    ]
    return rows


def _pairs(by_name: Mapping[str, object] | None) -> str | None:
    if by_name is None:
        return None
    return ", ".join(f"{name}: {value}" for name, value in sorted(by_name.items()))


def _weight(report: Report, scenario_id: str) -> str:
    if scenario_id in report.weights:
        return show(report.weights[scenario_id])
    return "1 (default: not in the budgets file)"


def _bottlenecks(report: Report) -> list[str]:
    lines = ["## Bottlenecks, largest first", ""]
    if not report.bottlenecks:
        return [*lines, "None, because no iteration completed.", ""]
    rows = [
        [
            str(place),
            show(bottleneck.score),
            show(bottleneck.critical_path_ms),
            bottleneck.kind,
            _code(bottleneck.key.scenario),
            bottleneck.key.component,
            _code(bottleneck.key.route) if bottleneck.key.route else "",
            _statement(report, bottleneck.key.fingerprint),
            _code(bottleneck.key.id),
        ]
        for place, bottleneck in enumerate(report.bottlenecks, 1)
    ]
    used = {bottleneck.key.component for bottleneck in report.bottlenecks}
    return [
        *lines,
        (
            "Use this list to choose what to look at first. It is not a prediction of what a fix "
            "would gain."
        ),
        "",
        (
            "The time comes from one real iteration per scenario, the one with the median duration. "
            "Each moment of it is given to the one step that the iteration was waiting for, so a "
            "scenario's times never add up to more than the iteration. The score is that time "
            "multiplied by the scenario's weight. The kind applies to both."
        ),
        "",
        *_table(
            [
                "Rank",
                "Score",
                "Time in ms",
                "Kind",
                "Scenario",
                "Component",
                "Route",
                "Statement",
                "Id",
            ],
            rows,
        ),
        "The components:",
        "",
        *[f"- **{name}**: {meaning}" for name, meaning in COMPONENTS.items() if name in used],
        "",
    ]


def _durations(report: Report) -> list[str]:
    rows = []
    for scenario_id in report.run.scenarios:
        stats = report.aggregates.get(scenario_id)
        if stats is None:
            rows.append([_code(scenario_id), "0", *["none"] * 4, "", ""])
            continue
        times = stats["duration_ns"]
        p95 = times["p95"]
        file = report.waterfalls[scenario_id]
        rows.append(
            [
                _code(scenario_id),
                str(stats["count"]),
                show(times["min"] / 1e6),
                show(times["median"] / 1e6),
                f"none ({stats['p95_reason']})" if p95 is None else show(p95 / 1e6),
                show(times["max"] / 1e6),
                "measured",
                f"[{file}]({file})",
            ]
        )
    return [
        "## How long an iteration took",
        "",
        (
            "In milliseconds. p95 is the time that 95% of the iterations stayed within. The waterfall "
            "draws the iteration with the median duration, step by step."
        ),
        "",
        *_table(
            ["Scenario", "Samples", "Fastest", "Median", "p95", "Slowest", "Kind", "Waterfall"],
            rows,
        ),
    ]


def _pages(report: Report) -> list[str]:
    rows = []
    for scenario_id in report.run.scenarios:
        pages = [s.page for s in report.run.samples_of(scenario_id) if s.page is not None]
        if pages:
            cells = [
                _page_metric([getattr(page, field.name) for page in pages])
                for field in fields(Page)
            ]
            rows.append([_code(scenario_id), *cells, "measured"])
    if not rows:
        return []
    return [
        "## How the page loaded",
        "",
        (
            "Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 "
            "means that nothing moved."
        ),
        "",
        *_table(
            [
                "Scenario",
                "First byte ms",
                "First content ms",
                "Largest content ms",
                "Layout shift",
                "Long tasks ms",
                "JavaScript bytes",
                "All bytes",
                "Kind",
            ],
            rows,
        ),
    ]


def _page_metric(found: Sequence[Number | None]) -> str:
    known = [value for value in found if value is not None]
    if not known:
        return "not reported"
    partly = "" if len(known) == len(found) else f" ({len(known)} of {len(found)} reported)"
    return show(median_low(known), 4) + partly


def _routes(report: Report) -> list[str]:
    rows, repeated = [], []
    for scenario_id in report.run.scenarios:
        samples = report.run.samples_of(scenario_id)
        for route in routes(samples):
            place = [_code(scenario_id), _code(route)]
            counts = values(samples, "statements", route)
            sizes = values(samples, "response_bytes", route)
            times = values(samples, "duration_ms", route)
            rows.append(
                [
                    *place,
                    str(len(counts)),
                    _or_unknown(judged("statements", counts), _why_unknown(samples)),
                    _or_unknown(judged("response_bytes", sizes), "uninstrumented"),
                    _or_unknown(judged("duration_ms", times), "uninstrumented"),
                ]
            )
            repeated += [
                [*place, str(runs), _statement(report, statement)]
                for statement, runs in _repeats(samples, route)
            ]
    lines = ["## Requests and their database statements", ""]
    if not rows:
        return [*lines, "None, because no measured request completed.", ""]
    lines += [
        (
            "Statements and bytes are the largest seen in any single request, because a page can load "
            "different content each time."
        ),
        "",
        *_table(
            [
                "Scenario",
                "Route",
                "Requests",
                "Statements (derived)",
                "Response bytes (measured)",
                "Median ms (measured)",
            ],
            rows,
        ),
        "### Statements that ran more than once in one request",
        "",
    ]
    if not repeated:
        return [*lines, "None was found in the requests whose statements are known.", ""]
    return [
        *lines,
        "Often a query inside a loop, which one query for all the rows could replace.",
        "",
        *_table(["Scenario", "Route", "Times in one request (derived)", "Statement"], repeated),
    ]


def _or_unknown(value: Number | None, kind: str) -> str:
    return f"not known ({kind})" if value is None else show(value)


def _why_unknown(samples: Iterable[Sample]) -> str:
    lost = any(sample.trace.uncorrelated for sample in samples)
    return "uncorrelated" if lost else "uninstrumented"


def _repeats(samples: Iterable[Sample], route: str) -> list[tuple[str, int]]:
    """Statements with their highest count in one request, where that is above 1."""
    most: Counter[str] = Counter()
    for sample in samples:
        for request in sample.measured_requests:
            if request.route == route:
                most |= statements(sample, request) or Counter()
    repeated = [(statement, times) for statement, times in most.items() if times > 1]
    return sorted(repeated, key=lambda item: (-item[1], item[0]))


def _slowest_statements(report: Report) -> list[str]:
    lines = ["## Slowest database statements", ""]
    if not report.run.statements:
        return [*lines, "The run recorded none.", ""]
    lines += [
        (
            f"The {MAX_STATEMENTS} with the most time in total, as PostgreSQL counted them over all "
            "iterations after the warm-up. They include the steps before a measurement starts, so "
            "they do not match the single iterations above."
        ),
        "",
    ]
    by_scenario: defaultdict[str | None, list[Statement]] = defaultdict(list)
    for statement in report.run.statements:
        by_scenario[statement.scenario].append(statement)
    for scenario_id in (*report.run.scenarios, None):
        if scenario_id in by_scenario:
            place = "All scenarios together" if scenario_id is None else _code(scenario_id)
            lines += [f"### {place}", "", *_statement_table(by_scenario[scenario_id])]
    return lines


def _statement_table(found: Iterable[Statement]) -> list[str]:
    ordered = sorted(found, key=lambda statement: (-statement.total_ms, statement.query))
    rows = [
        [
            show(statement.total_ms),
            show(statement.mean_ms),
            str(statement.calls),
            str(statement.rows),
            "measured",
            _code(shorten(without_literals(statement.query), SQL_LENGTH)),
        ]
        for statement in ordered[:MAX_STATEMENTS]
    ]
    return _table(["Total ms", "Mean ms", "Calls", "Rows", "Kind", "Statement"], rows)


def _not_measured(report: Report) -> list[str]:
    rows = [[name, "uninstrumented"] for name in NOT_MEASURED]
    lost = [
        [_code(scenario_id), str(count), "uncorrelated"]
        for scenario_id in report.run.scenarios
        if (count := sum(len(s.trace.uncorrelated) for s in report.run.samples_of(scenario_id)))
    ]
    lines = [
        "## What was not measured",
        "",
        "A local run cannot see these parts of the live site, so their time is unknown, not zero:",
        "",
        *_table(["Part", "Kind"], rows),
    ]
    if lost:
        lines += [
            (
                "Some recorded steps fit nowhere in their iteration. No total includes them, so "
                "statement counts are not known, and part of what is listed as network may be the "
                "backend's work:"
            ),
            "",
            *_table(["Scenario", "Steps", "Kind"], lost),
        ]
    return lines


def _kinds(_: Report) -> list[str]:
    return [
        "## What the kinds mean",
        "",
        *[f"- **{kind}**: {meaning}" for kind, meaning in KINDS.items()],
        "",
    ]


def _notes(report: Report) -> list[str]:
    if not report.notes:
        return []
    known = {bottleneck.key.id for bottleneck in report.bottlenecks}
    return [
        "## Notes (opinion, not evidence)",
        "",
        "Written by people or agents about a bottleneck. They change no score and no order.",
        "",
        *[
            f"- {_code(key)}{'' if key in known else ' (not in this report)'}: {_text(note)}"
            for key, note in sorted(report.notes.items())
        ],
        "",
    ]


def _statement(report: Report, fingerprint: str | None) -> str:
    if fingerprint is None:
        return ""
    text = shorten(report.statement_texts.get(fingerprint, ""), SQL_LENGTH)
    return f"{_code(fingerprint)} {_code(text)}" if text else _code(fingerprint)


def _table(header: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    """The cells must be Markdown already."""
    lines = [header, ["---"] * len(header), *rows]
    return [*(f"| {' | '.join(line)} |" for line in lines), ""]


def _text(value: str) -> str:
    """On one line, and unable to end a table cell."""
    return " ".join(value.split()).replace("\\", "\\\\").replace("|", "\\|")


def _code(value: str) -> str:
    return f"`{_text(value).replace('`', chr(39))}`"

"""perf/publish.py files one report in a checkout of the perf-data branch."""

import json

import pytest

from perf import publish

COMMIT = "c0ffee1234567890c0ffee1234567890c0ffee12"


def report(root, started="2026-12-26T10:11:12Z", commit=COMMIT, dirty=False, name="report"):
    directory = root / name
    directory.mkdir()
    meta = {"commit": commit, "dirty": dirty, "started_at": started}
    (directory / "run.json").write_text(json.dumps({"schema": 1, "meta": meta}), encoding="utf-8")
    (directory / "summary.md").write_text(f"# Report {name}\n", encoding="utf-8")
    (directory / "bottlenecks.json").write_text("{}\n", encoding="utf-8")
    (directory / "waterfall-home.txt").write_text("home\n", encoding="utf-8")
    return directory


def runs(data):
    return sorted(path.name for path in (data / "runs").iterdir())


def test_a_report_is_filed_by_time_and_commit(tmp_path):
    data = tmp_path / "data"
    publish.publish(report(tmp_path), data)
    filed = data / "runs" / "20261226T101112Z-c0ffee123456"
    assert sorted(path.name for path in filed.iterdir()) == [
        "bottlenecks.json",
        "run.json",
        "summary.md",
        "waterfall-home.txt",
    ]


def test_latest_holds_only_the_newest_report(tmp_path):
    data = tmp_path / "data"
    first = report(tmp_path, name="first")
    (first / "waterfall-gone.txt").write_text("old\n", encoding="utf-8")
    publish.publish(first, data)
    publish.publish(report(tmp_path, "2026-12-27T00:00:00Z", name="second"), data)
    assert (data / "latest" / "summary.md").read_text(encoding="utf-8") == "# Report second\n"
    assert not (data / "latest" / "waterfall-gone.txt").exists()


def test_an_older_report_arriving_late_does_not_replace_latest(tmp_path):
    data = tmp_path / "data"
    publish.publish(report(tmp_path, "2026-12-27T00:00:00Z", name="newer"), data)
    publish.publish(report(tmp_path, "2026-12-26T00:00:00Z", name="older"), data)
    assert (data / "latest" / "summary.md").read_text(encoding="utf-8") == "# Report newer\n"
    assert len(runs(data)) == 2


def test_the_index_lists_every_run_newest_first(tmp_path):
    data = tmp_path / "data"
    for day in (26, 28, 27):
        publish.publish(report(tmp_path, f"2026-12-{day}T00:00:00Z", name=f"r{day}"), data)
    index = (data / "README.md").read_text(encoding="utf-8")
    places = [
        index.index(f"runs/202612{day}T000000Z-c0ffee123456/summary.md") for day in (28, 27, 26)
    ]
    assert places == sorted(places)


def test_the_oldest_runs_are_dropped_beyond_the_limit(tmp_path):
    data = tmp_path / "data"
    for day in (1, 2, 3):
        publish.publish(report(tmp_path, f"2026-12-0{day}T00:00:00Z", name=f"r{day}"), data, keep=2)
    assert runs(data) == ["20261202T000000Z-c0ffee123456", "20261203T000000Z-c0ffee123456"]
    assert "20261201" not in (data / "README.md").read_text(encoding="utf-8")


def test_filing_the_same_run_twice_is_refused(tmp_path):
    data = tmp_path / "data"
    source = report(tmp_path)
    publish.publish(source, data)
    with pytest.raises(publish.PublishError, match="already"):
        publish.publish(source, data)


@pytest.mark.parametrize("name", ["spans.jsonl", "tokens.json", "page.html", "run.json.bak"])
def test_any_other_file_is_refused_and_nothing_is_written(tmp_path, name):
    source = report(tmp_path)
    (source / name).write_text("x", encoding="utf-8")
    with pytest.raises(publish.PublishError, match=name):
        publish.publish(source, tmp_path / "data")
    assert not (tmp_path / "data").exists()


def test_a_directory_in_the_report_is_refused(tmp_path):
    source = report(tmp_path)
    (source / "waterfall-x.txt").mkdir()
    with pytest.raises(publish.PublishError, match=r"waterfall-x\.txt"):
        publish.publish(source, tmp_path / "data")


def test_a_weekly_runs_file_is_filed(tmp_path):
    """20 iterations of every scenario made a run.json of 3.5 MB on 2026-12-28; it was refused."""
    source = report(tmp_path)
    run = json.loads((source / "run.json").read_text(encoding="utf-8"))
    (source / "run.json").write_text(json.dumps({**run, "samples": "x" * 3_600_000}))
    filed = publish.publish(source, tmp_path / "data")
    assert (filed / "run.json").stat().st_size > 3_600_000


def test_an_oversized_file_is_refused(tmp_path):
    source = report(tmp_path)
    (source / "summary.md").write_bytes(b"x" * (publish.MAX_FILE_BYTES + 1))
    with pytest.raises(publish.PublishError, match=r"summary\.md"):
        publish.publish(source, tmp_path / "data")


@pytest.mark.parametrize("missing", ["run.json", "summary.md", "bottlenecks.json"])
def test_an_incomplete_report_is_refused(tmp_path, missing):
    source = report(tmp_path)
    (source / missing).unlink()
    with pytest.raises(publish.PublishError, match=missing):
        publish.publish(source, tmp_path / "data")


@pytest.mark.parametrize(
    "bad",
    [
        {"dirty": True},
        {"dirty": None},
        {"commit": "../../etc"},
        {"commit": None},
        {"started": "yesterday"},
        {"started": "2026-12-26T10:11:12Z/../x"},
    ],
)
def test_a_run_that_names_no_clean_commit_and_time_is_refused(tmp_path, bad):
    with pytest.raises(publish.PublishError):
        publish.publish(report(tmp_path, **bad), tmp_path / "data")
    assert not (tmp_path / "data").exists()


def test_the_command_line_files_a_report(tmp_path, capsys):
    data = tmp_path / "data"
    assert publish.main([str(report(tmp_path)), str(data)]) == 0
    assert len(runs(data)) == 1
    assert publish.main([str(tmp_path / "report"), str(data)]) == 1
    assert "already" in capsys.readouterr().err

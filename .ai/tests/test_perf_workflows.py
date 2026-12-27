"""The performance jobs in CI (ADR 0061 items 7 to 9).

What each could get wrong without failing: publish from a branch, hand the write token to the
job that runs the app's code, start itself, or weaken the yardstick on an agent's branch.
"""

import re

import pytest
from test_workflows import (
    TEST_AGENT_WF,
    WORKFLOWS,
    _timeouts_and_needs,
    job_block,
    job_names,
    live_lines,
    step,
    step_if,
    step_title,
    steps_in,
)

PUBLISH = WORKFLOWS / "perf-publish.yml"


@pytest.fixture
def publish() -> str:
    return PUBLISH.read_text(encoding="utf-8")


@pytest.fixture
def gate() -> str:
    return TEST_AGENT_WF.read_text(encoding="utf-8")


def triggers(text: str) -> str:
    return text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]


class TestThePublisher:
    def test_it_starts_from_main_a_schedule_or_a_person(self, publish):
        block = triggers(publish)
        assert re.findall(r"^  (\w+):", block, re.MULTILINE) == [
            "push",
            "schedule",
            "workflow_run",
            "workflow_dispatch",
        ]
        assert "    branches: [main]" in block.splitlines()

    def test_it_starts_only_when_something_it_measures_changed(self, publish):
        paths = re.findall(r'^      - "([^"]+)"', triggers(publish), re.MULTILINE)
        assert {"backend/app/**", "frontend/src/**", "perf/**"} <= set(paths)
        assert not any(path.startswith(("wiki", ".ai", "**")) for path in paths)

    def test_one_run_at_a_time_and_none_is_cancelled(self, publish):
        assert "\nconcurrency:\n  group: perf-publish\n  cancel-in-progress: false\n" in publish

    def test_only_the_job_that_runs_no_app_code_can_write(self, publish):
        assert "\npermissions: {}\n" in publish
        assert job_names(publish) == [
            "measure",
            "publish",
            "publish-suites",
            "probe-live",
            "publish-live",
        ]
        measure, write = job_block(publish, "measure"), job_block(publish, "publish")
        assert re.findall(r"^      ([\w-]+): (\w+)", measure.split("steps:")[0], re.MULTILINE)[
            0
        ] == ("contents", "read")
        assert "write" not in "\n".join(live_lines(measure.split("steps:")[0]))
        assert re.findall(r"(\w+): write", write) == ["contents"]
        live = "\n".join(live_lines(write))
        for runs_app_code in ("measure.ps1", "docker", "npm", "pip install"):
            assert runs_app_code not in live

    def test_neither_job_keeps_a_token_in_its_checkout(self, publish):
        checkouts = [
            chunk
            for name in job_names(publish)
            for chunk in steps_in(job_block(publish, name))
            if "uses: actions/checkout@" in chunk
        ]
        assert len(checkouts) >= 2
        assert all("persist-credentials: false" in chunk for chunk in checkouts)

    def test_only_the_push_step_holds_the_token_and_it_pushes_one_branch(self, publish):
        holders = [
            step_title(chunk)
            for name in job_names(publish)
            for chunk in steps_in(job_block(publish, name))
            if "github.token" in chunk or "secrets." in chunk
        ]
        assert [title for title in holders if "download-artifact" not in title] == [
            "Push to perf-data",
            "Push to perf-data",
            "Push to perf-data",
        ]
        pushes = [line for line in live_lines(publish) if re.search(r"\bgit\b.*\bpush\b", line)]
        assert len(pushes) == 3
        assert all(p.endswith('push "$REMOTE" HEAD:refs/heads/perf-data') for p in pushes)
        assert "--force" not in publish and "+HEAD" not in publish

    def test_it_publishes_only_a_full_run_of_main(self, publish):
        condition = job_block(publish, "publish").split("steps:")[0]
        assert "github.ref == 'refs/heads/main'" in condition
        assert "inputs.scenario == ''" in condition

    def test_typed_inputs_reach_the_script_as_checked_variables(self, publish):
        live = "\n".join(live_lines(publish))
        assert not re.search(r"-(Scenario|Iterations) \$\{\{", live)
        body = step(publish, "Check the inputs")
        assert "[a-z0-9-]" in body and "exit 1" in body

    def test_traces_are_kept_14_days_and_never_published(self, publish):
        traces = step(publish, "Keep the traces for 14 days")
        assert "retention-days: 14" in traces
        assert "spans.jsonl" not in "\n".join(live_lines(job_block(publish, "publish")))

    def test_every_job_has_a_timeout(self, publish):
        for name in job_names(publish):
            assert re.search(r"^    timeout-minutes: \d+", job_block(publish, name), re.MULTILINE)


class TestThePullRequestCheck:
    def test_both_jobs_are_required(self, gate):
        needs = _timeouts_and_needs(gate)["gate"][1]
        assert {"perf-tools-test", "perf-counts"} <= set(needs)

    def test_the_counts_are_checked_when_the_app_or_the_yardstick_changes(self, gate):
        group = gate.split('"perf": (', 1)[1].split(")", 1)[0]
        assert {"perf/", "backend/app/", "backend/alembic/", "frontend/src/"} <= set(
            re.findall(r'"([^"]+)"', group)
        )
        for name in ("perf-tools-test", "perf-counts"):
            assert "needs.changes.outputs.perf == 'true'" in job_block(gate, name)
        assert "perf=true" in gate.split('if [ "$EVENT" != "pull_request" ]')[1].split("exit 0")[0]

    def test_the_count_check_stays_out_of_a_dispatched_verdict(self, gate):
        assert "github.event_name == 'pull_request'" in job_block(gate, "perf-counts")

    def test_the_tools_tests_run_every_file(self, gate):
        live = "\n".join(live_lines(job_block(gate, "perf-tools-test")))
        assert "python -m pytest perf/tests" in live
        assert "node --test perf/tests/*.test.mjs" in live

    def test_the_count_check_can_fail_the_job(self, gate):
        block = job_block(gate, "perf-counts")
        titled = {step_title(chunk): chunk for chunk in steps_in(block)}
        for name in ("Measure this change", "Check the count budgets"):
            assert "continue-on-error" not in titled[name], name
            assert step_if(titled[name]) == "", name
        assert "    continue-on-error" not in block.splitlines()

    def test_a_weaker_yardstick_fails_an_agents_branch(self, gate):
        body = step(gate, "Refuse a weaker yardstick from an agent")
        assert "--shrunk" in body
        assert "agent/*" in body
        assert "HEAD_REF: ${{ github.event.pull_request.head.ref }}" in body

    def test_the_comparison_never_blocks(self, gate):
        for name in ("Measure the base", "Compare with the base"):
            assert "continue-on-error: true" in step(gate, name)

    def test_it_only_reads(self, gate):
        block = job_block(gate, "perf-counts")
        assert "write" not in "\n".join(live_lines(block))
        assert "secrets." not in block and "github.token" not in block
        assert re.search(r"^    timeout-minutes: \d+", block, re.MULTILINE)


class TestTheSuiteTimes:
    """How long the tests themselves take. It informs and never blocks."""

    def test_both_suites_keep_their_timings_and_cannot_fail_for_them(self, gate):
        for name in ("backend-test", "frontend-test"):
            titled = {step_title(c): c for c in steps_in(job_block(gate, name))}
            for title in ("Show where the test time went", "Keep the test timings"):
                assert "continue-on-error: true" in titled[title], (name, title)
                assert step_if(titled[title]) == "${{ !cancelled() }}", (name, title)

    def test_it_publishes_only_finished_runs_of_main(self, publish):
        start = "    workflows: [test-agent]\n    types: [completed]\n    branches: [main]"
        assert start in triggers(publish)
        condition = job_block(publish, "publish-suites").split("steps:")[0]
        assert "github.event.workflow_run.event == 'push'" in condition
        assert "github.event.workflow_run.head_branch == 'main'" in condition

    def test_a_finished_test_run_never_starts_a_measurement(self, publish):
        for name in ("measure", "publish"):
            condition = job_block(publish, name).split("steps:")[0]
            assert "github.event_name != 'workflow_run'" in condition

    def test_it_runs_no_app_code(self, publish):
        block = job_block(publish, "publish-suites")
        granted = re.findall(r"^      ([\w-]+): (read|write)\b", block, re.MULTILINE)
        assert dict(granted) == {"actions": "read", "contents": "write"}
        live = "\n".join(live_lines(block))
        for runs_app_code in ("measure.ps1", "docker", "npm", "pip install", "pytest"):
            assert runs_app_code not in live


class TestTheColdStart:
    def test_the_deployed_image_is_checked_and_required(self, gate):
        assert "cold-start" in _timeouts_and_needs(gate)["gate"][1]
        block = job_block(gate, "cold-start")
        assert "target: lambda" in block
        assert "python -m perf.cold_start" in block
        assert "continue-on-error" not in "\n".join(live_lines(block))

    def test_the_live_probe_runs_once_a_day_and_nothing_else_does_then(self, publish):
        daily = "github.event.schedule == '17 9 * * *'"
        assert "    - cron: \"17 9 * * *\"" in publish
        assert daily in job_block(publish, "probe-live").split("steps:")[0]
        assert "needs: probe-live" in job_block(publish, "publish-live").split("steps:")[0]
        for name in ("measure", "publish"):
            condition = job_block(publish, name).split("steps:")[0]
            assert daily.replace("==", "!=") in condition

    def test_the_live_probe_makes_three_reads_of_one_public_address(self, publish):
        body = step(job_block(publish, "probe-live"), "Time the live site")
        assert body.count("https://") == 1
        assert "https://fanwire.daviddems.com/api/health/version" in body
        assert "--calls 3" in body

    def test_the_job_that_calls_the_live_site_cannot_write(self, publish):
        probe = job_block(publish, "probe-live")
        assert "contents: read" in probe
        assert "contents: write" not in probe
        assert "github.token" not in probe
        writer = job_block(publish, "publish-live")
        scripts = "\n".join(live_lines(writer))
        assert "live_probe" not in scripts
        assert "ROW: ${{ needs.probe-live.outputs.row }}" in writer
        assert "needs.probe-live" not in scripts  # the row is data, never part of a script

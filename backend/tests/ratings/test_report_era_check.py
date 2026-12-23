"""The fit report's era check stays short enough for the reference-doc budget.

The report is a reference doc (2,500 words). A spread row for every season made
the generated file overrun it once the data reached 2025-26, so the era check
shows the range, the 1996-97 step and every fifth season.
"""

from __future__ import annotations

from app.ratings.report import era_check_lines, split_spot_check


def _spreads(first: int = 1981, last: int = 2025) -> dict[str, float]:
    return {f"{y}-{(y + 1) % 100:02d}": 100.0 + (y - 1981) for y in range(first, last + 1)}


def test_the_era_check_is_a_summary_and_a_handful_of_rows_not_one_per_season():
    lines = era_check_lines(_spreads())

    rows = [line for line in lines if line.startswith(("| 19", "| 20"))]
    assert 0 < len(rows) <= 12
    assert len(lines) <= 18


def test_the_summary_names_the_range_and_the_1996_97_step():
    text = "\n".join(era_check_lines(_spreads()))

    assert "1981-82" in text and "2025-26" in text  # the first and the last season shown
    assert "1995-96" in text and "1996-97" in text
    assert "+1.0" in text  # the step across 1996-97, with its sign
    assert "100.0" in text and "144.0" in text  # the smallest and the largest spread


def test_a_run_without_1996_97_still_renders():
    lines = era_check_lines(_spreads(2000, 2010))

    assert lines
    assert not any("1996-97" in line for line in lines)


# ------------------------------------------------------------------ the split

_REPORT = (
    "---\ntype: reference\n---\n\n# 0x0Ab — Ratings: fit results\n\n"
    "**Agent-facing.** Intro.\n\n## Fitted constants\n\n| a | b |\n\n"
    "## Spot-check list\n\nFor the human.\n\n### Top 50 by all-time peak\n\n| 1 | X |\n"
)


def test_the_spot_check_lists_move_to_their_own_reference_doc():
    results, spot = split_spot_check(_REPORT)

    assert "## Fitted constants" in results
    assert "Top 50 by all-time peak" not in results
    assert "[[0x0Ac-ratings-spot-check]]" in results
    assert spot.startswith("---\ntype: reference\n---")
    assert "# 0x0Ac — Ratings: spot-check lists" in spot
    assert "### Top 50 by all-time peak" in spot
    assert "[[0x0Ab-ratings-fit-results]]" in spot


def test_nothing_is_lost_in_the_split():
    results, spot = split_spot_check(_REPORT)

    for kept in ("For the human.", "| 1 | X |", "| a | b |", "Intro."):
        assert kept in results + spot

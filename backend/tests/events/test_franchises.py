"""EVENTS-026: app.events.franchises, the franchise eras as reference data.

Pure tests: no database. `FRANCHISE_ERAS` is a tuple of frozen
`FranchiseEra(nba_team_id, first_season, last_season, name, nickname,
abbreviation, conference, division)`; `last_season` None marks the open
(current) era. The module is imported on first use inside each test (the `franchises`
fixture is a lazy proxy), so its absence fails the tests, not the collection
or their setup.

Every season range is bounded above by `UPPER`, a fixed season, so the
coverage test does not rot as the calendar moves.
"""

from __future__ import annotations

import dataclasses
import itertools
import re
from collections import defaultdict

import pytest

from app.events.dataset import TEAMS

UPPER = "2026-27"
FLOOR = "1979-80"
CHARLOTTE = 1610612766
CHARLOTTE_GAP = ("2002-03", "2003-04")

# The first season of every franchise that did not exist in 1979-80.
EXPANSION_START = {
    1610612742: "1980-81",  # Dallas
    1610612766: "1988-89",  # Charlotte
    1610612748: "1988-89",  # Miami
    1610612753: "1989-90",  # Orlando
    1610612750: "1989-90",  # Minnesota
    1610612761: "1995-96",  # Toronto
    1610612763: "1995-96",  # Vancouver / Memphis
    1610612740: "2002-03",  # New Orleans
}


class _Lazy:
    """app.events.franchises, imported at first attribute access, which is
    inside a test body: a missing module fails the test, not its setup."""

    def __getattr__(self, name: str):
        from app.events import franchises

        return getattr(franchises, name)


@pytest.fixture()
def franchises() -> _Lazy:
    return _Lazy()


def _start(season: str) -> int:
    return int(season[:4])


def _label(start: int) -> str:
    return f"{start}-{(start + 1) % 100:02d}"


def _by_team(franchises) -> dict[int, list]:
    grouped: dict[int, list] = defaultdict(list)
    for era in franchises.FRANCHISE_ERAS:
        grouped[era.nba_team_id].append(era)
    return {
        team: sorted(eras, key=lambda e: _start(e.first_season)) for team, eras in grouped.items()
    }


def _era(franchises, nba_team_id: int, season: str):
    covering = [
        e
        for e in franchises.FRANCHISE_ERAS
        if e.nba_team_id == nba_team_id
        and _start(e.first_season) <= _start(season)
        and (e.last_season is None or _start(season) <= _start(e.last_season))
    ]
    assert len(covering) == 1, (nba_team_id, season, covering)
    return covering[0]


def _covered(franchises, nba_team_id: int, season: str) -> bool:
    return any(
        e.nba_team_id == nba_team_id
        and _start(e.first_season) <= _start(season)
        and (e.last_season is None or _start(season) <= _start(e.last_season))
        for e in franchises.FRANCHISE_ERAS
    )


# ------------------------------------------------------------------- shape


def test_the_eras_are_a_tuple_of_frozen_franchise_eras(franchises):
    assert isinstance(franchises.FRANCHISE_ERAS, tuple)
    assert franchises.FRANCHISE_ERAS
    assert all(isinstance(e, franchises.FranchiseEra) for e in franchises.FRANCHISE_ERAS)
    assert [f.name for f in dataclasses.fields(franchises.FranchiseEra)] == [
        "nba_team_id",
        "first_season",
        "last_season",
        "name",
        "nickname",
        "abbreviation",
        "conference",
        "division",
    ]


def test_a_franchise_era_is_frozen(franchises):
    era = franchises.FRANCHISE_ERAS[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        era.name = "Somebody Else"


def test_every_era_has_well_formed_seasons_and_text(franchises):
    for era in franchises.FRANCHISE_ERAS:
        for season in (era.first_season, era.last_season):
            if season is None:
                continue
            assert re.fullmatch(r"\d{4}-\d{2}", season), era
            assert season == _label(_start(season)), era
        if era.last_season is not None:
            assert _start(era.first_season) <= _start(era.last_season), era
        for value in (era.name, era.nickname, era.abbreviation, era.conference, era.division):
            assert isinstance(value, str) and value.strip() == value and value, era
        assert era.name.endswith(era.nickname), era
        assert era.conference in {"Eastern", "Western"}, era


def test_every_era_belongs_to_one_of_the_30_franchises(franchises):
    assert {e.nba_team_id for e in franchises.FRANCHISE_ERAS} == set(TEAMS)


# ---------------------------------------------------------------- coverage


@pytest.mark.parametrize("nba_team_id", sorted(TEAMS))
def test_eras_do_not_overlap_and_each_runs_through_consecutive_seasons(franchises, nba_team_id):
    eras = _by_team(franchises)[nba_team_id]

    for earlier, later in itertools.pairwise(eras):
        assert earlier.last_season is not None, f"{earlier} is open but is not the last era"
        assert _start(earlier.last_season) < _start(later.first_season), (earlier, later)
    assert len({e.first_season for e in eras}) == len(eras)


@pytest.mark.parametrize("nba_team_id", sorted(TEAMS))
def test_the_open_era_is_today_s_team_row_exactly(franchises, nba_team_id):
    eras = _by_team(franchises)[nba_team_id]
    open_eras = [e for e in eras if e.last_season is None]

    assert open_eras == [eras[-1]]
    today = TEAMS[nba_team_id]
    last = eras[-1]
    assert (last.name, last.abbreviation, last.conference, last.division) == (
        today.name,
        today.abbreviation,
        today.conference,
        today.division,
    )


@pytest.mark.parametrize("nba_team_id", sorted(TEAMS))
def test_every_season_from_the_franchise_s_first_is_covered(franchises, nba_team_id):
    first = EXPANSION_START.get(nba_team_id, FLOOR)
    gap = set(CHARLOTTE_GAP) if nba_team_id == CHARLOTTE else set()

    for start in range(_start(first), _start(UPPER) + 1):
        season = _label(start)
        assert _covered(franchises, nba_team_id, season) == (season not in gap), (
            nba_team_id,
            season,
        )
    assert _by_team(franchises)[nba_team_id][0].first_season == first
    if gap:
        assert len(_by_team(franchises)[nba_team_id]) >= 2


# ------------------------------------------------------- known identities


@pytest.mark.parametrize(
    ("nba_team_id", "season", "conference", "division"),
    [
        (1610612738, "1985-86", "Eastern", "Atlantic"),  # Boston
        (1610612749, "1985-86", "Eastern", "Central"),  # Milwaukee
        (1610612745, "1985-86", "Western", "Midwest"),  # Houston
        (1610612747, "1985-86", "Western", "Pacific"),  # LA Lakers
        (1610612748, "1988-89", "Western", "Midwest"),  # Miami's first season
        (1610612748, "1989-90", "Eastern", "Atlantic"),  # Miami
        (1610612763, "2003-04", "Western", "Midwest"),  # Memphis
        (1610612763, "2004-05", "Western", "Southwest"),  # Memphis
    ],
)
def test_known_conferences_and_divisions(franchises, nba_team_id, season, conference, division):
    era = _era(franchises, nba_team_id, season)

    assert (era.conference, era.division) == (conference, division)


@pytest.mark.parametrize(
    ("nba_team_id", "season", "name", "nickname"),
    [
        (1610612760, "1985-86", "Seattle SuperSonics", "SuperSonics"),
        (1610612760, "2007-08", "Seattle SuperSonics", "SuperSonics"),
        (1610612760, "2008-09", "Oklahoma City Thunder", "Thunder"),
        (1610612751, "1990-91", "New Jersey Nets", "Nets"),
        (1610612751, "2011-12", "New Jersey Nets", "Nets"),
        (1610612751, "2012-13", "Brooklyn Nets", "Nets"),
        (1610612764, "1996-97", "Washington Bullets", "Bullets"),
        (1610612764, "1997-98", "Washington Wizards", "Wizards"),
        (1610612746, "1983-84", "San Diego Clippers", "Clippers"),
        (1610612746, "1984-85", "Los Angeles Clippers", "Clippers"),
        (1610612758, "1984-85", "Kansas City Kings", "Kings"),
        (1610612758, "1985-86", "Sacramento Kings", "Kings"),
        (1610612763, "1995-96", "Vancouver Grizzlies", "Grizzlies"),
        (1610612763, "2000-01", "Vancouver Grizzlies", "Grizzlies"),
        (1610612763, "2001-02", "Memphis Grizzlies", "Grizzlies"),
        (1610612766, "1988-89", "Charlotte Hornets", "Hornets"),
        (1610612766, "2001-02", "Charlotte Hornets", "Hornets"),
        (1610612766, "2004-05", "Charlotte Bobcats", "Bobcats"),
        (1610612766, "2013-14", "Charlotte Bobcats", "Bobcats"),
        (1610612766, "2014-15", "Charlotte Hornets", "Hornets"),
        (1610612740, "2002-03", "New Orleans Hornets", "Hornets"),
        (1610612740, "2004-05", "New Orleans Hornets", "Hornets"),
        (1610612740, "2005-06", "Oklahoma City Hornets", "Hornets"),
        (1610612740, "2006-07", "Oklahoma City Hornets", "Hornets"),
        (1610612740, "2007-08", "New Orleans Hornets", "Hornets"),
        (1610612740, "2012-13", "New Orleans Hornets", "Hornets"),
        (1610612740, "2013-14", "New Orleans Pelicans", "Pelicans"),
    ],
)
def test_known_names_and_nicknames(franchises, nba_team_id, season, name, nickname):
    era = _era(franchises, nba_team_id, season)

    assert (era.name, era.nickname) == (name, nickname)


def test_the_abbreviations_of_the_renamed_franchises(franchises):
    assert _era(franchises, 1610612760, "1985-86").abbreviation == "SEA"
    assert _era(franchises, 1610612760, "2008-09").abbreviation == "OKC"
    assert _era(franchises, 1610612751, "2011-12").abbreviation == "NJN"
    assert _era(franchises, 1610612751, "2012-13").abbreviation == "BKN"
    assert _era(franchises, 1610612766, "2004-05").abbreviation == "CHA"


def test_charlotte_has_no_era_for_the_two_seasons_it_had_no_team(franchises):
    for season in CHARLOTTE_GAP:
        assert not _covered(franchises, CHARLOTTE, season)
    assert _covered(franchises, CHARLOTTE, "2001-02")
    assert _covered(franchises, CHARLOTTE, "2004-05")

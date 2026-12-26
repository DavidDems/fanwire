"""FRONTEND-071 (UI review F7): the four records whose titles repeated on Top
records name their subject. Spec: .ai/tasks/FRONTEND-071/.

Pinned through GET /events/records:

- `player-points-game` is "Most points by a player in a game",
  `team-most-points-game` "Most points by a team in a game",
  `team-championships` "Most titles, franchise" and `player-championships`
  "Most titles, player".
- The sixteen featured records' titles are all different.
- Records search still finds the renamed records. The search runs in the SPA
  (`recordSearch.ts` `matchesTerms`): a term matches a record when it is a
  case-insensitive substring of its title, category, group, unit or one of its
  keywords. `_matches` restates that rule over the catalog the API serves, so
  "championships" still finds both title records and "points" both
  points-in-a-game records.
"""

from __future__ import annotations

import pytest

from app.db import make_session_factory
from tests.clear_tables import clear_tables
from tests.events.players_support import make_client, make_players_engine
from tests.events.records_library import FEATURED

TITLES = {
    "player-points-game": "Most points by a player in a game",
    "team-most-points-game": "Most points by a team in a game",
    "team-championships": "Most titles, franchise",
    "player-championships": "Most titles, player",
}


@pytest.fixture()
def engine(postgres_url):
    engine = make_players_engine(postgres_url)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def catalog(engine) -> list[dict]:
    client = make_client(make_session_factory(engine))
    response = client.get("/events/records")
    assert response.status_code == 200, response.text
    records = response.json()["records"]
    assert records
    return records


def _by_id(records: list[dict]) -> dict[str, dict]:
    return {record["id"]: record for record in records}


def _matches(record: dict, term: str) -> bool:
    fields = [
        record["title"],
        record["category"],
        record["group"],
        record["unit"],
        *record["keywords"],
    ]
    return any(term.lower() in field.lower() for field in fields)


@pytest.mark.parametrize(("record_id", "title"), sorted(TITLES.items()))
def test_the_record_title_names_its_subject(catalog, record_id, title):
    assert _by_id(catalog)[record_id]["title"] == title


def test_the_sixteen_featured_titles_are_all_different(catalog):
    records = _by_id(catalog)
    titles = [records[record_id]["title"] for record_id in FEATURED]

    assert len(titles) == 16
    assert len(set(titles)) == len(titles), sorted(titles)


@pytest.mark.parametrize(
    ("term", "record_ids"),
    [
        ("championships", ("team-championships", "player-championships")),
        ("points", ("player-points-game", "team-most-points-game")),
    ],
)
def test_search_still_finds_the_renamed_records(catalog, term, record_ids):
    records = _by_id(catalog)

    for record_id in record_ids:
        assert _matches(records[record_id], term), (term, record_id)

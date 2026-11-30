"""PREDICTIONS-005: the reads run a fixed number of statements.

Counted with SQLAlchemy's before_cursor_execute on the app's engine, for the
whole request (tests/predictions/conftest.py, reads_api.count). GET
/predictions/games issues the same number for a 1-game and a 30-game
window, as a guest and signed in; signed in may add exactly the one
my-picks statement. GET /predictions/leaderboards issues the same number
for 3 qualifying users and for 60.

Each window holds games in every state with predictions, picks and a
community split, so an equal count cannot come from a part left out.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from tests.predictions import db_clock, support

SEASON = "2026-27"
FIRST_GAME = 22600901
# Game n (0..29) is on 2027-01-(n+1) at 19:30 US Eastern.
CLOCK = datetime(2027, 1, 16, 12, 0, tzinfo=UTC)


def _season_of_games(world) -> tuple:
    """30 games, one a day: 3 final, then void, locked (2027-01-12 to -15)
    and open at CLOCK, each with a featured prediction and two picks, one the viewer's."""
    engine = world.engine
    viewer = support.add_member(engine, "viewer")
    fan = support.add_member(engine, "fan")
    gone = support.add_member(engine, "gone", deactivated=True)
    for n in range(30):
        game = FIRST_GAME + n
        starts = datetime(2027, 1, n + 1, 19, 30)
        support.add_scheduled(engine, game, starts, home=world.home, away=world.away)
        if n < 3:
            support.add_result(
                engine,
                game,
                starts,
                home=world.home,
                away=world.away,
                home_score=100,
                away_score=90,
            )
        support.add_prediction(
            engine,
            model_id=world.model_id,
            nba_game_id=game,
            home=world.home,
            away=world.away,
            tipoff_at=starts.replace(tzinfo=UTC) + timedelta(hours=5),
            home_win_prob="0.4000",
        )
        for user, side in ((viewer, "home"), (fan, "away"), (gone, "home")):
            support.add_pick(
                engine,
                user_id=user.id,
                nba_game_id=game,
                team_id=world.home if side == "home" else world.away,
                side=side,
                updated_at=datetime(2026, 12, 20, tzinfo=UTC),
            )
    db_clock.set_clock(engine, CLOCK)
    return viewer


def test_games_issue_the_same_statements_for_1_and_30_games(reads_world, reads_api):
    viewer = _season_of_games(reads_world)
    one = f"/predictions/games?season={SEASON}&date_from=2027-01-14&date_to=2027-01-14"
    thirty = f"/predictions/games?season={SEASON}"

    guest_one, guest_one_count = reads_api.count(one, as_=None)
    guest_thirty, guest_thirty_count = reads_api.count(thirty, as_=None)
    signed_one, signed_one_count = reads_api.count(one, as_=viewer)
    signed_thirty, signed_thirty_count = reads_api.count(thirty, as_=viewer)

    for response in (guest_one, guest_thirty, signed_one, signed_thirty):
        assert response.status_code == 200, response.text
    assert len(guest_one.json()["games"]) == len(signed_one.json()["games"]) == 1
    assert len(guest_thirty.json()["games"]) == len(signed_thirty.json()["games"]) == 30

    # Every part is filled in, so the counts cover it.
    (locked,) = signed_one.json()["games"]
    assert locked["state"] == "locked"
    assert locked["our_prediction"] is not None
    assert locked["my_pick"] is not None
    assert locked["community"] == {"home_share": 0.5, "away_share": 0.5, "picks": 2}
    states = {g["state"] for g in signed_thirty.json()["games"]}
    assert states == {"settled", "void", "locked", "open"}

    assert guest_one_count == guest_thirty_count
    assert signed_one_count == signed_thirty_count
    assert signed_one_count - guest_one_count in (0, 1)


def test_one_game_issues_the_same_statements_as_a_guest_or_signed_in_plus_one(
    reads_world, reads_api
):
    viewer = _season_of_games(reads_world)
    url = f"/predictions/games/{FIRST_GAME + 13}"
    guest, guest_count = reads_api.count(url, as_=None)
    signed, signed_count = reads_api.count(url, as_=viewer)
    assert guest.status_code == signed.status_code == 200
    assert signed.json()["my_pick"] is not None
    assert signed_count - guest_count in (0, 1)


def _qualifiers(world, n: int, *, prefix: str) -> list[int]:
    ids = []
    for i in range(n):
        user = support.add_member(world.engine, f"{prefix}{i:02d}")
        support.add_record(
            world.engine, user_id=user.id, team_id=world.home, won=1 + i % 7, lost=14 - i % 7
        )
        ids.append(user.id)
    return ids


def _board_counts(api, viewer) -> dict[str, int]:
    counts = {}
    for name, query, as_ in (
        ("guest", "board=points&period=month&key=2027-01", None),
        ("signed_in", "board=points&period=month&key=2027-01", viewer),
        ("season", "board=points&period=season&key=2026-27", viewer),
        ("following", "board=points&period=month&key=2027-01&scope=following", viewer),
    ):
        response, count = api.count(f"/predictions/leaderboards?{query}", as_=as_)
        assert response.status_code == 200, response.text
        counts[name] = count
    return counts


def test_boards_issue_the_same_statements_for_3_and_60_users(reads_world, reads_api):
    engine = reads_world.engine
    # The viewer is below the minimum in both, so `me` costs the same.
    viewer = support.add_member(engine, "viewer")
    support.add_record(engine, user_id=viewer.id, team_id=reads_world.home, won=2, lost=1)

    few = _qualifiers(reads_world, 3, prefix="few")
    support.follow(engine, viewer.id, *few)
    small = _board_counts(reads_api, viewer)
    body = reads_api.get(
        "/predictions/leaderboards?board=points&period=month&key=2027-01", as_=viewer
    ).json()
    assert len(body["entries"]) == 3
    assert body["me"]["rank"] is None

    many = _qualifiers(reads_world, 57, prefix="many")
    support.follow(engine, viewer.id, *many)
    large = _board_counts(reads_api, viewer)
    body = reads_api.get(
        "/predictions/leaderboards?board=points&period=month&key=2027-01", as_=viewer
    ).json()
    assert len(body["entries"]) == 50
    assert body["next_before_rank"] is not None
    assert body["me"]["rank"] is None

    assert large == small

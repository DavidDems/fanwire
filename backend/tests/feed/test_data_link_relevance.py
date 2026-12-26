"""POSTS-006, as ADR 0056 (FEED-004) reshapes it: preferred-team relevance
counts a post's attachment. A post is linked to the viewer's preferred team
when its linked_game_id -- or, for a player_game link, the stored
linked_line_game_id -- is a game of that team, as a legacy EventMention of
one is. A player_career link never counts (a career isn't a fact about one
team), nor does a link to another team's game.

Relevance used to filter GET /feed; since ADR 0056 it only boosts a post's
weight (app.posts.service.query_feed_lane's `team_linked`, fed
app.events.service.game_ids_for_team), and the feed shows every post, each
once. The boost's effect on the order is tests/posts/test_feed_pool.py's
statistical test and tests/feed/test_home_sequence.py's route-level one.

Linked posts are created through PublishPostFacade, so the line's game is
stored the way POST /posts stores it.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.db import make_session_factory
from app.events.service import game_ids_for_team
from app.posts.models import EventMention, Post
from app.users.models import Follow
from tests.clear_tables import clear_tables
from tests.events.players_support import (
    add_game,
    add_line,
    add_player,
    add_team,
    make_players_engine,
)
from tests.feed.data_link_support import (
    game_final,
    make_user,
    player_career,
    player_game,
    publish,
    read_client,
)


@pytest.fixture()
def engine(postgres_url):
    engine = make_players_engine(postgres_url)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return make_session_factory(engine)


def _legacy_mention(session, author_id: int, game_id: int, **fields) -> int:
    post = Post(author_id=author_id, text="old mention", **fields)
    session.add(post)
    session.flush()
    session.add(EventMention(post_id=post.id, game_id=game_id, raw_token=f"#GameId{game_id}"))
    session.commit()
    return post.id


@pytest.fixture()
def seeded(session_factory):
    """BOS is the viewer's team. BOS plays LAL; NYK plays MIA. The authors
    are strangers to the viewer except `friend`."""
    with session_factory() as session:
        bos, lal = add_team(session, "BOS"), add_team(session, "LAL")
        nyk, mia = add_team(session, "NYK"), add_team(session, "MIA")
        team_game = add_game(session, home=bos, away=lal, when=date(2024, 1, 10), season="2023-24")
        away_team_game = add_game(
            session, home=lal, away=bos, when=date(2024, 1, 20), season="2023-24"
        )
        other_game = add_game(session, home=nyk, away=mia, when=date(2024, 1, 11), season="2023-24")
        bos_player = add_player(session, "Bos", "Player")
        lal_player = add_player(session, "Lal", "Player")
        nyk_player = add_player(session, "Nyk", "Player")
        bos_line = add_line(session, game=team_game, team=bos, player=bos_player, points=20)
        # The opponent's line in a BOS game: the game is BOS's, so it counts.
        lal_line = add_line(session, game=away_team_game, team=lal, player=lal_player, points=15)
        nyk_line = add_line(session, game=other_game, team=nyk, player=nyk_player, points=10)
        session.commit()

        viewer = make_user(session, "rel_viewer", preferred_team_id=bos.id)
        stranger = make_user(session, "rel_stranger")
        friend = make_user(session, "rel_friend")
        session.add(Follow(follower_user_id=viewer.id, followed_user_id=friend.id))
        session.commit()

        included = {
            "game_final_of_team": publish(
                session, stranger.id, text="final", link=game_final(team_game.id)
            ),
            "game_final_of_team_away": publish(
                session, stranger.id, text="final away", link=game_final(away_team_game.id)
            ),
            "line_in_team_game": publish(
                session, stranger.id, text="line", link=player_game(bos_line.id)
            ),
            "opponent_line_in_team_game": publish(
                session, stranger.id, text="opp line", link=player_game(lal_line.id)
            ),
            "quote_with_line_in_team_game": publish(
                session,
                stranger.id,
                text="quote",
                is_repost=True,
                original_post_id=publish(session, stranger.id, text="unrelated original"),
                link=player_game(bos_line.id),
            ),
            "legacy_mention": _legacy_mention(session, stranger.id, team_game.id),
            # Followed and relevant: still once.
            "friend_game_final_of_team": publish(
                session, friend.id, text="friend final", link=game_final(team_game.id)
            ),
        }
        excluded = {
            "career_of_team_player": publish(
                session, stranger.id, text="career", link=player_career(bos_player.id)
            ),
            "game_final_of_other_team": publish(
                session, stranger.id, text="other final", link=game_final(other_game.id)
            ),
            "line_in_other_game": publish(
                session, stranger.id, text="other line", link=player_game(nyk_line.id)
            ),
            "legacy_mention_of_other_game": _legacy_mention(session, stranger.id, other_game.id),
            "no_link": publish(session, stranger.id, text="nothing"),
        }
        session.refresh(viewer)
        session.expunge(viewer)
    return viewer, included, excluded


def _feed_ids(session_factory, viewer) -> list[int]:
    client = read_client(session_factory, viewer)
    response = client.get("/feed", params={"limit": 50})
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def _team_linked(session_factory, viewer) -> dict[int, bool]:
    """Each pool post's `team_linked` under the viewer's preferred team."""
    from app.feed.weights import FEED_WEIGHTS
    from app.posts.service import query_feed_lane

    with session_factory() as session:
        candidates = query_feed_lane(
            session,
            seed=1,
            author_ids=None,
            exclude_author_ids=None,
            boosted_game_ids=game_ids_for_team(session, viewer.preferred_team_id),
            weights=FEED_WEIGHTS,
            now=datetime.now(UTC),
            after=None,
            limit=100,
        )
    return {c.post.id: c.team_linked for c in candidates}


@pytest.mark.parametrize(
    "name",
    [
        "game_final_of_team",
        "game_final_of_team_away",
        "line_in_team_game",
        "opponent_line_in_team_game",
        "quote_with_line_in_team_game",
        "legacy_mention",
        "friend_game_final_of_team",
    ],
)
def test_a_link_to_a_game_of_the_preferred_team_is_team_linked(session_factory, seeded, name):
    viewer, included, _ = seeded

    assert _team_linked(session_factory, viewer)[included[name]] is True


@pytest.mark.parametrize(
    "name",
    [
        "career_of_team_player",
        "game_final_of_other_team",
        "line_in_other_game",
        "legacy_mention_of_other_game",
        "no_link",
    ],
)
def test_careers_and_other_teams_games_are_not_team_linked(session_factory, seeded, name):
    viewer, _, excluded = seeded

    assert _team_linked(session_factory, viewer)[excluded[name]] is False


def test_the_preferred_team_feed_shows_every_post_each_once(session_factory, seeded):
    """The preferred team no longer filters: unrelated posts are in too."""
    viewer, included, excluded = seeded

    ids = _feed_ids(session_factory, viewer)

    assert len(ids) == len(set(ids))
    # The two originals behind the quote are in the pool as well.
    assert set(included.values()) | set(excluded.values()) <= set(ids)


def test_a_post_with_both_a_link_and_a_legacy_mention_of_the_team_appears_once(
    session_factory, seeded
):
    """Not a shape POST /posts makes, but rows written directly can hold
    both: the OR of the conditions must not multiply the post."""
    viewer, included, _ = seeded
    post_id = included["game_final_of_team"]
    with session_factory() as session:
        game_id = session.get(Post, post_id).linked_game_id
        session.add(EventMention(post_id=post_id, game_id=game_id, raw_token=f"#GameId{game_id}"))
        session.commit()

    ids = _feed_ids(session_factory, viewer)

    assert ids.count(post_id) == 1
    assert _team_linked(session_factory, viewer)[post_id] is True

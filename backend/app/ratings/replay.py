"""The replay: games in (date, nba_game_id) order through the formula.

`Replayer` is the live state (the evaluator forecasts a game from it before
stepping the game); `replay` is a Replayer run to the end. Deterministic: the
same games and params give the same `RatingRun`, value for value.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.events.service import RatingGame
from app.ratings import computation as c
from app.ratings.forecast import lineup_probability, projected_lineup
from app.ratings.params import DEFAULT_PARAMS, RatingParams
from app.ratings.run import PlayerPoint, RatingRun, SeasonRating, TeamPoint

FIRST_SEASON_START = 1500.0

__all__ = ["RatingRun", "Replayer", "replay"]


class Replayer:
    def __init__(self, params: RatingParams = DEFAULT_PARAMS, *, detail: bool = True) -> None:
        """`detail=False` keeps only each player's last point and no lineups:
        enough for the stored ratings, a third of the memory, no forecasts."""
        self.params = params
        self.detail = detail
        self.run = RatingRun()
        self._ratings: dict[int, float] = {}
        self._seen: dict[int, int] = {}
        self._last_season: dict[int, str] = {}
        self._season: str | None = None
        self._first_season: str | None = None
        self._season_seconds: dict[int, int] = {}
        self._league = c.LeagueRates()
        self._previous_league = c.LeagueRates()
        self._target_spread: float | None = None

    # -- state ---------------------------------------------------------------

    def _enter_season(self, season: str) -> None:
        """Apply the boundary into `season` once, when its first game arrives."""
        if self._season is None:
            self._season = self._first_season = season
            return
        if season == self._season:
            return
        if self.params.spread_rescale and self._target_spread is None and self._season_seconds:
            self._target_spread = c.weighted_spread(self._ratings, self._season_seconds)
        self._ratings = c.season_boundary(
            self._ratings, self._season_seconds, self.params, self._target_spread
        )
        for player_id in self._season_seconds:
            self._last_season[player_id] = season
        self._season_seconds = {}
        if not self._league.empty:
            self._previous_league = self._league
        self._league = c.LeagueRates()
        self._season = season

    def _start_rating(self) -> float:
        return FIRST_SEASON_START if self._season == self._first_season else self.params.r0

    def _read(self, player_id: int, season: str) -> float:
        """A player's rating going into a game of `season`: his stored rating
        carried over if he skipped the boundary, or the start rating."""
        rating = self._ratings.get(player_id)
        if rating is None:
            return self._start_rating()
        if self._last_season.get(player_id) != season:
            return c.carry_over(rating, self.params)
        return rating

    def rating_of(self, player_id: int, season: str) -> float:
        """The rating a player would carry into `season`, without changing the
        replay."""
        if self._season is None or season == self._season:
            return self._read(player_id, season)
        moved = c.season_boundary(
            self._ratings, self._season_seconds, self.params, self._target_spread
        )
        return moved.get(player_id, self._start_rating())

    # -- the replay ------------------------------------------------------------

    def step(self, game: RatingGame) -> None:
        self._enter_season(game.season)
        sides = c.split_game(game)
        if sides is None:
            return
        for line in game.lines:
            player_id = line.player_id
            self._ratings[player_id] = self._read(player_id, game.season)
            self._last_season[player_id] = game.season
            self._seen.setdefault(player_id, 0)
        source = self._league if not self._league.empty else self._previous_league
        baseline = source.weighted_baseline(self.params.weights)
        update = c.game_updates(game, self._ratings, self._seen, baseline, self.params, sides)
        for line in game.lines:
            self._ratings[line.player_id] += update.changes[line.player_id]
        self._record(game, update, sides)
        self._league.add_game(game, sides)

    def _record(self, game: RatingGame, update: c.GameUpdate, sides: c.Sides) -> None:
        run, params = self.run, self.params
        for team_id, lines in (
            (game.home_team_id, sides.home),
            (game.away_team_id, sides.away),
        ):
            team_seconds = sum(x.seconds for x in lines)
            weighted = 0.0
            for line in lines:
                player_id = line.player_id
                rating = self._ratings[player_id]
                weighted += rating * line.seconds
                self._seen[player_id] += line.seconds
                self._season_seconds[player_id] = (
                    self._season_seconds.get(player_id, 0) + line.seconds
                )
                seen = self._seen[player_id]
                points = run.players.setdefault(player_id, [])
                if not self.detail:
                    points.clear()
                points.append(
                    PlayerPoint(
                        game.nba_game_id,
                        game.season,
                        team_id,
                        line.seconds,
                        rating,
                        seen,
                        seen < params.provisional_seconds,
                        update.g[player_id],
                    )
                )
                key = (player_id, game.season)
                old = run.seasons.get(key)
                run.seasons[key] = SeasonRating(
                    end=rating,
                    peak=rating if old is None else max(old.peak, rating),
                    seconds=line.seconds if old is None else old.seconds + line.seconds,
                    team_id=team_id,
                    provisional=seen < params.provisional_seconds,
                )
            run.teams.setdefault(team_id, []).append(
                TeamPoint(game.nba_game_id, game.season, weighted / team_seconds)
            )
            if self.detail:
                run.lineups.setdefault(team_id, []).append(
                    (
                        game.date,
                        game.nba_game_id,
                        tuple((x.player_id, x.seconds) for x in lines),
                    )
                )

    def forecast(self, game: RatingGame) -> float | None:
        """P(home wins) from the projected lineups and the ratings now, or None
        when either team has no recent minutes. Never reads the game's score."""
        self._enter_season(game.season)
        home = projected_lineup(game.home_team_id, game, self.run, self.params)
        away = projected_lineup(game.away_team_id, game, self.run, self.params)
        if not home or not away:
            return None
        return lineup_probability(
            [(self._read(player_id, game.season), seconds) for player_id, seconds in home],
            [(self._read(player_id, game.season), seconds) for player_id, seconds in away],
            self.params,
            neutral=c.is_neutral(game),
        )


def replay(
    games: Iterable[RatingGame], params: RatingParams = DEFAULT_PARAMS, *, detail: bool = True
) -> RatingRun:
    """Every game in (date, nba_game_id) order, whatever the input order."""
    replayer = Replayer(params, detail=detail)
    for game in sorted(games, key=lambda g: (g.date, g.nba_game_id)):
        replayer.step(game)
    return replayer.run

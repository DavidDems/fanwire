"""Where does the Fanwire Rating's spread grow? (track 57 experiments, read-only)

Replays the stored box scores with the committed constants and prints, per
season: the spread right after the boundary (the rescale target), the spread
at the season's end, the seconds-weighted spread of single-game G, the share of
playing time by players under 500 minutes, and the lineup-level numbers that
could explain a faster within-season spread. Reads the database, writes only
to --out. Not part of the app.

    $env:DATABASE_URL='postgresql://...'; python scripts/ratings_diagnose.py --out C:\\data\\elo_fiting_out\\diag.md
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db import make_engine, make_session_factory  # noqa: E402
from app.dependencies import get_settings  # noqa: E402
from app.events.service import rating_games  # noqa: E402
from app.ratings import computation as c  # noqa: E402
from app.ratings.params import DEFAULT_PARAMS  # noqa: E402
from app.ratings.replay import Replayer  # noqa: E402


class Probe(Replayer):
    """A Replayer that records each season's spread at its end (before the boundary)."""

    def __init__(self, params):
        super().__init__(params)
        self.end_spread: dict[str, float] = {}
        self.start_spread: dict[str, float] = {}

    def _enter_season(self, season: str) -> None:
        previous = self._season
        if previous is not None and season != previous and self._season_seconds:
            self.end_spread[previous] = c.weighted_spread(self._ratings, self._season_seconds)
        super()._enter_season(season)
        if previous is not None and season != previous:
            players = self._season_seconds or {}
            if players:
                self.start_spread[season] = c.weighted_spread(self._ratings, players)

    def finish(self) -> None:
        if self._season and self._season_seconds:
            self.end_spread[self._season] = c.weighted_spread(self._ratings, self._season_seconds)


def _sd(values_weights) -> float:
    total = sum(w for _, w in values_weights)
    if not total:
        return 0.0
    mean = sum(v * w for v, w in values_weights) / total
    return math.sqrt(sum(w * (v - mean) ** 2 for v, w in values_weights) / total)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--from-season", default="1979-80")
    args = parser.parse_args(argv)
    engine = make_engine(get_settings().database_url)
    with make_session_factory(engine)() as session:
        games = rating_games(session, args.from_season)
        session.rollback()
    probe = Probe(DEFAULT_PARAMS)
    for game in sorted(games, key=lambda g: (g.date, g.nba_game_id)):
        probe.step(game)
    probe.finish()

    per_season: dict[str, list[tuple[float, int]]] = {}
    games_per_season: dict[str, int] = {}
    for points in probe.run.players.values():
        for p in points:
            per_season.setdefault(p.season, []).append((p.g, p.seconds))
    for game in games:
        games_per_season[game.season] = games_per_season.get(game.season, 0) + 1
    seconds_by_player: dict[str, dict[int, int]] = {}
    for (pid, season), sr in probe.run.seasons.items():
        seconds_by_player.setdefault(season, {})[pid] = sr.seconds

    lines = [
        "| Season | Games | Start spread | End spread | Growth | sd of one-game G | Time by players under 500 min | Players |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for season in sorted(per_season):
        start = probe.start_spread.get(season)
        end = probe.end_spread.get(season)
        secs = seconds_by_player[season]
        total = sum(secs.values())
        small = sum(s for s in secs.values() if s < 500 * 60) / total
        lines.append(
            f"| {season} | {games_per_season.get(season, 0)} | "
            f"{'' if start is None else f'{start:.1f}'} | {'' if end is None else f'{end:.1f}'} | "
            f"{'' if start is None or end is None else f'{end - start:+.1f}'} | "
            f"{_sd(per_season[season]):.1f} | {small:.1%} | {len(secs)} |"
        )
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

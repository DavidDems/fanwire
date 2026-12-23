"""The availability oracle (track 57): how much could an announced active list add?

The lineup forecast projects each team's minutes from its last N games, absences
counted as 0 (there is no injury feed). The oracle keeps only the players who
actually played the game being forecast, an upper bound on what a pre-game active
list could add (it cannot tell an injury from a coach's rest). Compared with the
ordinary projection on the report window, same constants, paired by game.

    python scripts/ratings_oracle.py --config NAME --results DIR --out FILE
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from collections.abc import Collection, Sequence
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def restrict_to_played(
    projection: Sequence[tuple[int, float]], played: Collection[int]
) -> list[tuple[int, float]]:
    """The projection cut to players who played; kept whole if that leaves none."""
    kept = [(pid, seconds) for pid, seconds in projection if pid in played]
    return kept or list(projection)


def main(argv=None) -> int:
    from app.db import make_engine, make_session_factory
    from app.dependencies import get_settings
    from app.events.service import rating_games
    from app.ratings import computation as c
    from app.ratings.evaluate import EloMov1Candidate, LineupCandidate, evaluate
    from app.ratings.forecast import lineup_probability, projected_lineup
    from app.ratings.params import DEFAULT_PARAMS
    from app.ratings.replay import Replayer
    from scripts.ratings_experiments import WINDOWS

    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    config = json.loads((args.results / f"{args.config}.json").read_text(encoding="utf-8"))
    params = dataclasses.replace(DEFAULT_PARAMS, **config["config"].get("set", {}))
    tuned = config["changed_from_committed"]
    fields = {k: v for k, v in tuned.items() if not k.startswith("weights.")}
    weights = {k.removeprefix("weights."): v for k, v in tuned.items() if k.startswith("weights.")}
    params = dataclasses.replace(params, weights={**params.weights, **weights}, **fields)

    class OracleReplayer(Replayer):
        def forecast(self, game):
            self._enter_season(game.season)
            played = {line.player_id for line in game.lines}
            home = restrict_to_played(
                projected_lineup(game.home_team_id, game, self.run, self.params), played
            )
            away = restrict_to_played(
                projected_lineup(game.away_team_id, game, self.run, self.params), played
            )
            if not home or not away:
                return None
            return lineup_probability(
                [(self._read(p, game.season), s) for p, s in home],
                [(self._read(p, game.season), s) for p, s in away],
                self.params,
                neutral=c.is_neutral(game),
            )

    class OracleCandidate:
        description = "availability oracle"

        def __init__(self, p):
            self.params = p

        def walk_forward(self, games):
            replayer = OracleReplayer(self.params)
            out = []
            for game in games:
                out.append(replayer.forecast(game))
                replayer.step(game)
            return out

    engine = make_engine(get_settings().database_url)
    with make_session_factory(engine)() as session:
        games = rating_games(session, "1979-80")
        session.rollback()
    normal = evaluate(LineupCandidate(params), games, WINDOWS, baseline=EloMov1Candidate())
    oracle = evaluate(OracleCandidate(params), games, WINDOWS, baseline=LineupCandidate(params))
    out = {
        "config": args.config,
        "normal_brier": normal.windows["report"].brier,
        "oracle_brier": oracle.windows["report"].brier,
        "oracle_vs_normal_delta_brier": oracle.comparison.delta_brier,
        "ci": [oracle.comparison.ci_low, oracle.comparison.ci_high],
        "seasons_better": [oracle.comparison.seasons_better, oracle.comparison.seasons],
        "normal_vs_elo_delta_brier": normal.comparison.delta_brier,
        "oracle_vs_elo_note": "oracle - normal delta added to normal-vs-elo delta",
        "games": oracle.windows["report"].n,
    }
    args.out.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

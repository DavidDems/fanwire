"""Every constant of the Fanwire Rating, as one frozen value.

`DEFAULT_PARAMS` holds the design's starting values so the computation and its
tests run; `FITTED` says whether they came from a fit. RATINGS-002 replaces
them with fitted ones (wiki/CodeContext/Modules/0x0A-ratings.md "Fitting").
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

# The box-score counts a performance score weighs, in `RatingLine`'s own names.
STAT_NAMES: tuple[str, ...] = (
    "fgm",
    "fga",
    "tpm",
    "tpa",
    "ftm",
    "fta",
    "oreb",
    "dreb",
    "ast",
    "stl",
    "blk",
    "tov",
    "pf",
    "pts",
)

# Starting weights, in points per 100 possessions per unit of rate. Hand
# chosen only to make the replay run; the fit replaces every one of them.
_STARTING_WEIGHTS: Mapping[str, float] = MappingProxyType(
    {
        "fgm": 0.0,
        "fga": -0.2,
        "tpm": 0.1,
        "tpa": 0.0,
        "ftm": 0.0,
        "fta": -0.1,
        "oreb": 0.4,
        "dreb": 0.25,
        "ast": 0.4,
        "stl": 0.6,
        "blk": 0.3,
        "tov": -0.6,
        "pf": -0.1,
        "pts": 0.25,
    }
)


@dataclass(frozen=True)
class RatingParams:
    """`weights` maps a stat name to its weight (a stat left out weighs 0).
    `k` is the Elo K, on a margin measured in Elo (a 10-point margin is 286), so a team of equal players moves K x 0.2 x the margin surprise; `home_edge` the home side's Elo edge;
    `r0` the rating of a player first seen after the first replayed season;
    `carryover` the share of its distance from 1500 a rating keeps between
    seasons; `uncertainty_b` and `uncertainty_h` shape the multiplier
    `1 + b * h / (h + seconds seen)`; `provisional_seconds` is the seconds
    seen below which a rating is provisional; `margin_cap` caps the margin
    the team anchor uses (None for no cap); `spread_rescale` keeps each
    season's rating spread at the first boundary's; `projection_games` is N,
    the games a projected lineup averages."""

    weights: Mapping[str, float] = field(default_factory=lambda: _STARTING_WEIGHTS)
    k: float = 0.3
    home_edge: float = 100.0
    r0: float = 1450.0
    carryover: float = 0.75
    uncertainty_b: float = 1.0
    uncertainty_h: float = 20_000.0
    provisional_seconds: int = 36_000
    margin_cap: float | None = None
    spread_rescale: bool = False
    projection_games: int = 10


DEFAULT_PARAMS = RatingParams()

# True only when `DEFAULT_PARAMS` came from RATINGS-002's fit.
FITTED = False

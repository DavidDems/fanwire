"""How many points a correct pick is worth: the ScoringRule Strategy.

ADR 0038 item 2 fixes the value when the pick is saved, from the model's
probability for the picked side. A later rule is a new ScoringRule subclass
plus an ADR; callers use SCORING_RULE, the one instance in force.
"""

from __future__ import annotations

import abc
from decimal import ROUND_HALF_UP, Decimal

_BASE_POINTS = 10
_MAX_BONUS = 10
_EVEN = Decimal("0.5")


class ScoringRule(abc.ABC):
    """The points a correct pick earns, given the model's probability `p`
    for the picked side (None when the featured model has no prediction)."""

    @abc.abstractmethod
    def points_if_correct(self, p: Decimal | None) -> int: ...


class FlatPlusUpsetBonus(ScoringRule):
    """10 points, plus round(20 x (0.5 - p)) half up, capped at 10, for a
    pick the model thinks is the underdog (p < 0.5); 10 otherwise or with
    no prediction. Decimal only, so the rounding is exact."""

    def points_if_correct(self, p: Decimal | None) -> int:
        if p is None:
            return _BASE_POINTS
        if not isinstance(p, Decimal):
            raise TypeError("p must be a Decimal")
        if not Decimal(0) <= p <= Decimal(1):
            raise ValueError("p must be in [0, 1]")
        if p >= _EVEN:
            return _BASE_POINTS
        bonus = (20 * (_EVEN - p)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return _BASE_POINTS + min(_MAX_BONUS, int(bonus))


SCORING_RULE: ScoringRule = FlatPlusUpsetBonus()

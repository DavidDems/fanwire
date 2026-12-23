---
type: reference
---

# 0x0Ab — Ratings: fit results

**Agent-facing.** The v1 fit of the Fanwire Rating ([[0x0A-ratings]]), made on 2026-12-23 from the dataset downloaded 2026-12-21. Rerun it with `scripts/ratings_fit.py` (see 0x0A "How to rerun the fit"). A human has not approved it until the PR says so.

## Fitted constants

Fit window 1981-82…2014-15; validation 2015-16…2024-25; reported on 2025-26…2026-27. Plus-minus weight 0.0 (chosen on validation log loss: one weight offered). Objective on the fit seasons: log loss 0.58692, plus-minus error 0.7091, ridge 0.00083.

| Constant | Value |
|---|---|
| weight fgm | 0.0500 |
| weight fga | -0.1500 |
| weight tpm | 0.1000 |
| weight tpa | 0.0000 |
| weight ftm | 0.0500 |
| weight fta | -0.0500 |
| weight oreb | 0.4000 |
| weight dreb | 0.3000 |
| weight ast | 0.4500 |
| weight stl | 0.6000 |
| weight blk | 0.3000 |
| weight tov | -0.6000 |
| weight pf | -0.1500 |
| weight pts | 0.3500 |
| K | 0.2500 |
| home edge H | 85.00 |
| R0 | 1437.50 |
| carryover | 0.8500 |
| uncertainty b | 1.2500 |
| uncertainty h | 15000.0 |
| provisional seconds | 36000 (not fitted: it does not change a forecast) |
| margin cap | None |
| spread rescale | True |
| projection games N | 6 |
| anchor | 0.9 |
| deviation scale | 3 |
| reliability minutes | 0 |
| forecast temperature | 0.9 |

## Lineup forecast against elo-mov-1

`elo-mov-1` here is replayed over the same games from 1979-80 (research Finding 3: the start changes its Brier by under 0.00001), so this is a like-for-like comparison, not production's stored record.

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| Fanwire Rating lineup | 1742 | 0.2111 | 0.6102 | 0.6734 | -0.00582 | -0.01198 to -0.00386 | 2 of 2 |
| elo-mov-1 | 1742 | 0.2170 | 0.6260 | 0.6596 | | | |

Calibration of the lineup forecast on the report window:

| Favourite's p | Games | Forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 317 | 0.524 | 0.533 |
| 0.55–0.60 | 270 | 0.575 | 0.615 |
| 0.60–0.65 | 284 | 0.625 | 0.662 |
| 0.65–0.70 | 227 | 0.674 | 0.643 |
| 0.70–0.75 | 188 | 0.725 | 0.739 |
| 0.75–0.80 | 174 | 0.773 | 0.713 |
| 0.80–0.85 | 158 | 0.824 | 0.842 |
| 0.85–0.90 | 91 | 0.871 | 0.868 |
| 0.90–1.00 | 33 | 0.921 | 0.879 |

## Team-model terms

Each variant of the team Elo on the same games, against `elo-mov-1`, for `PREDICTIONS-013`:

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| margin rating | 1742 | 0.2406 | 0.7376 | 0.6504 | +0.02364 | +0.02275 to +0.02645 | 0 of 2 |
| back-to-back 30 | 1742 | 0.2168 | 0.6254 | 0.6636 | -0.00020 | -0.00086 to +0.00001 | 1 of 2 |
| rolling home edge | 1742 | 0.2115 | 0.6117 | 0.6745 | -0.00550 | -0.01027 to -0.00398 | 2 of 2 |
| all three | 1742 | 0.2389 | 0.7231 | 0.6487 | +0.02196 | +0.01875 to +0.02298 | 0 of 2 |

## Era check

The seconds-weighted spread of end-of-season ratings, in Elo, should not jump where plus-minus starts or at a rule change. Smallest 173.9 (1998-99), largest 250.0 (2025-26).
Plus-minus starts in 1996-97: 1995-96 208.7, 1996-97 198.1 (-10.6).

| Season | Spread (Elo) |
|---|---|
| 1979-80 | 175.1 |
| 1984-85 | 197.3 |
| 1989-90 | 220.4 |
| 1994-95 | 199.0 |
| 1999-00 | 190.7 |
| 2004-05 | 193.1 |
| 2009-10 | 195.8 |
| 2014-15 | 208.9 |
| 2019-20 | 232.6 |
| 2024-25 | 248.3 |
| 2026-27 | 198.7 |

Decade of each player's best season among the all-time top 100 peaks (from 1981-82):

| Decade | Players |
|---|---|
| 1980s | 14 |
| 1990s | 15 |
| 2000s | 18 |
| 2010s | 24 |
| 2020s | 29 |

The human's spot-check lists are in [[0x0Ac-ratings-spot-check]].

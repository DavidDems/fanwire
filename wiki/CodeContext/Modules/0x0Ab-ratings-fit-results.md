---
type: reference
---

# 0x0Ab — Ratings: fit results

**Agent-facing.** The v1 fit of the Fanwire Rating ([[0x0A-ratings]]), made on 2026-12-21 from the dataset downloaded 2026-12-04. Rerun it with `scripts/ratings_fit.py` (see 0x0A "How to rerun the fit"). A human has not approved it until the PR says so.

## Fitted constants

Fit window 1981-82…2004-05; validation 2000-01…2004-05; reported on 2005-06…2025-26. Plus-minus weight 0.0 (chosen on validation log loss: 0.0: 0.60657, 0.002: 0.60657, 0.01: 0.60662, 0.05: 0.60667). Objective on the fit seasons: log loss 0.57950, plus-minus error 0.5728, ridge 0.00063.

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
| home edge H | 100.00 |
| R0 | 1437.50 |
| carryover | 0.8500 |
| uncertainty b | 1.2500 |
| uncertainty h | 20000.0 |
| provisional seconds | 36000 (not fitted: it does not change a forecast) |
| margin cap | None |
| spread rescale | True |
| projection games N | 6 |

## Lineup forecast against elo-mov-1

`elo-mov-1` here is replayed over the same games from 1979-80 (research Finding 3: the start changes its Brier by under 0.00001), so this is a like-for-like comparison, not production's stored record.

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| Fanwire Rating lineup | 27068 | 0.2118 | 0.6116 | 0.6634 | -0.00155 | -0.00192 to -0.00119 | 19 of 21 |
| elo-mov-1 | 27068 | 0.2134 | 0.6152 | 0.6606 | | | |

Calibration of the lineup forecast on the report window:

| Favourite's p | Games | Forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3851 | 0.525 | 0.519 |
| 0.55–0.60 | 3957 | 0.575 | 0.557 |
| 0.60–0.65 | 3984 | 0.625 | 0.608 |
| 0.65–0.70 | 3874 | 0.675 | 0.651 |
| 0.70–0.75 | 3392 | 0.725 | 0.704 |
| 0.75–0.80 | 2963 | 0.774 | 0.752 |
| 0.80–0.85 | 2453 | 0.824 | 0.789 |
| 0.85–0.90 | 1753 | 0.873 | 0.855 |
| 0.90–1.00 | 841 | 0.922 | 0.900 |

## Team-model terms

Each variant of the team Elo on the same games, against `elo-mov-1`, for `PREDICTIONS-013`:

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| margin rating | 27068 | 0.2452 | 0.7190 | 0.6239 | +0.03178 | +0.02935 to +0.03433 | 0 of 21 |
| back-to-back 30 | 27068 | 0.2130 | 0.6143 | 0.6627 | -0.00037 | -0.00060 to -0.00014 | 15 of 21 |
| rolling home edge | 27068 | 0.2116 | 0.6109 | 0.6631 | -0.00176 | -0.00267 to -0.00097 | 19 of 21 |
| all three | 27068 | 0.2444 | 0.7142 | 0.6231 | +0.03106 | +0.02884 to +0.03346 | 0 of 21 |

## Era check

The seconds-weighted spread of end-of-season ratings, in Elo, should not jump where plus-minus starts or at a rule change. Smallest 111.2 (1983-84), largest 186.5 (2025-26).
Plus-minus starts in 1996-97: 1995-96 155.6, 1996-97 150.2 (-5.3).

| Season | Spread (Elo) |
|---|---|
| 1979-80 | 125.7 |
| 1984-85 | 130.2 |
| 1989-90 | 146.9 |
| 1994-95 | 138.3 |
| 1999-00 | 134.5 |
| 2004-05 | 129.3 |
| 2009-10 | 138.5 |
| 2014-15 | 144.7 |
| 2019-20 | 140.1 |
| 2024-25 | 174.7 |
| 2026-27 | 128.2 |

Decade of each player's best season among the all-time top 100 peaks (from 1981-82):

| Decade | Players |
|---|---|
| 1980s | 11 |
| 1990s | 16 |
| 2000s | 18 |
| 2010s | 18 |
| 2020s | 37 |

The human's spot-check lists are in [[0x0Ac-ratings-spot-check]].

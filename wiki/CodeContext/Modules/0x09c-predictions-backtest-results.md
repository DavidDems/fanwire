---
type: reference
---

# 0x09c — Predictions: the backtest results and the model's sources

**Agent-facing.** Current-state only. Part of [[0x09-predictions]]. What `elo-mov-1` measured, and where its parameters come from. The model, the metrics code and the live run are [[0x09b-predictions-model]]. The rules: [[wiki/GeneralContext/Decisions/0039-our-prediction-disclosure-and-immutability|ADR 0039]] and [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] items 8–11.

## Production's stored row (2026-12-04 01:15 UTC)

The batch's first run stored `elo-mov-1`'s `prediction_backtests` row over the production history; `GET /predictions/model` serves it. 2005-06…2025-26, 27,061 games: **accuracy 0.6605, Brier 0.2134, log loss 0.6152**. The row holds only the overall scores and calibration; the breakdowns are in "The full local load" below.

| Favourite's p | n | Mean forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3,840 | 0.525 | 0.521 |
| 0.55–0.60 | 3,807 | 0.575 | 0.556 |
| 0.60–0.65 | 3,895 | 0.625 | 0.602 |
| 0.65–0.70 | 3,845 | 0.675 | 0.643 |
| 0.70–0.75 | 3,436 | 0.724 | 0.685 |
| 0.75–0.80 | 2,995 | 0.775 | 0.753 |
| 0.80–0.85 | 2,476 | 0.824 | 0.782 |
| 0.85–0.90 | 1,853 | 0.873 | 0.846 |
| 0.90–1.00 | 914 | 0.923 | 0.903 |

**Weakness: overconfident.** The favourite wins less often than forecast in every bin, by 0.4 to 4.2 points, largest at 0.65–0.75 (3.1, 3.9) and 0.80–0.85 (4.2). Published as measured; per [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] item 11 it is a backlog row, not a change to `elo-mov-1`.

## The full local load (2026-12-04)

`scripts/predictions_backtest.py --model elo-mov-1` ([[0x09b-predictions-model]] "Metrics and the backtest") against a throwaway Postgres on port 5433: `alembic upgrade head`, the Kaggle dataset (Eoin Moore, downloaded 2026-12-04) loaded from 2003-04 by `scripts/load_nba_history.py` in 84 s, then `d7f3b9e1a5c2` re-run (`alembic downgrade c4e8a2f6d0b3`, `alembic upgrade head`) so the two finals Kaggle stores as ties (20400090, 21000028) read 105–102 and 90–91; no other tie. That migration corrects only rows already stored, so any fresh load needs the re-run before a replay, and a reload of 2004-05 or 2010-11 into production reports both as `GameConflict`s. 2024-25's `LeagueSchedule24_25.csv` was left out of the data directory, because the loader refuses its old header ([[0x02b-events-loading]] "The schedule"); played seasons need no schedule file. 29,978 games replayed, 1.2 s.

**Overall**, 27,068 games: **accuracy 0.6606, Brier 0.2134** (coin flip 0.25, home-win baseline 0.2433), **log loss 0.6152, margin MAE 10.06** points.

**Against production's row:** 7 more games, accuracy +0.0001, Brier and log loss equal. Production's past seasons come from its one full load of an earlier copy of the dataset (29,646 games); its daily refresh loads only the current season ([[0x02b-events-loading]] "The daily refresh"). At least 2 of the 7 are 22400627 and 22400988, 2024-25 games that earlier copy held as 0–0 and the loader skipped; the dataset now has their scores. The other 5 are not identified (that would need a read of production, which this report does not make). The calibration bins differ by at most 5 games.

| Game type | Games | Accuracy | Brier | Home-win baseline | Log loss | Margin MAE |
|---|---|---|---|---|---|---|
| regular | 25,268 | 0.6613 | 0.2129 | 0.2437 | 0.6141 | 10.01 |
| playoffs | 1,760 | 0.6517 | 0.2201 | 0.2356 | 0.6307 | 10.85 |
| play-in | 37 | 0.6486 | 0.2204 | 0.2191 | 0.6323 | 10.94 |
| cup-final | 3 | 0.6667 | 0.3077 | 0.2222 | 0.8299 | 14.66 |

| Season | Games | Accuracy | Brier | Log loss | Margin MAE |
|---|---|---|---|---|---|
| 2005-06 | 1,319 | 0.660 | 0.2157 | 0.6207 | 9.18 |
| 2006-07 | 1,309 | 0.645 | 0.2194 | 0.6296 | 9.48 |
| 2007-08 | 1,316 | 0.687 | 0.2013 | 0.5868 | 9.70 |
| 2008-09 | 1,315 | 0.690 | 0.1972 | 0.5767 | 9.29 |
| 2009-10 | 1,312 | 0.693 | 0.2017 | 0.5886 | 9.59 |
| 2010-11 | 1,311 | 0.683 | 0.2020 | 0.5892 | 8.92 |
| 2011-12 | 1,074 | 0.670 | 0.2083 | 0.6042 | 9.45 |
| 2012-13 | 1,314 | 0.674 | 0.2035 | 0.5918 | 9.39 |
| 2013-14 | 1,319 | 0.651 | 0.2127 | 0.6127 | 9.46 |
| 2014-15 | 1,311 | 0.666 | 0.2085 | 0.6033 | 9.62 |
| 2015-16 | 1,316 | 0.695 | 0.1996 | 0.5833 | 9.51 |
| 2016-17 | 1,309 | 0.648 | 0.2192 | 0.6280 | 10.07 |
| 2017-18 | 1,312 | 0.666 | 0.2149 | 0.6197 | 9.98 |
| 2018-19 | 1,312 | 0.652 | 0.2149 | 0.6186 | 10.31 |
| 2019-20 | 1,143 | 0.642 | 0.2252 | 0.6421 | 10.32 |
| 2020-21 | 1,171 | 0.608 | 0.2336 | 0.6603 | 11.39 |
| 2021-22 | 1,323 | 0.642 | 0.2272 | 0.6493 | 11.29 |
| 2022-23 | 1,320 | 0.631 | 0.2307 | 0.6557 | 10.27 |
| 2023-24 | 1,319 | 0.641 | 0.2182 | 0.6251 | 11.24 |
| 2024-25 | 1,321 | 0.647 | 0.2186 | 0.6271 | 11.28 |
| 2025-26 | 1,322 | 0.675 | 0.2109 | 0.6122 | 11.61 |

| Favourite's p | n | Mean forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3,840 | 0.5247 | 0.5214 |
| 0.55–0.60 | 3,812 | 0.5753 | 0.5569 |
| 0.60–0.65 | 3,893 | 0.6250 | 0.6018 |
| 0.65–0.70 | 3,848 | 0.6745 | 0.6435 |
| 0.70–0.75 | 3,437 | 0.7245 | 0.6855 |
| 0.75–0.80 | 2,993 | 0.7745 | 0.7524 |
| 0.80–0.85 | 2,476 | 0.8239 | 0.7823 |
| 0.85–0.90 | 1,854 | 0.8734 | 0.8463 |
| 0.90–1.00 | 915 | 0.9226 | 0.9005 |

**Weaknesses found**, each a backlog row per ADR 0040 item 11, none a change to `elo-mov-1`:

- **The playoffs:** Brier 0.2201 against the regular season's 0.2129, and only 0.0155 under its home-win baseline (regular: 0.0308).
- **Seasons since 2019-20:** the home team won 0.545–0.581 of games (0.576–0.613 before), while `H` stays 100; 2020-21 is the worst season (accuracy 0.608, Brier 0.2336), 2022-23 the next.
- **The margin:** MAE rises from 8.9–9.7 (2005-06…2015-16) to 10.0–11.6 after.

The play-in (37) and Cup final (3) are too few games to judge.

## Sources and wording

**538's method.** The parameters are FiveThirtyEight's published NBA Elo method, Nate Silver and Reuben Fischer-Baum, "How We Calculate NBA Elo Ratings" (2015). The site is gone; the human pasted the archived article on 2026-11-19, without its footnotes. It gives K 20 ("the optimal K for the NBA"); home court 100 Elo points, "about 3.5 NBA points" (hence `MARGIN_DIVISOR`); three-quarters carryover toward 1505; 1300 for a franchise's inaugural season; regular-season and playoff games alike, with no playoff parameter; zero-sum updates; and ratings kept through relocations and renames. The franchise id carries the rating (Seattle→Oklahoma City 2008, New Jersey→Brooklyn 2012); 538 links the 1988–2002 Charlotte Hornets with today's Pelicans, so today's Charlotte is the 2004 expansion team, as nba.com's franchise ids have it.

**The margin formula** is in the article's footnotes, so it is taken from [DiPerna (2023)](https://luke-lite.github.io/blog/how-to-build-an-NBA-Elo-rating-system) and checked against 538's own game-by-game file, [`fivethirtyeight/data` `nba-elo`](https://github.com/fivethirtyeight/data/tree/master/nba-elo) (`nbaallelo.csv`: each team's `elo_i`, `elo_n`, the score and `forecast` per game), kept outside the repo. The check and its result are "The model" above.

**Not in `elo-mov-1`**, each a candidate for a later version: rest and back-to-backs (538's later model had fatigue, travel and altitude terms, values unverified); neutral sites other than the Cup final (Cup knockout games in Las Vegas, international games); a points model for totals. A candidate ships only as a new version, and only if a holdout backtest improves the Brier score ([[wiki/GeneralContext/Decisions/0039-our-prediction-disclosure-and-immutability|ADR 0039]]): a tuned version fits on 2005-06…2014-15 and reports only 2015-16…2025-26.

**Wording.** Every figure the record page and a forecast show comes from `GET /predictions/model` or `GET /predictions/games`, never typed in ([[0x08l-frontend-predictions]] "The record page"). `expected_margin` is stored and served with each forecast but never shown in v1 ([[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] item 10; `GameForecast.test.tsx` "never shows the expected margin").

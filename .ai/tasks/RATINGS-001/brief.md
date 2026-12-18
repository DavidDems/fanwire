# RATINGS-001: the Fanwire Rating's computation

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The Fanwire Rating is the site's own power rating for every player and team
since 1979-80 (ADR 0056). This unit is the formula and nothing else, written
the way `app/predictions/forecasting/elo.py` is: pure functions, every
constant named, tests on hand-worked numbers. RATINGS-002 fits the
constants, and RATINGS-003 stores and runs it.

## Design (settled here; the formula is fanwire-rating-design)

- **A module of its own.** `app/ratings/` owns the rating. `predictions/`
  will consume it (PREDICTIONS-014) through `app.ratings`' public functions,
  and `ratings` reads games only through `events.service.rating_games`.
- **No leakage.** Baselines come from games before the one rated, and the
  projected lineup from games before the one forecast. RATINGS-002's
  backtest depends on both.
- **Every constant is an input.** `DEFAULT_PARAMS` holds the design's
  starting values only so the tests and the replay run; RATINGS-002 replaces
  them with fitted ones, and `FITTED` says which.
- **Speed.** Python, no numpy (the Lambda image takes no new dependency).
  `elo-mov-1` replays 30,000 games in 0.2 s; this has about 20 lines a game.
  Keep per-line work to arithmetic on tuples or slots dataclasses.

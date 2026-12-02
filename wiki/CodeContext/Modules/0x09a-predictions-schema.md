---
type: reference
---

# 0x09a — Predictions: schema, the prediction freeze and account deletion

**Agent-facing.** Current-state only. Part of [[0x09-predictions]], which holds the package, the routes, picks and settlement.

## Schema (`PREDICTIONS-002`, migration `a619a53544cb`)

Six tables in `app/predictions/models.py`, every id a bigint `Identity(always=True)`. Foreign keys to `teams` and `users` are bare strings (`ForeignKey("teams.id")`), so the module imports no other module's models. `nba_game_id` is never a foreign key: `scheduled_games` rows are deleted when a season's file drops them.

| Table (class) | Columns | Constraints and indexes |
|---|---|---|
| `prediction_models` (`ModelVersion`; `PredictionModel` is the Strategy's name) | `key` text, `name` text, `description` text, `params` jsonb default `'{}'`, `code_ref` text, `status` text, `featured` bool default false, `created_at` | `uq_prediction_models_key`; `ck_prediction_models_status` (backtest, live, retired); partial unique `ux_prediction_models_featured` on `featured` WHERE `featured` |
| `prediction_backtests` (`Backtest`) | `model_id` → prediction_models, `first_season`, `last_season`, `games` int, `accuracy` numeric(5,4), `brier` numeric(5,4), `log_loss` numeric(6,4), `calibration` jsonb, `code_ref`, `ran_at` | `ix_prediction_backtests_model_id_ran_at` |
| `team_ratings` (`TeamRating`) | `model_id` → prediction_models, `team_id` → teams, `nba_game_id`, `game_date` date, `season`, `rating_before`, `rating_after` numeric(7,2) | `uq_team_ratings_model_team_game` (model, team, game) |
| `model_predictions` (`ModelPrediction`) | `model_id` → prediction_models, `nba_game_id`, `season`, `home_team_id`, `away_team_id` → teams, `tipoff_at` timestamptz, `home_win_prob` numeric(5,4), `expected_margin` numeric(5,1), `expected_total` numeric(5,1) null, `inputs` jsonb, `computed_at`, `status` default `open`, `home_won` bool null | `ck_model_predictions_home_win_prob` (0..1); `ck_model_predictions_status` (open, final, void); `ck_model_predictions_home_won` (open has none, final has one, void either); partial unique `ux_model_predictions_model_game_live` (model, game) WHERE `status <> 'void'`; `ix_model_predictions_nba_game_id_status` |
| `picks` (`Pick`) | `user_id` → users, `nba_game_id`, `season`, `game_date` date (US Eastern), `picked_side`, `picked_team_id` → teams, `model_prediction_id` → model_predictions null, `model_prob` numeric(5,4) null, `points_if_correct` smallint, `status` default `open`, `created_at`, `updated_at` (no `onupdate`), `settled_at` null | `ck_picks_picked_side` (home, away); `ck_picks_points_if_correct` (10..20); `ck_picks_status` (open, won, lost, void); `ck_picks_model_prob` (both null or both set); partial unique `ux_picks_user_game_live` WHERE `status <> 'void'`; `ix_picks_nba_game_id_status`; `ix_picks_user_id_season`; `ix_picks_user_id_updated_at` (the 300/h limiter); partial `ix_picks_season_game_date_settled` (season, game_date, user_id) WHERE won or lost (the boards) |
| `points_ledger` (`LedgerEntry`) | `user_id` → users, `pick_id` → picks, `delta` int, `kind`, `season`, `game_date` date, `created_at` | `ck_points_ledger_kind_sign` (`award` positive, `reversal` negative); `ix_points_ledger_season_game_date_user_id`; `ix_points_ledger_pick_id` |

Timestamps are timestamptz, default `now()`; the text columns are not null unless marked.

## Picks shared as posts (`POSTS-011`)

`posts.linked_pick_id` is an inbound FK to `picks.id`, **ON DELETE SET NULL**: deleting an account's picks leaves a shared post without its attachment rather than blocking the deletion. `posts/` and `feed/` call exactly two functions of `app.predictions.service`:

- `validate_pick_link(session, pick_id, author_id)` raises `PickNotFoundError`, `PickNotYoursError` or `PickVoidError` (all `PickLinkError`); one statement.
- `pick_previews(session, pick_ids)` returns a frozen `PickPreview` per existing pick (`pick_id`, `user_id`, `nba_game_id`, `season`, `game_date`, `picked_side`, `picked_team_id`, `home_team`, `away_team` as `events/`' `TeamRef` or None, `points_if_correct`, live `status`). One picks query plus `game_outcomes`' fixed count, the same for 1 id as for 20, and no `posts/` or `users/` table.

`app.predictions.service` imports nothing from `posts/` or `feed/`.

## The prediction freeze (ADR 0039 item 1)

`model_predictions_guard()` (plpgsql) runs as `trg_model_predictions_guard`, BEFORE UPDATE OR DELETE, for each row:

- `DELETE` always raises.
- An `UPDATE` with `OLD.tipoff_at > now()` passes untouched, so the batch's upsert (`ON CONFLICT (model_id, nba_game_id) WHERE status <> 'void' DO UPDATE`) refreshes a forecast until tip-off.
- From tip-off on, a change to any of `id`, `model_id`, `nba_game_id`, `season`, the teams, `tipoff_at`, `home_win_prob`, `expected_margin`, `expected_total`, `inputs` or `computed_at` raises. A no-op passes, and so do three transitions: open → final with `home_won` set, open → void with `home_won` null, final → void with `home_won` unchanged. Anything else raises.
- Every message starts `model_prediction_locked`.

`models.py` holds the SQL once (`GUARD_FUNCTION_SQL`, `GUARD_TRIGGER_SQL`) and attaches it to the table's `after_create`, so `create_all` builds the trigger too; the migration carries a frozen copy. The tests read a fixed database clock (`tests/predictions/db_clock.py`) and run every case against both a `create_all` and an Alembic schema.

## Account deletion (ADR 0046 item 4)

`app.predictions.service.remove_account_predictions(session, user_id)` deletes the account's `points_ledger` rows, then its picks, without committing. `app.account_deletion._cleanup` calls it after `remove_account_posts` and before `remove_account_user`. `model_predictions` are the model's, not the account's, and stay.

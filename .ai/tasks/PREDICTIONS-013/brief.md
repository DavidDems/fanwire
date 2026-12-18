# PREDICTIONS-013: elo-mov-2

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The Director's research measured −0.0009 Brier on 538's data from
three terms. It closes the backlog's elo-mov-1 weakness rows if it holds on
the full history. ADR 0039 makes it a new version with its own record.

## Notes

- `prediction_models.status` allows `backtest`, `live` and `retired`
  (`ck_prediction_models_status`): a registered, unfeatured model is
  `backtest`. Going live is the human's decision.

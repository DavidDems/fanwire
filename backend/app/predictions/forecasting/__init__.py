"""predictions/forecasting/: the prediction models (PREDICTIONS-007).

`base.py` holds the `PredictionModel` Strategy and the plain dataclasses it
reads and returns; `elo.py` holds `EloMov1` (key `elo-mov-1`), 538's NBA Elo
with the margin-of-victory multiplier. Pure computation over the dataclasses
`app.events.service.final_games`/`upcoming_games` return: no database, no
ML library. The name keeps the Strategy apart from the `prediction_models`
ORM row in `app.predictions.models`.
See wiki/CodeContext/Modules/0x09-predictions.md.
"""

"""Model key -> `PredictionModel` class (PREDICTIONS-008).

`scripts/predictions_backtest.py --model` resolves its key here, and the
batch finds the code for each `live` model row here. One entry per model.
"""

from __future__ import annotations

from app.predictions.forecasting.elo import EloMov1

MODELS = {"elo-mov-1": EloMov1}

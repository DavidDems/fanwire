"""The Fanwire Rating's fitted constants, written by scripts/ratings_fit.py
(RATINGS-002). Do not edit by hand: refit instead. Plus-minus agreement weight
chosen on the validation seasons: 0.0."""

FITTED = True
FIT_WINDOW = ('1981-82', '2014-15')
VALIDATION_WINDOW = ('2015-16', '2024-25')
REPORT_WINDOW = ('2025-26', '2026-27')
DATASET_DOWNLOADED = '2026-12-21'
FITTED_ON = '2026-12-23'
PM_WEIGHT = 0.0
OBJECTIVE = {'log_loss': 0.5869159527410462,
 'pm_error': 0.709061579087102,
 'ridge': 0.0008277777777777778,
 'total': 0.587743730518824}
PARAMS = {'weights': {'fgm': 0.05,
             'fga': -0.15000000000000002,
             'tpm': 0.1,
             'tpa': 0.0,
             'ftm': 0.05,
             'fta': -0.05,
             'oreb': 0.4,
             'dreb': 0.3,
             'ast': 0.45,
             'stl': 0.6,
             'blk': 0.3,
             'tov': -0.6,
             'pf': -0.15000000000000002,
             'pts': 0.35},
 'k': 0.25,
 'home_edge': 85,
 'r0': 1437.5,
 'carryover': 0.85,
 'uncertainty_b': 1.25,
 'uncertainty_h': 15000,
 'provisional_seconds': 36000,
 'margin_cap': None,
 'spread_rescale': True,
 'projection_games': 6,
 'anchor': 0.9,
 'deviation_scale': 3,
 'reliability_minutes': 0.0,
 'forecast_temperature': 0.9}
REPORT_SCORES = {'games': 1742,
 'lineup': {'log_loss': 0.6102111234129797,
            'brier': 0.21114460857084724,
            'accuracy': 0.6733639494833524},
 'elo_mov_1': {'log_loss': 0.6260268276130385,
               'brier': 0.21696098363027172,
               'accuracy': 0.6595866819747417},
 'delta_brier': -0.005816375059424458,
 'ci_low': -0.011977923046030296,
 'ci_high': -0.003858848467613224}

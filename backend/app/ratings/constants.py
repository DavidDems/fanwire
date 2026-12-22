"""The Fanwire Rating's fitted constants, written by scripts/ratings_fit.py
(RATINGS-002). Do not edit by hand: refit instead. Plus-minus agreement weight
chosen on the validation seasons: 0.0."""

FITTED = True
FIT_WINDOW = ('1981-82', '2004-05')
VALIDATION_WINDOW = ('2000-01', '2004-05')
REPORT_WINDOW = ('2005-06', '2025-26')
DATASET_DOWNLOADED = '2026-12-04'
FITTED_ON = '2026-12-21'
PM_WEIGHT = 0.0
OBJECTIVE = {'log_loss': 0.5795014624327522,
 'pm_error': 0.5727947755113602,
 'ridge': 0.0006277777777777777,
 'total': 0.58012924021053}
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
 'home_edge': 100.0,
 'r0': 1437.5,
 'carryover': 0.85,
 'uncertainty_b': 1.25,
 'uncertainty_h': 20000.0,
 'provisional_seconds': 36000,
 'margin_cap': None,
 'spread_rescale': True,
 'projection_games': 6}
REPORT_SCORES = {'games': 27068,
 'lineup': {'log_loss': 0.6116344914413762,
            'brier': 0.21181309294737924,
            'accuracy': 0.6633663366336634},
 'elo_mov_1': {'log_loss': 0.61520386071516,
               'brier': 0.21336593717852,
               'accuracy': 0.6605955371656569},
 'delta_brier': -0.0015528442311407342,
 'ci_low': -0.0019205995608618039,
 'ci_high': -0.0011890986431421407}

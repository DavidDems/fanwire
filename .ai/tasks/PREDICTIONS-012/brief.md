# PREDICTIONS-012: `elo-mov-1`'s margin formula, verified

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

`elo-mov-1` shipped with its margin-of-victory multiplier taken from
DiPerna's (2023) restatement of 538's footnote, marked unverified
(`MOV_FORMULA_VERIFIED = False`, ADR 0040 item 8), because 538's
game-by-game file was not on the machine. On 2026-12-04 it was:

```powershell
python scripts/elo_538_check.py C:\data\538\nbaallelo.csv
```

exited 0: 15,484 of 15,485 rows from 2004 to 2015 match `elo_n` within 0.1,
all 15,485 forecasts match within 0.001, all 358 carryovers within 0.1
(`41-elo-model-spec.md` "Sources"; `0x09b` after this unit). The one
mismatch is 538's own row, explained there. `0x09b` set the rule: only a 0
exit may set the flag true, and the stored row must follow.

## Design

- `elo.py`: `MOV_FORMULA_VERIFIED = True`, its comment rewritten to say
  what verified it. `params()` already reads the constant.
- **A new data migration, not an edit of `c4e8a2f6d0b3`:** production
  already ran that one. The new one updates one key of one row with
  `jsonb_set`, keyed on `key = 'elo-mov-1'`, and its downgrade sets it back
  to false. It imports no app code, like `c4e8a2f6d0b3`.
- **`params` is not a parameter.** The flag records evidence about the
  formula; `k`, `home_advantage`, the formula string and every other value
  stay byte-for-byte. ADR 0039's no-change rule is about forecasts and
  parameters, and no forecast changes.

## Traps

- **`test_migrations_elo_mov_1.py` finds its revision by source text** (the
  one revision naming `elo-mov-1` and `prediction_models`). The new migration
  names both, so the finder would see two. Pin `c4e8a2f6d0b3` by id in the
  tests commit (the id is known now). Its at-revision assertions compare with
  `EloMov1().params()`, which becomes `True` after this unit while
  `c4e8a2f6d0b3`'s literal says `False`: compare those with the literal's
  value, and keep the head comparisons with `EloMov1().params()`.
- **Migration tests name their revision**, never `-1` (06-nba-data
  "Mechanics"). The new test file names the parent `e2a6c8f4b7d1`.
- **The frontend needs nothing**: `ModelRecordPage` shows its unverified
  sentence only when the field is `false`, and its tests already cover
  `true`.
- **Deploy:** the migration runs in the deploy's Migration Lambda
  (ADR 0044). Until then production keeps showing the unverified sentence.

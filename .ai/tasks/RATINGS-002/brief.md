# RATINGS-002: fit the Fanwire Rating

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0056 item 4: every weight is fitted to predict future games, and none
is chosen by hand. This unit fits them on the full history, measures the
result against `elo-mov-1`, and builds the evaluator that the later AI
model search will call. It runs on the human's second machine, against brief
55's full local load.

## Design (settled here)

- **Windows.** Fit 1981-82…2004-05 (1979-80 and 1980-81 are burn-in);
  plus-minus agreement 1996-97…2004-05; report 2005-06…2025-26, the same
  games as `elo-mov-1`'s stored record (0x09c), so the comparison is
  direct. v1 is a hand-designed formula with a dozen fitted constants, not a
  search, so the report window can serve as its test. The AI search later
  must seal a window.
- **Era drift.** ratings-research Finding 2: constants tuned on the 1980s
  made later seasons worse. Watch for it in the report: the fit's validation
  seasons are the latest inside the fit window.
- **Plus-minus is a fitting target only.** It never enters a game's G
  (ADR 0056 item 2).
- **The spot-check list is the human's sanity test.** If a known star sits
  oddly low, refit before anything is stored or public.

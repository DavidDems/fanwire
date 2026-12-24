---
type: decision
---

# 0059 - Ratings on the Players tab, and a short model page

Decision: 2026-12-24, the human.

## Context

The Fanwire Rating went live with its leaderboards at `/ratings`, a page of its own that the Stats tab bar linked to. Opening it left Stats. The model page, `/predictions/model`, carried the backtest, the record since launch, two calibration tables, Brier scores and the fit's report: far too much text for a fan.

## Choice

1. **The leaderboards are the Players tab**, `/stats/players`: Current, Season and All-time with the provisional checkbox, under the player search. There is no ratings page; `/ratings` redirects.
2. **The explanation is an "i" beside "Fanwire Rating"**, a tooltip on hover that links to the model page, not a line of text.
3. **The model page is short and in the human's words**, with a Back button that returns to the page before it.
4. **It shows this season's predictions only**, as one share and a simple matrix. This replaces [ADR 0039](0039-our-prediction-disclosure-and-immutability.md) items 3 and 4 as far as that page goes: the backtest, the calibration tables and the Brier score are no longer shown. `GET /predictions/model` still answers them, and the record under 100 games still says so. The unconfirmed-formula sentence (ADR 0049 item 5) goes too; the formula was confirmed on 2026-12-04.
5. **The formulas are shown in full mathematical notation**, not simplified: the team rating, the prediction's strength and probability, and the player's performance score, current rating and all-time rating.

## Consequences

- ADR 0039 item 5 stands: the page says what the model reads. The human's draft said that predictions use player ratings and the injury list. `elo-mov-1` reads neither, so the page says "not yet", and the sentence changes when a model that does is featured.
- The formulas live in the frontend as well as the backend, so a change to the rating's formula changes both.

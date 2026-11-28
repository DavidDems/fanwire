---
type: decision
---

# 0048 - Predictions and scraper: answers from writing the unit specs

Decision: 2026-11-28, the human (items 1–4) and the Director (items 5–12,
defaults from rules already recorded), while the unit specs for the scraper
(`EVENTS-018`–`022`, `INFRA-010`) and predictions (`PREDICTIONS-001`–`010`,
`EVENTS-023`/`024`, `USERS-012`, `NOTIFICATIONS-003`, `POSTS-011`, `INFRA-011`/`012`,
`FRONTEND-061`–`068`) were written. Builds on ADRs
[0040](0040-predictions-track-answers.md), [0046](0046-scraper-and-predictions-readiness.md)
and [0047](0047-results-scraper-second-source.md).

## Context

Writing every unit's spec against the code, before any unit runs, turned up
choices the earlier ADRs left open, and one that breaks an accessibility rule.

## Choice

**The human's answers**

1. **A pick button's accessible name starts with its visible text** (WCAG
   2.5.3, `accessibility.md` A14): "BOS +10: pick Boston Celtics, 10 points if
   correct". This amends ADR 0040 item 14.
2. **The community split shows on the Schedule card after the lock**: "64 %
   of fans picked BOS", or "Fans split 50–50", in the locked and settled states
   (`FRONTEND-064`).
3. **The navigation change ships with the launch.** Until predictions answer,
   the nav and header are exactly as before; Rankings, the new phone bar and
   the header's Notifications icon appear together (`FRONTEND-065`).
4. **No unread badge in v1.** Notifications have no read state. A read-state
   unit and a badge are a backlog row.

**Defaults the Director took**

5. **A pick or prediction is voided 96 hours after its lock if the game isn't
   final**, not 48. Until the scraper is live, results arrive 24–48 h late,
   and a voided prediction can never become final again (ADR 0039's trigger),
   so a late result would drop out of the live record. It is a setting,
   `prediction_void_after_hours`, to shorten once the scraper is live.
6. **A scraper load only inserts games, never updates a stored one**
   (`EVENTS-021`), following ADR 0047's ownership. The loader updates every
   differing field, so a scraper load after Kaggle's would blank Kaggle's line
   scores nightly. The conflict check still runs both ways.
7. **The refresh's existence check moves from `head_object` to a listing**
   (`EVENTS-021`). A missing key under a prefix-conditioned `s3:ListBucket`
   most likely answers 403, not 404, so the first upload to `nba-scraper/`
   would fail. moto doesn't model this.
8. **The pick limit counts picks written in the last hour**, as the post limit
   counts posts. Repeatedly flipping one pick is barely counted; a log table
   to count every write isn't worth it.
9. **One `PicksSettled` per user per run**, as ADR 0037 says. A run spanning
   two seasons carries the later season.
10. **A void-only run with several voids reads** "Your picks: 2 not counted:
    the games were postponed." ADR 0040 item 7's single-void line is unchanged.
11. **The 538 check passes at a 99.0 % match** of `elo_n` to 0.1, and a stored
    backtest's `code_ref` is the model class's dotted path (the runtime has no
    git SHA). `/predictions/model` returns `mov_formula_verified`, so the record
    page can mark an unconfirmed formula (ADR 0040 item 8).
12. **A user may share an open pick before tip-off**, as their own choice
    (`39-predictions-design.md` "Leaking picks"). Nobody else sees it until
    the lock.

## Consequences

- `FRONTEND-064`, `FRONTEND-065`, `PREDICTIONS-004` and `39-predictions-data.md`
  carry items 1, 2, 3 and 5. The other items are already in their specs.
- The backlog gains a row for a notifications read state and badge.

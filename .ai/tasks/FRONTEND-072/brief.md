# FRONTEND-072: Stats › Records › Seasonal leaders (F11, F12, F13, F14)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md`, all four approved ("I will validate this choice
further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`, and
`backend-testing` for the rule wording.

## Why

- **F11 (P1):** leader cards look like record cards but behave differently.
  Their names are 33 underlined links, View all is a 47 × 21 px button, the
  card itself does nothing, and the leader's figure is no stronger than the
  name.
- **F12:** eleven boards, 76 figures, with volume boards mixed in.
- **F13:** at 360 the dialog cuts off the value it ranks by, and its rows go
  nowhere.
- **F14:** "On pace for 65 games: 19, with 23 team games played" can't be
  read.

## Design, settled from the code

- **F11 reuses the record card's pattern.** `StatCard stretched` already
  stretches the card's action (`StatsNav.module.css` `.cardStretched > .cardHead
  > :not(h3)::after`). That works for a `button` as well as a link, so the
  View all button becomes the card's control unchanged. `CardEntry`'s value
  moves to the line's end, a shared change that record cards get too. It is
  consistent, and FRONTEND-071's holder-only Top cards are unaffected.
- **F13's player link moves into the dialog.** F11 removes the card's links,
  and the finding says "Player links move into the dialog". Each dialog row
  is a FRONTEND-070 `StatRow` whose control is the existing `DetailLink`, so
  it opens the player as the detail modal over Stats (FRONTEND-041).
- **F14 belongs in the backend.** The sentence needs the full-season rule
  (65), which the API doesn't send: `LeaderBoardsOut` has `minimum_games`
  and `rule` only. Writing 65 in the frontend would copy
  `GAMES_RULE_MINIMUM` (DRY). The rule string is built in one place
  (`service.py` `_games_rule`, shared by `/leaders` and `/leader-boards`), so
  the change is one f-string. `/leaders` has no frontend consumer any more
  (`api/stats.test.ts:95`).

## Defaults chosen by the Director

- **F12's order** is the finding's list: Points, Rebounds, Assists, Steals,
  Blocks, Three-point %. The default six follow it, which changes EVENTS-017's
  order for those six (assists came before rebounds, and blocks before
  steals).
- **"More leaders (5)"** counts the boards present in the answer, not a
  constant. Expanded, it reads "Fewer leaders".
- **A dialog row closes the leader dialog** before the detail modal opens.
  Two open dialogs, with the native `<dialog>` top layer and the modal flow,
  would stack focus traps. Closing the detail modal returns to the page,
  not to the leader dialog. A Back into the dialog would need route state
  that this local dialog doesn't have.
- **The dialog keeps its own "Qualifying: <board rule>" line** (the board's
  `rule`, for example "Per-game average, at least 19 games"). F14 changes
  only the page's line.

## Tests

New files:

- `backend/tests/events/test_games_rule_wording.py`;
- `features/stats/leader-cards.test.tsx`;
- `features/stats/leader-boards-default.test.tsx`;
- `features/stats/leader-dialog-rows.test.tsx`.

The old-design tests to rewrite are listed in the spec.

## Traps

- **Two backend tests pin the team-games count** in the sentence
  (`test_leader_boards.py:295`, `test_leaders.py:461`). Change only those
  assertions, in the test commit, and keep the minimum's.
- **Percentage boards have `made` and `attempted` that may be null.** Show
  made–attempted only when both are present, as the card does today
  (`Leaders.tsx:207-211`).
- **The card's `.holder` room** is unchanged: three entries, as before.
- **Dark `--color-link` on a hover fill.** The stretched card fills with
  `--color-surface-muted`, so nothing link-coloured may remain inside it. The
  names stop being links here, and View all's text must be `--color-text` or
  the button's own colour.

## Browser pass

The ui-dev loop on `/stats/records?view=seasonal` and an open dialog, at 1280
and 360. The 360 dialog value column is the F13 check. Then keyboard (the
card is one stop; the dialog rows), forced colours and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `Leaders` row (cards, default
  boards, dialog rows).

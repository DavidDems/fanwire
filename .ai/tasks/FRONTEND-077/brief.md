# FRONTEND-077: the model page (F22)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md` F22, approved ("I will validate this choice
further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`, stats-patterns §1, the `<details>` row) with
`frontend-unit`.

## Why

A fan who clicks "How accurate is this?" wants one plain answer. Today they
read "past results only" twice, then "Brier score 0.213" before the table. At
360 "The team won", the column that says whether the model was right, is cut
off. The Since launch table is nine rows holding one game.

## Design, settled from the code

- **Which copy goes.** The finding says "the backend's model description
  text, which supplies the repeated sentence". The page has two copies: the
  hardcoded intro (`ModelRecordPage.tsx:109-112`) and `record.description`
  from the database. The Director's decision is to drop the hardcoded one,
  frontend only. The description is the model's own words, and editing stored
  data is a backend migration this unit doesn't need.
- **The figures stay derived.** Every figure is still a field of
  `GET /predictions/model` or a direct derivation of one
  (`model-record-literals.test.ts` scans for typed-in figures). The new lead
  sentences reuse `share`, `count` and `wonText`.
- **"Until it has 100 games"** is the API's `small_sample` flag. The page
  already uses it for the "Fewer than 100 games" note, so the frontend
  doesn't hardcode 100.
- **Details is a native `<details>`**, closed, as `TeamLevel`'s "Record after
  each game" is (stats-patterns §1, "method notes").

## Defaults chosen by the Director

- **Fallback intro.** With no `description` (null or empty), the hardcoded
  sentence still shows, so the page always says once what the model uses.
  This is the "every field null" case `ModelRecordPage.test.tsx:277`
  exercises.
- Each section has its own "Details": backtest Brier, and live Brier once the
  table shows.
- **"The favourite won 7 of 9 games since launch (December 1, 2026) (78 %)."**
  keeps today's figures and their order, and leads with the verb the backtest
  line uses. Wording is open to the human.
- The backtest's "Tested on … each forecast made only from games before it."
  and "This is a backtest, not a live record." stay visible. They say what
  kind of figure it is, which isn't jargon.

## Tests

`features/predictions/model-page-f22.test.tsx`, plus the listed rewrites in
`ModelRecordPage.test.tsx`. `test/predictions.ts` holds `MODEL_RECORD_FULL`.
Add a small-sample and a 100-plus live variant if they are missing.

## Traps

- **`model-record-literals.test.ts` scans every shipped file** under
  `features/predictions/` for the full fixture's figures. Write no example
  figure in a comment.
- **One h1.** The page is public and has one h1 (`ModelRecordPage.test.tsx:148`).
- **`<summary>` is the disclosure's control.** Give it the 44 px target
  (`--target-min`), as `.chartTable > summary` does in `StatsNav.module.css`.

## Browser pass

`/predictions/model` at 1280 and 360, light and dark. Open and close Details
by keyboard. Then axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `ModelRecordPage` row.
- If the human wants the stored description reworded instead, that is a
  backend unit with a data migration (0x09b).

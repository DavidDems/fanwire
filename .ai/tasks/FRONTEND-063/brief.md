# FRONTEND-063: the record page, `/predictions/model`

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 42 deliverable 3 (brief retired at launch; now `wiki/CodeContext/Modules/0x08l-frontend-predictions.md`, ADR 0049).
ADR 0039: a forecast is worth showing only if its record can be trusted, so
the record is one link from every forecast ("How accurate is this?",
FRONTEND-062). It shows two records that are never merged: the backtest (out of
sample, replayed over past seasons) and the live record (every forecast written
before tip-off since launch). Item 4 lists what is shown; item 5 how it is
worded. The text is `41-elo-model-spec.md` "Wording", every number filled from
`GET /predictions/model`.

Runs in parallel with FRONTEND-062: both depend only on 061. Both edit
`features/predictions/` and `0x08l`, so the second to run starts from a main
holding the first.

## The API

`GET /predictions/model` → `{key, name, description, mov_formula_verified,
backtest, live}` (`0x09-predictions.md` "Schemas", as built). Until
`PREDICTIONS-010` fills it, the stub answers with **every field null**,
`name` and `description` included. So the page must read well with all six
null, which is what it shows in `backend-dev` and, after the launch, in
production until track 41 (ADR 0049).

- `backtest`: `first_season`, `last_season`, `games`, `accuracy` (the share of
  games the favourite won), `brier`, `log_loss` and `ran_at` (not shown),
  `calibration` (bins).
- `live`: `since`, `games`, `won` (a float: a 0.5 counts as half),
  `accuracy` and `brier` (null at 0 games), `calibration`, `small_sample`.

Field names inside a bin are the generated type's.

## Design (settled here)

**Route.** `{ path: "predictions/model", element: <ModelRecordPage /> }` in
`pages`, public, a `lazy()` adapter like `SchedulePage`'s. Not in the
navigation (track 43 owns navigation, ADR 0040 item 15). Not added to
`routes.test.tsx`'s sweep, which pins only the shell's original routes.

**404 = not found.** The flag-off answer is 404, and production must look as
it does today, where `/predictions/model` is the catch-all. So a `null` from
`fetchModelRecord` renders `NotFoundView` (`routes/views.tsx`), the same view.
Features already import from `routes/` (`SchedulePage` uses
`routes/useMediaQuery`).

**Wording, exact.**

- h1: "How accurate is our prediction?" (the link that leads here says "How
  accurate is this?").
- Intro: the model's `name` (a `p` with weight 600), "Our model rates teams
  from past results only (no player or injury data).", then `description`
  as given, when not null or empty; a null `name` is left out. The backtest is
  published with untuned parameters (ADR 0040 item 9). A margin formula that
  couldn't be checked against 538's data is marked unverified on this page
  (item 8) from the field, not the description: when `mov_formula_verified`
  is false, add "The margin-of-victory formula could not be confirmed against
  FiveThirtyEight's published ratings." (ADR 0049 item 5).
- h2 "Tested on past seasons":
  - "Tested on 21 past seasons (2005-06 to 2025-26, 25,937 games), each forecast
    made only from games before it: the favourite won 66 %."
  - "This is a backtest, not a live record."
  - "Brier score 0.213 (a coin flip scores 0.250; lower is better)."
  - the table.
- h2 "Since launch":
  - "Since launch (November 5, 2026): 40 of 61 (66 %)."
  - the Brier line and the table;
  - under 100 games: "Fewer than 100 games so far: too few to judge the model
    by." (ADR 0039 item 4: "A live sample under 100 games says so").
  - `live` null or 0 games: only "No live games yet. The live record starts at
    launch."
- `backtest` null: only "No backtest has been published yet."

The spec's single calibration sentence ("When we gave a team 70–80 %, it won
7x % of 3,1xx games") is the table's caption and one row, so every bin is
shown rather than one chosen.

**Derived figures.**

- Seasons: `"2005-06"` → start year 2005; count = last − first + 1 (21).
- Whole percents: `Math.floor(Math.round(x × 10000) / 100 + 0.5)`, the same
  half-up basis-point rule as FRONTEND-062's `splitPercent` (reuse a shared
  `wholePercent` from `features/predictions/format.ts` if 062 has merged;
  otherwise add it there and 062 rebases).
- Live "x of y": `live.won` of `games`, a whole number when whole and one
  decimal otherwise ("40.5 of 61"). The small-sample line follows
  `live.small_sample`; never compare `games` with 100 yourself.
- Counts `toLocaleString("en-US")`; Brier `toFixed(3)`.
- `since`: `Intl.DateTimeFormat("en-US", {timeZone: "America/New_York",
  month: "long", day: "numeric", year: "numeric"})`. Not the viewer's zone.

**The tables.** `components/ui/ScrollTable` (a named, focusable
`role="region"`; the caller passes classes) with
`ColumnHeader` cells, the bin as a `th scope="row"` ("70–80 %", an en dash
between the bounds, the `%` after a U+00A0), then "Games", "Average forecast"
and "The team won". A bin with `n` 0 shows "–" for both shares. No chart in
this unit: the brief allows one only beside the table, and the table is what
ADR 0039 requires.

**Page shape.** The page template (`layout.md` §3), the normal column (not the
wide one), one h1, the two `section`s each labelled by its h2. Loading:
`StatusLine` "Loading the record…" (as `GamePage` does). Failure:
`InlineAlert` "We could not load the record just now." and
`Button secondary sm` "Retry" calling `refetch`.

## Tests (`features/predictions/ModelRecordPage.test.tsx`)

Through the real route table, `renderAppAt("/predictions/model", "anonymous")`,
with 061's model stub:

- each sentence exactly, for the full fixture;
- a second fixture with other numbers renders other text (nothing typed in);
- the tables with `src/test/tables.ts` (`tableCaptioned`, `columnHeaders`,
  `bodyRows`, `tableProblems` returns none);
- 99 vs 100 live games; `live` null; `backtest` null;
- 404 → the "Not found" h1 and no "How accurate" h1;
- 500 → the alert; Retry sends a second request;
- the forbidden words, over the page's `textContent`;
- `since` rendered in Eastern with the process in `Asia/Tokyo` (the
  `process.env.TZ` swap `SchedulePage.test.tsx` uses), for a `since` just after
  midnight UTC, so the Eastern date is the day before.
- A static test: no shipped file under `features/predictions` holds the
  fixture's figures.
- A CSS test as 062's `predictions-css.test.ts` does it.

`lazy-routes.test.ts`: one line in `LAZY_PAGES`.

## Traps

- **`renderAppAt` answers the shell's reads only.** The model stub must be
  installed by the test; the default 404 from 061 is the flag-off case.
- `NotFoundView` is a named export of `routes/views.tsx`; importing it pulls
  nothing heavy.
- **Don't compute accuracy from the calibration bins** or anything else the
  API already states: every shown number is a field or a direct derivation
  listed above.
- **The entry grows** by the route's lazy adapter (`routes.tsx` is in the
  entry). A few hundred bytes raw; declare it only if past tolerance.
- Rolldown names the chunk after the module, `ModelRecordPage`, and its CSS
  `css:ModelRecordPage.css`. Check the names the build prints.
- Roles as ever; run the frontend suite alone.

## Browser rows (ADR 0022), as PR-body steps

With `backend-dev`, `PREDICTIONS_ENABLED=true` and `npm run dev`:

1. `/predictions/model` before track 41's record exists: "No backtest has been
   published yet." and "No live games yet…"; after it: the full text, each
   number matching `curl http://localhost:8001/predictions/model`.
2. 360 and 1280, light and dark: the tables scroll inside their regions, the
   page never sideways (A9); 200 % zoom reflows.
3. Keyboard: each table region is a tab stop with a visible ring (A3).
4. Forced colours: table rules and focus visible (A20).
5. axe on the page, both themes, both widths.
6. Flag off: `/predictions/model` shows "Not found", as on `main`.
7. From a game page, "How accurate is this?" lands here (once 062 has merged).

## Director follow-ups

- `FrontendUI/components-map-pages.md`: a row for
  `features/predictions/ModelRecordPage`.
- `FrontendUI/layout.md` §3: the template row for `/predictions/model`.
- `frontend/scripts/axe-check.cjs`: add `/predictions/model` to the page list.
- Fold `FRONTEND-063.ts` into `BASE` after merge.

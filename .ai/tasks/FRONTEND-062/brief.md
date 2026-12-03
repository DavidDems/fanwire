# FRONTEND-062: "Our prediction" on schedule cards and the game page

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 42 deliverable 2 (brief retired at launch; now `wiki/CodeContext/Modules/0x08l-frontend-predictions.md`, ADR 0049).
Every coming game shows the app's forecast, and every finished game shows the
forecast that was frozen at tip-off beside its score, so anyone can see how it
did. ADR 0039 sets the honesty rules (no tip, no lock, no odds, the record a
link away), ADR 0040 item 12 the game page's order (text, then a neutral bar,
then the link), item 10 no margin, ADR 0016 no team colours outside
`TeamIcon`.

## Where things stand

- **An upcoming game has no game page.** `games.id` exists only once the
  result is loaded, and `/games/:gameId` is keyed by it. On `/schedule` an
  upcoming game is `GameCard` **without** `to`: a plain block with "7:30 PM ET"
  and no link (`features/schedule/SchedulePage.tsx`, `ScheduleCard`). So the
  upcoming forecast lives in that card, and the full block (bar and link)
  lives on the game page, which only final games have.
- A final game's schedule card is `GameCard` **with** `to`: the whole card is
  one `Link` into the detail modal. Anything added to it is text inside that
  link, never a control.
- The game page is `features/games/GamePage.tsx` (`Game` renders
  `header` → `LineScore` → `SegmentedTabs`). `GameDetailOut` carries
  `nba_game_id` (`src/api/schema.d.ts`), the key the predictions API uses.
- FRONTEND-061 gave `predictionDayQuery`, `predictionGameQuery`, the 404 switch
  and the test kit (`src/test/predictions.ts`), and the default 404 handler
  that keeps every existing schedule and game test green.

## Design (settled here)

**Files.**

- `features/predictions/format.ts`: `splitPercent`, `percentText`,
  `favourite`, plus the accessible sentence builder
  `predictionSentence(split, home, away)`.
- `features/predictions/Forecast.module.css`: the line, the figures, the bar.
- `features/predictions/GameForecast.tsx`: the game page block; its own
  `useQuery(predictionGameQuery(nbaGameId))`.
- `features/predictions/schedule.tsx`: what the Schedule page imports:
  `useDayPredictions(day)` (a `Map<nba_game_id, PredictionGame>`, or `null`
  while pending, on 404 or on failure), `UpcomingPrediction` and
  `FinalPrediction`. 064 puts the pick control inside `UpcomingPrediction`, so
  the Schedule page doesn't change again.

**Rounding.** `home_win_prob` is a JSON number rounded to 4 places
(`0x09-predictions.md` "Schemas"), so it is an exact number of basis points:
`bp = Math.round(p * 10000)`,
`home = Math.floor((bp + 50) / 100)` (half up), clamped to 1..99,
`away = 100 - home`. Never round the two sides separately (0.645 would give
65 and 36). The clamp keeps a forecast from reading as certain ("100 %");
an Elo forecast never gets near it, so it is a guard, not a display rule.

**Which team the sentences name.** The favourite: the larger share, the home
team at 50/50. The figure shown is the favourite's.

**Which model.** `our_prediction` is the *featured* model's non-void
prediction. When the featured model changes (in dev, `dev-fixture` handing
over to `elo-mov-1`), earlier games lose their "We gave" line. That is
accepted; `0x08l` records it.

**Names.** Visible lines use abbreviations, the ADR 0040 form ("BOS 64 %"),
because a schedule cell is about 190 px wide. The game page's "We gave" line
and every accessible name use the full `team.name` ("Phoenix Suns"), the form
ADR 0040 item 14 uses ("Pick Boston Celtics"). The brief's "We gave Boston"
uses the city, but the city alone is ambiguous in a Lakers–Clippers game, and
the app has no city field (`teamShortName` keeps the nickname). Settled here
in the human's place; the human can overturn it on the PR.

**Markup.** `%` is preceded by U+00A0 (Testing Library's default normaliser
folds it to a space, so `getByText("64 %")` matches).

Game page, after `</header>`, before `LineScore`:

```
<div class=forecast>
  <p>We gave Phoenix Suns 64 %</p>
  <div role="group" aria-labelledby={sentenceId}>
    <span id={sentenceId} class="visually-hidden">Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36 percent</span>
    <p aria-hidden="true">Our prediction</p>
    <p aria-hidden="true" class=split>PHX <span class=figure>64 %</span>
       <span class=bar><span class=away style="inline-size:64%"/><span class=home style="inline-size:36%"/></span>
       <span class=figure>36 %</span> TOR</p>
    <p><Link to="/predictions/model">How accurate is this?<span aria-hidden="true"> →</span></Link></p>
  </div>
</div>
```

The group is named by a hidden span that is also its readable content, so a
screen reader in browse mode meets the sentence once as text and the group
is never empty; the visible abbreviations are `aria-hidden` because "PHX 64
percent 36 percent TOR" says nothing. The link's name, "How accurate is
this?", is its visible text (A14). Use the `visually-hidden` class directly
(as `GameCard` does), not the `VisuallyHidden` component, whose import moves a
shared chunk.

Upcoming schedule card (`UpcomingPrediction`, passed as `GameCard`'s
`footer`): the same group, with one aria-hidden visible line
"Our prediction BOS 64 %". No bar and no link in a card: ADR 0040's design
note for the card is "Our prediction BOS 64 %", the two pick buttons and the
lock (064), and five cells of bars would be noise.

Final schedule card (`FinalPrediction`, `footer` inside the link): one line
"We gave NYK 55 %". Plain text: it becomes part of the link's name, which is
right ("Celtics 99 Knicks 101, winner, We gave NYK 55 %").

**The bar.** A neutral split, not a chart. Away part left, home part right, the
order of "Phoenix Suns at Toronto Raptors" in the `h1` above it. Parts are
`--color-text` (home) and `--color-border-strong` (away), both at least 3:1 on
`--color-surface` in both themes (`tokens-contrast.md`), with a 2 px gap so the
split shows without relying on the difference between the two. About
`0.5rem` tall, `--radius-full`. Inline `style={{ inlineSize: "64%" }}` is the
size (a CSS variable would be the same thing with more steps). Forced colours:
backgrounds are dropped there, so the bar sets `forced-color-adjust: none`
and paints home `CanvasText`, away `Canvas` with a 1 px `CanvasText` outline.
No animation.

**`GameCard`'s `footer`.** One optional prop, rendered after the time line
inside whichever root the card has. Undefined renders nothing, so Recent Games
and every existing card are byte-identical.

**Schedule wiring.** `DayGames` calls `useDayPredictions(day)` and hands each
`ScheduleCard` its `PredictionGame | undefined`. `ScheduleCard` passes
`footer={<FinalPrediction …/>}` or `footer={<UpcomingPrediction …/>}` only
when it has one. Nothing on the page waits for predictions: the schedule's own
loading, failure and "No games" are untouched.

## Tests

- `features/predictions/format.test.ts`: the rounding table in the criteria,
  the basis-point sweep, `percentText`, the favourite at 50/50.
- `features/predictions/GameForecast.test.tsx` (`renderWithProviders`, the
  061 stub): the DOM order (use `compareDocumentPosition`), the group name, the
  link's `href`, the bar (aria-hidden, two children, their `style.inlineSize`),
  and "renders nothing" for 404, 500, `our_prediction` null, `void` and
  `open`. To prove "nothing" isn't just "not yet", wait until the stub has
  recorded its request and the query settled, then assert the container's text
  is empty.
- `features/schedule/schedule-predictions.test.tsx` (`renderAppAt("/schedule",
  "anonymous")`, the clock and `stubViewport` as `SchedulePage.test.tsx` does):
  the upcoming line and name on `NOV_7_EVENING`; "We gave" inside
  `NOV_7_FINAL`'s link; the flag-off comparison (collect every link name and
  the page text with the 404 default, then with data, and assert the 404 run
  equals main's names); one read per visible day at 1248 and 360; Next day
  reads one new day; a 500 on one day shows no alert and the day's games.
- `features/games/game-forecast.test.tsx` (`renderAppAt("/games/<id>",
  "anonymous")` with `gameDetailStub`): the read's path uses
  `testGameDetail().nba_game_id`; the block follows the header and precedes
  the line score's region; flag off, the page's text equals main's.
- `features/predictions/predictions-css.test.ts`: with `src/test/css.ts`
  (`parseCss`, `mediaBlocks`) as `features/schedule/schedule-css.test.ts`
  does: `tabular-nums` on `.figure`, only `var(--color-…)` and no `--team-`
  in `Forecast.module.css`, the forced-colours block.
- `games-isolation.test.ts`: add `predictions`, `schedule`, `history`,
  `account` and `thread` to the "imports no other feature" pattern, with the
  one exception `features/predictions/GameForecast`, built like FRONTEND-044's
  `mayImportCard` (and its own "allows only" test).
  `predictions-isolation.test.ts`: who may import predictions, and what.
- `routes/schedule-lazy.test.ts`: the three predictions modules are not in the
  entry's static graph.

## Traps

- **Every existing schedule and game test now makes predictions requests.**
  FRONTEND-061's default 404 handler answers them; if a test file replaced the
  default handlers, it fails as an unhandled request. Don't add per-file
  handlers to old tests; fix the cause.
- **The detail modal renders `GamePage` too** (`routes/details.tsx`
  `GameDetail`), so the block shows in the modal over the schedule. That's
  intended; `detail-flow.test.tsx` must stay green.
- **Day vs season.** The schedule reads one season per read and slices days;
  predictions read one day per read. Don't derive the predictions day from
  `seasonOf`; use the cell's `day`.
- **A schedule card for a game with a null team** gets no prediction line even
  if the API sent one.
- **Don't touch `components/ui/**`.** If a primitive needs a prop, stop and
  report (`components-shared.md` §2). `Badge` isn't needed here.
- Bundle: `GameCard`, `SchedulePage`, `GamePage` and their CSS chunks grow,
  and Rolldown makes a new shared chunk for what both lazy pages import
  (`api.ts`, `format.ts`, the CSS). Measure with this test's build, not
  `npm run build`, and declare every name it prints.
- Roles as ever; run the frontend suite alone.

## Browser rows (ADR 0022), as PR-body steps

In a worktree, with `backend-dev` up, `PREDICTIONS_ENABLED=true` in
`backend/.env`, forecasts written by `scripts/seed_dev_predictions.py`
(PREDICTIONS-011) or, once track 41 has run, `predictions_run.py forecast`,
and `npm run dev`:

1. `/schedule` at 1280 and 360, light and dark: an upcoming card shows "Our
   prediction BOS 64 %"; a final card shows "We gave …"; nothing overflows at
   360 (A9).
2. A final game's page, directly and in the modal: "We gave …", then "Our
   prediction", the figures and the bar, then "How accurate is this?". The two
   figures sum to 100.
3. Measure the bar parts' contrast against the card (computed colours) in both
   themes: at least 3:1 (A1).
4. Forced colours (emulated): both bar parts and the link visible (A20).
5. 200 % zoom reflows (A9); keyboard: the link is reachable, ring visible (A3).
6. Screen reader or accessibility tree: the group reads the full sentence once.
7. axe on `/schedule` and the game page, light and dark, 1280 and 360.
8. Flag off (`PREDICTIONS_ENABLED=false`, restart `backend-dev`): `/schedule`
   and a game page look exactly as on `main` (screenshots side by side) and
   the console shows no error.

Any row not driven reads NOT DONE.

## Director follow-ups

- `FrontendUI/components-map-pages.md`: `GameCard` gains `footer`; the
  Schedule page's cards and the game page gain their prediction lines; a row
  for `features/predictions/GameForecast` and `schedule.tsx`.
- `FrontendUI/components-sports.md`: a new "Our prediction" section (the
  wording, the bar's tokens and forced-colours rule, abbreviations visible,
  full names in accessible names, no margin, no team colours).
- `FrontendUI/accessibility.md`: no new statement needed; A7 gains "the
  forecast's figures are text; the bar is aria-hidden".
- `frontend/scripts/axe-check.cjs`: add `/schedule` to its page list (it is
  not a unit-writable path).
- Fold `FRONTEND-062.ts` into `BASE` after merge.

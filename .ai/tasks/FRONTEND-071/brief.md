# FRONTEND-071: Stats › Records › Historical (F7, F8, F9, F10)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md`, all four approved ("I will validate this choice
further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`, and
`backend-testing` for the one backend file.

## Why

- **F7:** "Most points in a game" and "Most championships" each appear twice
  on Top records, told apart only by the small category line.
- **F8:** 16 cards × 3 holders is 130 figures in one panel, and the page is
  4,989 px tall at 360.
- **F9:** a record level is 100 rows of 30 px with two small links each.
- **F10:** two pill bars share one row, both look selected, and the view bar
  moves between views.

## Design, settled from the code

- **Titles live in the backend.** The titles are literals in `records.py`'s
  definitions (`_r(id, title, …)`). They are not stored in the database or in
  `openapi.json`, and the frontend renders `record.title` verbatim
  (`RecordsLevel.tsx`, `RecordLevel.tsx` `RecordTitle`). So F7 is four
  strings and a test.
  - No backend test pins a title today (checked).
  - The frontend fixtures in `test/records.ts` (`:161`, `:472`, `:605`,
    `:1369`) hold the old titles as fixture data, and
    `RecordLevel.test.tsx:162` and `:191` assert them. The frontend has no
    title logic, so leave them. They are fixtures, not a contract with the
    API.
- **Records search** matches title words and each record's terms. "Titles"
  and "championships" are both in `_TITLES` (`records.py:865`), so searches
  keep working. The spec's search test proves it.
- **F9 keeps a table.** A ranked record list is a comparison, so it keeps
  `caption` and `th scope`, which also keeps `RecordValues.test.tsx`'s list
  tests valid. It uses FRONTEND-070's table-row `StatRow`: the holder cell's
  control is stretched over the row.
- **F10 moves the existing bar.** `RecordsTab` already receives the view bar
  as a render prop (`(viewBar) => …`). It renders it first instead of passing
  it down as `barEnd`, so `RecordsLevel`'s `barEnd` prop and the Seasonal
  `SegmentedRow` `end` go away.

## Defaults chosen by the Director

- **The F9 muted line** has no home or away: `RecordGameOut` has
  `opponent_abbreviation` and no side. So it reads "GSW · against LAL ·
  3 Dec 2024".
- **The F9 row target** comes from the record's kind, as the finding says:
  game, else player, else team.
- **"Show all 100"** uses the count the API sent, and expanded it reads
  "Show fewer". Ten is the finding's default.
- **F8's ties:** the holder alone, plus the muted "N more" when others share
  the record. The finding's "holder only" is kept, and no tie is hidden.
- **F10's order on Historical:** view bar, navigator heading, group bar,
  search, cards. The finding says the view bar comes "above search or the
  season select" and the group bar "on its own row under it". The record
  level still has no group bar, since the finding doesn't add one there.
- **Other repeated titles stay as they are.** 13 more pairs repeat across the
  Team and Player tabs ("Most threes in a game", and others). They are never
  on one screen together: each tab shows one group. The finding names the
  four on Top records only. This is a candidate for the next review, not this
  diff.

## Tests

New files:

- `backend/tests/events/test_record_titles.py`;
- `features/stats/top-records-holder.test.tsx`;
- `features/stats/record-level-rows.test.tsx`;
- `features/stats/records-bars.test.tsx`.

The old-design tests to rewrite are listed in the spec. Keep their other
assertions.

## Traps

- **The backend test commit is red only for the titles.** Run the backend
  suite in `backend-test`, not just the new file. Search tests in
  `test_records.py` must stay green.
- **`StatCard`'s `.holder` room** is sized for three entries (`--entries`).
  On Top records, hold one entry's room, or the cards keep their old height
  and F8 gains nothing at 360.
- **Unhandled requests fail tests.** "Show all" asks nothing: the list read
  already holds every entry.
- **Focus on open.** Opening a record moves focus to its heading
  (`RecordLevel.test.tsx:182`). Keep it.

## Browser pass

The ui-dev loop on `/stats/records`, `?group=player` and a record level, at
1280 and 360. The record level was NOT DONE at 360 in the review, so measure
it before and after. Then keyboard, 200 % zoom, forced colours and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `RecordsLevel`, `RecordLevel` and
  `RecordsTab` rows.

# FRONTEND-076: an empty Points board (F21)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md` F21, approved ("I will validate this choice
further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`. This is a small
unit.

## Why

With nobody at 15 settled picks yet, Points shows a table whose only row is
"Our prediction if it picked every game, 10, 1–0, 100%". Beat the model, in
the same state, says "No one has qualified for this board yet." An empty
board reads as broken, or as if the model is the only player.

## Design, settled from the code

`BoardRead` already has every input. `entries` is empty, `last.next_before_rank`
is null (so `ghostPlace` put the ghost at index 0), and `first.model_row`
holds the figures. The change is the condition that draws the table, plus one
muted line. `RankingsPage.module.css` has a muted style for the minimum line
(`styles.minimum`) to reuse or mirror.

## Defaults chosen by the Director

- The sentence ends with a full stop. The finding's quote has none, but it
  is a sentence on its own line.
- Following gets the same treatment, with its own empty text: the finding
  names Points, not a scope.
- A signed-in, unqualified viewer still sees their pinned row in a table,
  since that row is their own figure. The ghost row leaves that table too, so
  the model is never the only ranked-looking row.
- The model sentence shows only when there are no entries. With entries, the
  ghost row stays where FRONTEND-065 put it.

## Tests

`features/predictions/rankings-empty.test.tsx`, with fixtures added to
`test/rankings.ts`:

- an empty global board with a model row;
- the same on Following;
- a member with `me` and no entries;
- 1 point.

## Traps

- **Paging.** Entries are empty only when the first page is empty. A later
  page can't make them empty again, but check `next_before_rank` before
  deciding the board is empty, as `ghostPlace` does.
- **Unhandled requests fail tests**, so stub the leaderboard read per test, as
  the existing file does (`always(...)`).

## Browser pass

`/rankings` at 1280 and 360, as a guest, on Points (Global and Following) and
Beat the model. Signed in was NOT DONE in the review, so the Director checks
the own-row case once.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `RankingsPage` row's empty state.

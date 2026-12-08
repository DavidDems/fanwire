# FRONTEND-078: the feed's previews and the post card's hover (F24, F25)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md` F24 and F25, both approved ("I will validate this
choice further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`. ADR 0050 amends
"dense" for stats only, and `direction.md`'s "Dense" still applies to post
cards, so keep the card's spacing as it is.

## Why

- **F24:** a player-game preview shows seven figures, which wrap to three
  lines at 360. A game preview holds a 12 px period table. The preview is
  bigger than most posts' text, and its headline is an underlined link.
- **F25:** a click on a post card's surface opens the thread, but nothing on
  hover says so.

## Design, settled from the code

- **The box link is the record card's pattern:** the existing headline link,
  stretched. Each preview already has exactly one link (`previews.test.tsx`
  "has one link"), so nothing new is focusable.
- **The preview hovers to `--color-surface`.** It already sits on
  `--color-surface-muted` (`Previews.module.css` `.preview`). The card's new
  hover fill is that same colour, so a preview that also went muted would
  vanish into the card. Inverting the preview's fill and strengthening its
  border keeps the two states apart. The preview's headline becomes
  `--color-text`: it sits on a muted fill, where dark `--color-link` fails.
- **`PeriodScores` is deleted,** not just unused. It is a lazy chunk with one
  caller, and the bundle test fails on an output nobody declares, so the
  budget file lists it as removed.
- **F25 is CSS only.** `useOpenThreadOnClick` already does the work. The
  timestamp link stays the keyboard path, as the finding says, so the card
  gains no `tabindex` and no role.

## Defaults chosen by the Director

- **The career preview** also drops to PTS, REB and AST. The finding's title
  is "stats previews show seven figures", and its "touches" list names
  `PlayerCareerPreview`. Its proposal words only the game line, and the human
  may prefer a different career set.
- The quoted original inside a card gets the same hover. It is a second
  surface with its own thread click (`QuotedOriginal`).
- `PickPreview` (FRONTEND-068) has no link (its game is plain text, ADR 0049
  item 7), so it gets no stretched link, only the shared box look.

## Tests

New files:

- `features/feed/preview-figures.test.tsx`;
- `features/feed/preview-box-css.test.ts`;
- `features/feed/post-hover-css.test.ts`.

`previews.test.tsx`'s period-table, shooting and career-average cases change.
Its link, label, DNP and repost cases stay.

## Traps

- **The feed is in the entry.** Removing the lazy `PeriodScores` import
  shrinks the entry a little. Declare the measured number.
- **Feed isolation:** no import from `features/games` or `players`, so the
  previews keep their own `format.ts` helpers.
- **A link inside a hovered card.** The post text's game mentions are
  underlined prose links (FRONTEND-069). On the card's hover fill they must
  switch to `--color-text`. This is the `accessibility.md` rule the finding's
  fill would otherwise break, and the Director reports it as a FrontendUI
  conflict to confirm.
- **`event.defaultPrevented`.** A stretched preview link sits inside the card.
  A click on it is the link's (the card's handler ignores `a`), and
  `open-thread.test.tsx` proves it.

## Browser pass

`/` at 1280 and 360, light and dark, with a game, a player-game and a career
preview on screen. Check a post with a game mention under hover, then
keyboard (one stop per preview), forced colours and axe. Signed-in feed
states were NOT DONE in the review.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-posts.md`: the preview rows and `PostNode`'s
  hover.
- `FrontendUI/accessibility.md` implementer notes: links inside a hovered
  post card turn `--color-text` (see the conflict in the Director's report).

# FRONTEND-075: the Schedule's community line (F20)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md` F20, approved ("I will validate this choice
further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`. This is a small
unit.

## Why

Every locked or final game reads "100 % of fans picked X", which most likely
means one or two picks. It reads as unanimous fan opinion, and every game
looks the same.

## Design, settled from the code

- **The API already has the count.** `CommunitySplitOut` is
  `{home_share, away_share, picks}`, and `CommunityLine` already reads `picks`
  to hide a zero (`PickControl.tsx:238`). No backend change and no schema
  regeneration.
- **The words are a pure function** beside `communitySplit` and `percentText`
  in `figures.ts`, so each case is a one-line test, as FRONTEND-068 did with
  `picksSettledText`.
- **Percent formatting stays the house form,** "64 %" with a space
  (`percentText`), which the finding's own example also uses.

## Defaults chosen by the Director

- **Under 10, the count is the larger side's**, `round(picks × share)`. The
  finding gives "2 fans picked BOS" without saying whether the other side had
  any. With 3 picks split 2–1 this reads "2 fans picked BOS", which is true.
  Naming the minority too ("2 fans picked BOS, 1 picked NYK") is an option
  for the human.
- **Ties:** "52 fans split 50–50" at 10 or more (the old "Fans split 50–50"
  plus the count), and "2 fans split 1–1" under 10, so a tie never shows a
  percentage of a handful.
- The threshold is exactly the finding's: under 10 picks.

## Tests

`features/predictions/community-text.test.ts` (pure):

- 52 picks at 64 %;
- the away side larger;
- 50–50 at 52;
- 9 picks;
- 1 pick;
- 3 picks split 2–1;
- 2 picks split 1–1;
- null and 0.

`schedule-picks.test.tsx`'s three community tests change their expected text
only.

## Traps

- **The shares are rounded by the API** (`0.6449`). Count from `picks × share`
  with `Math.round`, never by floor.
- **Signed-in states were NOT DONE in the review.** A signed-in viewer's own
  pick shows on the same card, so check that the line still reads beside it.

## Browser pass

`/schedule` at 1280 and 360, Yesterday's finals and a locked game, as a guest
and signed in.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the Schedule card's community line
  wording, if it is quoted there.
- `wiki/GeneralContext/Architecture/business-rules.md`, if it words the
  community split.

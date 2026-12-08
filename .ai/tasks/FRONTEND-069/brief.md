# FRONTEND-069: links without underlines (F1)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

Track 51's first unit, from `TODO/03-ui-review.md` F1, approved by the human:
"no underline on any standalone link, some links get an icon to make the link
evident, the rest should be an intuitive click on the general component, keep
underlined links located inside sentences." ADR 0050 items 4 and 5. Mode
`hand`. Load the `ui-dev` skill (`.claude/skills/ui-dev/SKILL.md`) with
`frontend-unit`; the spec validator only accepts `.ai/skills/` names, so it
is not in `required_skills`.

## Why

`base.css` underlines every `<a>`. The sweep counted 30 underlined team names
in standings, 33 player names on Seasonal leaders, 50 dates in a game log and
about 200 on a record level. Every later unit of the track builds rows and
cards on top of a link rule that no longer underlines, so this unit goes first
and touches `base.css` alone (ui-dev: "the global `a` rule changes once").

## Design, settled from the code

- **`:where()` for the base link rule.** `base.css` loads after module CSS in
  the build (`0x08a-frontend-shell.md`, `SearchInput`'s two-class rule). A
  plain `a:hover { text-decoration: underline }` would beat a row's
  `.row a:hover` of equal weight. Zero-specificity `:where()` rules, as the
  native button rule already uses, let every module class win.
- **Prose opts in.** An element rule can't tell prose from a standalone link:
  "How accurate is this?" and "Search for a player" each sit alone in a `<p>`.
  So the prose contexts keep the underline through their own module class.
  The ones found in the code are listed in the spec: post text, notification
  sentences, and the two predictions empty-state sentences. The search found
  no help or hint line that holds a link today.
- **The chevron reuses an icon.** `icons/index.tsx` pins its count ("twenty
  Lucide icons in all", `icons.test.tsx`). `Dialog` already turns
  `ChevronDownIcon` to make a Back arrow (`frontend/src/components/ui/Dialog.module.css:91`).
  `LinkChevron` turns it the other way: no new icon, no new dependency, and
  `FRONTEND-070`'s stat row reuses it.

## Defaults chosen by the Director

- **Which links get a chevron** (the human: "some links get an icon"):
  - Text actions that lead to another view and stand alone: "View all",
    "How accurate is this?", "Sign in to pick", "Sign in to reply",
    "Rankings", "All your picks", "Show all", and the not-found pages' way
    back.
  - Not names inside tables, breadcrumbs, headings, auth helper links or
    usernames. Those become whole-row hit areas in later units, or read as
    links by their colour and place.
- **No underline on hover or focus either** (the Director's amendment, from
  ADR 0052 note A: "no underline on any standalone link"). A standalone link's
  cue is its colour, its chevron where it has one, and the global focus ring;
  rows and cards later get their shape and hover fill. Links inside
  sentences keep the underline at rest, on hover and on focus.
- "How accurate is this? →" swaps its text arrow for the chevron, so every
  such link has one look.
- The picker's `.level` button and the navigator's `.control` button read as
  links. They lose the underline too: F1 says "any standalone link".

## Tests

- `styles/links.test.ts` (static, `test/css.ts`):
  - the `:where(a)` rules;
  - no underline on `:hover` or `:focus-visible` for a bare `a`;
  - no bare-`a` underline at rest;
  - each prose class's underline;
  - `.control` and `.level` set `text-decoration: none`.
- `components/ui/LinkChevron.test.tsx`.
- `components/ui/prose-links.test.tsx`: the classes are on the right links,
  and not on the `picks_settled` link.
- `components/ui/standalone-links.test.tsx`: each chevron link's name is
  unchanged and it holds one hidden svg. Use the existing fixtures
  (`test/records.ts`, `test/leader-boards.ts`, `test/predictions.ts`,
  `test/thread.ts`, `test/search.ts`).

## Traps

- **Accessible names must not change.** `GameForecast.test.tsx:182-191`
  finds "How accurate is this?" by name and strips "→". A chevron svg is
  `aria-hidden`, so the name holds.
- **Don't touch `base.test.ts` or `forced-colors.test.ts`.** Both are
  forbidden paths. Forced colours draw links in LinkText.
- **The `picks_settled` link is the row's whole text**, so it is standalone:
  `measure.js` would flag it if it were underlined. The other notification
  rows are sentences.
- **Dark `--color-link` never sits on `--color-surface-muted`**
  (`accessibility.md`, implementer notes). This unit adds no hover fill.

## Browser pass

The ui-dev loop: measure before and after at 1280 and 360, in light. Then
dark, keyboard (the focus ring on each chevron link), forced colours, and
axe. A dispatched worker has no browser, so the Director measures at review.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components.md` §1: base.css's link default is now no underline,
  with the prose classes listed.
- `FrontendUI/components-shared.md` §2: a `LinkChevron` row.
- `FrontendUI/accessibility.md`: standalone links carry no underline (colour,
  chevron or shape, and the focus ring); the prose underline rule.

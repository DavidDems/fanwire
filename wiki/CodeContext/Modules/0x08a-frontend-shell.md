---
type: reference
---

# 0x08a — Frontend: shell, look and feel, build and test harness

**Agent-facing.** Part of [[0x08-frontend]] (index, cross-cutting contracts).

## Look and feel

**Specified in [`wiki/CodeContext/FrontendUI/`](../FrontendUI/index.md)** (2026-10-06) and built.
`src/styles/tokens.css` and `base.css` (`UI-001`) are imported once from
`main.tsx`; `src/styles/tokens.test.ts` recomputes every contrast pair from the
file, unrounded. The rest: CSS Modules plus one global token stylesheet and the system font
stack, built by a Director PR (`D1`, `index.html` and the brand files) and
eight styling units. The `0x08` files stay the
record of what the frontend *does*; how it looks is recorded there, not here. A
styling unit that changes behaviour (for example "No replies yet.") records
that here as usual.

### Soft-filled controls and the shared primitives (`UI-010`)

- **Every text-like `input`, `select` and `textarea` is soft filled, from
  `base.css` alone.** No border; the `--color-field` fill; `--radius-lg`
  (12 px); 48 px tall when single-line. No feature CSS changed: every form
  takes the style through the element rule, as before. The fill is under
  3:1 against the page and the card in both themes, so a 1 px
  `--color-border-strong` bottom rule (an inset `box-shadow`) is drawn in
  every state (WCAG 1.4.11, `tokens.test.ts` measures it).
- **Focus moves nothing.** `:focus` only changes the fill to
  `--color-field-focus`; the ring is still the global `:focus-visible`
  outline. No focus rule sets a border, padding or size (`base.test.ts`).
- **Invalid is a ring, not a border.** The controls' `[aria-invalid="true"]`
  adds a 2 px `--color-danger` shadow ring beside the bottom rule. The old
  bare `[aria-invalid] { border-color }` is gone, so a checkbox marked invalid
  gets nothing from it. The field's message (`Field`) is unchanged.
- **Forced colors (`accessibility.md` A20).** Shadows are dropped there, so
  under `@media (forced-colors: active)` the bottom rule is a real border, the
  invalid ring an outline (focus still wins), `SegmentedTabs`' selected tab is
  underlined and `FloatingButton` has a 2 px edge (`styles/forced-colors.test.ts`).
- **No CSS file has `url(` or `@import`**, so styling makes no request; the
  select's chevron is two `linear-gradient`s (`base.test.ts`). The
  placeholder is `--color-text-muted` at full opacity, the colour the
  contrast test measures.
- **`SearchInput`** wraps `Field` and an `input type="search"` with a leading
  `aria-hidden` `SearchIcon`. `SearchBar` uses it: the label, `name="q"`, the
  100 cap and `role="search"` are unchanged. Its text-padding rule is two
  classes deep because `base.css` loads after module CSS in the build. An
  optional `action` (`FRONTEND-053`) renders after the icon's wrapper inside
  `Field`'s row layout, so the box takes the room and the action keeps its
  width. `SearchBar` passes its Search button as the action: the box and the
  button sit in one row in the box's `Field` root, still the form's submit
  inside `role="search"`, and `Search.module.css` has no `.bar` rules.
- **`SegmentedTabs`** is an in-page ARIA `tablist` (automatic activation,
  roving tab stop, ids from `useId`). `Tabs` stays the route tabs.
  **`FloatingButton`** is the 56 px fixed action, a `Link` or a button,
  with a required `aria-label`. Both have callers: `SegmentedTabs` in the
  stats navigator, Records, the game page, history and the stats picker;
  `FloatingButton` is compose's + in `AppLayout`.
- **No runtime styling work** in the three primitives or `FormField`: no
  listeners, observers, `matchMedia`, `requestAnimationFrame` or
  `useLayoutEffect` (`components/ui/ui-css.test.ts`).
- **The bundle has a budget test**, `src/test/bundle-budget.test.ts`. It
  runs Vite's `build()` in vitest and pins the entry JS (`BASE` in
  `src/test/bundle-budget.ts`: 147.2 kB gzip, 467.0 kB raw on vite 8 and
  React 19, never past `ENTRY_JS_RAW_HARD_MAX`, 560.3 kB raw), the entry CSS (7.49 kB gzip, `index.css` plus
  `InlineAlert.css`), every other chunk to within
  0.1 kB of its recorded size (and no new one), and no file of 500,000 bytes.
  **The same build must hold no bare Node `global`**: the Cognito SDK's
  `buffer` polyfill reads it, browsers lack it, and jsdom defines it, so only
  the built code shows it. Rolldown (vite 8) stopped rewriting it and the
  live site rendered blank; `vite.config.ts`'s top-level `define` maps it to
  `globalThis`.
  **The entry is the entry chunk plus every chunk it imports statically**
  (`entryClosure`, FRONTEND-046): Rolldown (vite 8) splits the entry into
  chunks `index.html` preloads, so they are summed as the entry, never named
  as lazy outputs; on vite 7 it is the entry chunk alone. **A unit that adds
  or grows a lazy chunk declares it in `src/test/bundle-budgets/<UNIT>.ts`,
  in its test commit, with the reason** (brief 20, R1, R12). A unit grows
  the entry by at most 1 kB gzip, **except a dependency major**: a unit file
  that names the major and its decision (`dependencyMajor`, "ADR NNNN") may
  declare more, and its raw growth lifts the raw cap by as much
  (FRONTEND-047). React 19 was the first (+23.4 kB gzip, all `react-dom` 19's);
  its fold reset the cap from 480 kB to the measured entry plus 1% ([ADR 0041](../../GeneralContext/Decisions/0041-react-19-entry-budget.md)). `/search` stays in the
  entry: `SearchPage` shares its code with the home page's search rail, and
  lazy-loading it made the entry larger.
- **The react-hooks 7 rules hold on React 18 and 19** (FRONTEND-047): no ref
  read or written while rendering, no module variable reassigned, no
  synchronous `setState` in an effect body. A reset on a prop change keeps the
  previous value in state and sets during render (`AuthProvider`'s service,
  `MediaWidget`'s reset count, `AppLayout`'s finishing deletion), and a ref
  the effects read is kept current by an effect (`useCardReady`). No
  `eslint-disable` for a react-hooks rule.

### Links without underlines (`FRONTEND-069`, UI review F1)

- **No standalone link is underlined**, at rest, on hover or on focus
  ([ADR 0052](../../GeneralContext/Decisions/0052-ui-review-verdicts.md)
  note A). `base.css`'s link rules are `:where(a)` (`--color-link`,
  `text-decoration: none`, the 1 px thickness and offset a prose underline
  draws with) and `:where(a):hover` (2 px thickness, no line of its own):
  zero specificity, so every module class wins whatever the bundle order.
  A standalone link's cue is its colour, a chevron where it has one, and the
  global `:focus-visible` ring, which no link rule removes
  (`styles/links.test.ts`).
- **Links inside sentences keep the underline** through their own module
  class (`text-decoration-line: underline`, so on hover and focus too):
  `PostNode.module.css` `.text a` (a post's game mentions),
  `Notifications.module.css` `.actor` and `.sentenceLink` (the actor and
  "your post" in the follow, like, reply and repost sentences; not the
  `picks_settled` link, the row's whole text), `PicksThisWeek.module.css`
  `.count a` ("Pick a game") and `YourPicks.module.css` `.sentenceLink`
  ("Schedule" in the empty state). A new link inside running text needs such
  a class.
- **`components/ui/LinkChevron`** ends a standalone text action: lucide's
  `ChevronDownIcon` at 16 px, `aria-hidden`, turned `rotate(-90deg)` with
  `flex: none`, in `currentColor` (no new icon). It sits after the text, so
  the accessible name is unchanged. On: a record card's and a leader card's
  View all, How accurate is this? (its text arrow gone), Sign in to pick,
  Sign in to reply, the rail card's Rankings and All your picks, the search
  rail's Show all, and the game and player not-found pages' way back.
- **The level controls that read as links** (`StatsNav.module.css`
  `.control`, `StatsPicker.module.css` `.level`) set `text-decoration: none`.
  Names in tables, breadcrumbs, headings, usernames and auth helper links get
  no chevron: their cue is the link colour until the row and card units
  (FRONTEND-070 to 079) give them a shape.
- **`components/ui/StatRow`** (`FRONTEND-070`, UI review F2) is the shared
  stat row, table form: a `tr` with `StatRow.module.css`'s `.row`
  (`position: relative`; `th` and `td` `height: 3rem`, `3.5rem` with
  `.tall` for a muted second line; figure cells right-aligned in
  `tabular-nums`). The row header's one control, an `a` or a `button`, is
  `--color-text` with no underline in every state, and its `::after`
  (`position: absolute; inset: 0`) makes the whole row its hit area and one
  tab stop; `:hover` and `:focus-within` fill the row with
  `--color-surface-muted`; focus is base.css's ring. A last cell holds
  `LinkChevron`; the header row ends in an empty cell to match. A row with
  no control can take `.row` for the same look. Used by the standings.
- **`components/ui/ExpandToggle`** (`FRONTEND-070`) is the one expand
  control: a controlled `Button` `ghost` `sm` (`expanded`, `onToggle`,
  `controls`, `collapsedLabel`, `expandedLabel`) with `aria-expanded` and
  `aria-controls`, labelled for its state. A press flips the caller's state
  only: focus stays, nothing scrolls or animates. "More stats" on the
  standings, "Show all N games" on a team level.

### Team icons (`FRONTEND-031`)

- **`components/ui/TeamIcon`** takes `abbreviation` (the stored one, BOS),
  `size` (`sm` 32 px, `lg` 64 px) and an optional `label`: with it the icon is
  `role="img"` named by it, without it `aria-hidden` (the team is adjacent
  text). It draws the abbreviation in black on the inner colour inside the
  outer ring, text and CSS only. An unknown or null abbreviation gets the
  neutral form, no team colours.
- **`lib/teamColors.ts`** is the data: `INNER_COLORS` (8) and `OUTER_COLORS`
  (5) as ordered `{key, name}` lists, `TEAM_COLORS` (one pair per team) and
  `teamColors()` (the pair, or null). Keys name the `--team-inner-*` /
  `--team-outer-*` tokens in `tokens.css`, fixed across themes. `USERS-005`'s
  avatar picker reads the two lists, so they stay exported and in order; it
  also exports their key types (`InnerColorKey`, `OuterColorKey`, read off the
  lists), `Palette<K>` (a list whose element type names its keys while a key
  read off it stays a string) and `paletteEntries()` (the entries, keys
  typed). The shell's account button shows the member's avatar colours.
- **Where:** standings (`SeasonLevel`), `TeamLevel` and the team level's
  heading in `StatsNavigator`, `TeamSearch`, the `GamePage` header,
  `BoxScore` headings, team records only in `RecordLevel`/`RecordsLevel`,
  the feed's `GamePreview` and `PlayerGamePreview`, `StatsPicker` rows,
  `RecentGames` cards, and
  `PlayerPage`'s "Team" fact (the last team of the newest season line).
  Dense opponent cells stay text. Nothing reads `TeamOut.logo_url`.

## Build facts the frontend depends on

None lives in `frontend/`:

- **CI enforces the contract.** The `openapi-drift` job in
  `.github/workflows/test-agent.yml` regenerates `backend/openapi.json`, then
  regenerates `src/api/schema.d.ts` from that fresh export, and fails if either
  committed file differs. It runs on any backend or frontend change and is part
  of the required `gate` check. A unit that changes a route must commit both
  regenerated files.

- **`backend/openapi.json` is pinned to LF** in `.gitattributes`. It is compared
  byte-for-byte against a fresh export, and `core.autocrlf=true` on Windows
  checked it out as CRLF — 2429 carriage returns, the drift gate red on a clean
  clone where nothing was wrong.
- **`docker/backend.Dockerfile`'s `test` stage copies `scripts/` and the
  committed schema.** Without them that suite passes locally and fails in CI,
  reporting a missing file rather than the missing `COPY`. The `jso[n]` glob is
  deliberate — see the comment there.

## Test harness facts

These exist so a test can use an ordinary static `import` of the thing it tests,
and an ordinary `FormData` to upload a file. Each was found by a test that passed
locally and could not pass in `frontend-test`, which is the same shape as the two
build facts above. `src/test/harness.test.ts` pins them, so none is a rule
anybody has to remember:

- **`vite.config.ts`'s `test.env` supplies all five `VITE_*` values.**
  `config.ts` throws at module load on a missing one, and `.dockerignore`
  excludes `**/.env.*` — so the container and CI have no env file, while a
  developer's machine has `.env.local` and hides the failure. `test.env` also
  outranks `.env.local` (`.env.[mode]` beats `.env.local`), so a test run reads
  the same fake pool id everywhere and the real dev pool is never reachable
  from a test.
- **`setupTests.ts` calls `server.listen()` at module scope, not in
  `beforeAll`.** `openapi-fetch`'s `createClient` captures `globalThis.fetch`
  when it is constructed, and `api/client.ts` constructs `apiClient` at module
  load. A setup file's `beforeAll` runs *after* the test file's whole import
  graph, so listening from a hook left every statically imported `apiClient`
  holding the unpatched fetch: its requests left for the real network and
  failed as `ECONNREFUSED`, with nothing pointing at msw.
- **`setupTests.ts` gives jsdom's `Blob` the readers it does not implement** —
  `arrayBuffer()`, `text()` and `stream()`, built on the `FileReader` jsdom does
  provide, and installed only when absent so a future jsdom wins over the patch.
  jsdom stops at `slice`, `size` and `type`, and every path that serializes a
  body containing a file reaches for one of the three — so without them a
  `FormData` carrying a `File` cannot be sent from a test and a handler cannot
  read one back. **It has to live in the setup file**: the body is serialized by
  the runtime, long after any per-test setup, so no fixture can reach it, which
  is why `FRONTEND-004` could not fix it from inside its own permitted paths.
  On a developer's Node
  22 the failure survives; on the Node 20 in `docker/frontend.Dockerfile` and CI it throws
  `AssertionError [ERR_ASSERTION]: false == true` from inside msw's handler
  lookup, so the test fails as an empty recording, points nowhere near the cause,
  and does so only in the container. Neither the multipart encoding nor Node 20
  is at fault — that same body parses under both versions with plain undici; it
  is the jsdom interaction.
  `MediaWidget` builds an ordinary
  `FormData` and `src/test/compose.ts` reads it back with `request.formData()`.
  An upload is written the plain way here.
- **`src/test/form-data-file-names.ts` keeps a file's name across Vitest 4's
  jsdom/Node bridge**. Under Vitest 4, `FormData`, `File` and `Blob`
  are jsdom's while `Request` and `fetch` are Node's, and Vitest converts a
  jsdom `FormData` into a Node one by appending each file as a bare `Blob`, so
  every upload reached msw named `blob`. The module wraps the global `Request`
  and does the conversion itself, names included; `setupTests.ts` imports it
  **before** msw, which builds its `Request` from the global. It reads the
  bytes the way Vitest's own bridge does, because a request body is built
  synchronously: jsdom keeps them as `_bytes` behind a private field that only
  its generated `implForWrapper` reaches, and `bytesOf` reads that one path,
  throwing on anything that is not a jsdom `Blob`. `harness.test.ts` and
  `MediaWidget.test.tsx` pin it. Vitest 5 has the
  same bridge, so this stays until upstream keeps file names.
- **The harness carries three things for Node 24 and later** (`FRONTEND-025`).
  undici 7 builds each multipart part with the global `File`, jsdom's, then
  asserts `instanceof` against the `File` it loaded with, Node's, so
  `setupTests.ts` makes jsdom's `Blob.prototype` inherit from Node's
  `File.prototype`. That is after the reader shims, or Node's readers look
  present and the shims stand down, and only when `globalThis.jsdom` is defined,
  because under `@vitest-environment node` the chain would be a cycle. undici
  also rewraps a part given a filename or a bare `Blob` through that same global,
  which turns the body into the 13 bytes of `[object File]`, so
  `form-data-file-names.ts` always appends an already named Node `File` with no
  third argument. Node 26 defines a global `localStorage` that is `undefined`
  without `--localstorage-file`, and Vitest copies a jsdom key only when the
  global lacks it, so `setupTests.ts` copies jsdom's storage over a global that is
  `undefined`. Node 20 rejects that flag, so it cannot be the fix.
- **`setupTests.ts` listens with `onUnhandledFrame: "error"`**, msw 3's key.
  Without it an unhandled request only warns, so a component stuck in its
  loading state passes the assertion about that loading state.
- **A test-only author rule, `[popover] { display: block }`**, is appended to
  the document by `setupTests.ts` (`FRONTEND-045`). jsdom 31's default
  stylesheet hides `[popover]:not(:popover-open)`, and jsdom implements no
  `showPopover()`, so an open `Menu` list was missing from every role query.
  An author rule outranks a user-agent one whatever its specificity. The
  browser opens the popover for real; no production CSS changes.
- **A test that holds an element across a re-mount reads a detached copy.**
  Recovering on `/compose` inside `ComposeModal`'s 500 ms grace unmounts the
  dialog until the composer's chunk arrives, so `deactivated.test.tsx` finds
  the Compose dialog *after* recovery. It surfaced on msw 3, where a warm
  earlier test makes the recovery land at about 90 ms.
- **`tsconfig.app.json` lists `vite/client` and `node` in `types` explicitly.**
  Vitest 4's `vitest/globals` does not pull them in, and without them the
  disk-reading tests (`node:fs`, `process.cwd()`) and CSS/SVG imports do not
  type-check.

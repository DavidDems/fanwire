---
type: reference
---

# FrontendUI — index

**Agent-facing.** The look-and-feel reference the frontend was styled
from, and that any later frontend unit follows: colour and identity,
direction, tokens, typography, layout, components, accessibility and
verification. `layout.md` and the `components` parts describe the app as it
is. What is left is in `TODO/02-backlog.md`.

## Precedence

The human's look-and-feel and brand decisions are ADRs 0010–0018 in
`wiki/GeneralContext/Decisions/` (listed below). These are inputs to every
file in this folder: a page here that contradicts one of them is wrong, not
the ADR. Only the human changes a decision; an agent that thinks one should
change says so in its PR and asks.
`wiki/CodeContext/Standards/design-principles.md` and these pages outrank the
`ui-design` skill ([ADR 0012](../../GeneralContext/Decisions/0012-ui-design-skill-precedence.md)). The project's own `ui-evaluator` and `ui-dev`
skills (`.claude/skills/`) rank below these pages and above `ui-design`
([ADR 0050](../../GeneralContext/Decisions/0050-stats-presentation.md)).

## Which file answers which question

| File | What it holds |
|---|---|
| Decisions: ADR 0010–0018, 0043 and 0050 | The human's decisions, dated; one ADR each (list below this table). They outrank every page here. |
| [`direction.md`](direction.md) | The personality ("scoreboard-crisp, calm, dense"), what it borrows from, what fanwire is not, the fan moments to design for, principles in priority order. |
| [`tokens.md`](tokens.md) | Every token with its value, light and dark: brand primitives, neutral ramp, semantic colours, type, space, radius, elevation, motion, breakpoints, z-index, team colours. |
| [`tokens-contrast.md`](tokens-contrast.md) | The measured contrast of every pair used, the banned pairs, and each chromatic token's distance from team colours (`tokens.md` §5 to `tokens.md` §7). |
| [`tokens-check.md`](tokens-check.md) | How to re-run the scripts behind the numbers in `tokens.md` and `tokens-contrast.md` (`brand/tools/`), and the constraints a new value must meet. Only for someone proposing a colour change. |
| [`typography.md`](typography.md) | The system font stack and why, the scale, weights, tabular figures, the look-alike-username cost, and how `fanwire` is written. |
| [`layout.md`](layout.md) | The shell (header, bottom tab bar, skip link, brand link), the content column, breakpoints, one template per route, the thread's reply list. |
| [`components.md`](components.md) | Where styles live, what needs a Director PR, and the index of the four component parts. |
| [`components-shared.md`](components-shared.md) | The shared components with variants, states and props as built, what is deliberately not built, and the icons. |
| [`components-sports.md`](components-sports.md) | Game state, team identity and `TeamIcon`, mentions in posts. |
| [`components-map-pages.md`](components-map-pages.md) | The map from the shell, routes, search, games, schedule, stats and player views to what they use. |
| [`components-map-posts.md`](components-map-posts.md) | The map from `FormField`, auth, feed, posts, threads, compose, notifications, profile, account settings and history to what they use. |
| [`accessibility.md`](accessibility.md) | WCAG 2.2 AA as numbered, testable statements (A1–A20), each tagged with how it's checked. |
| [`verification.md`](verification.md) | What jsdom can and can't show (measured), what tests assert, the no-snapshot rule, how a unit fails first. |
| [`verification-browser.md`](verification-browser.md) | The browser checks: Playwright MCP, the per-unit checklist and how it's reported, the gates. |
| [`branding.md`](branding.md) | Brand research and how-to: colour verdict, the wire-`f` symbol and the wordmark, the asset checklist with destinations, hazards; the index of its three parts. |
| [`branding-rights.md`](branding-rights.md) | Rights in Canada for an AI-assisted mark, and the free resources with their licences. |
| [`branding-symbol.md`](branding-symbol.md) | Using ChatGPT for the symbol, and the ready-to-paste prompts. |
| [`branding-export.md`](branding-export.md) | Tracing, the master SVGs and exporting the icon set with free tools. |

Decisions:

  - [ADR 0010](../../GeneralContext/Decisions/0010-lowercase-brand-name.md): the brand name is always lowercase; the tagline.
  - [ADR 0011](../../GeneralContext/Decisions/0011-brand-palette.md): the four brand colours and their measured contrast.
  - [ADR 0012](../../GeneralContext/Decisions/0012-ui-design-skill-precedence.md): the `ui-design` skill's provenance and precedence.
  - [ADR 0013](../../GeneralContext/Decisions/0013-brand-mark-and-assets.md): the wire-`f` symbol, the wordmark, the assets and the header wordmark.
  - [ADR 0014](../../GeneralContext/Decisions/0014-look-and-feel.md): direction, CSS Modules, the system font stack, raspberry Live, no logos.
  - [ADR 0015](../../GeneralContext/Decisions/0015-inline-alert-id-prop.md): `InlineAlert` takes an `id`.
  - [ADR 0016](../../GeneralContext/Decisions/0016-team-icons-and-avatar-colours.md): team icons, and avatar colours (built by `USERS-005`).
  - [ADR 0017](../../GeneralContext/Decisions/0017-navigation-and-home-rail.md): the sidebar, the two Search links, the home rail, reply context, no Invite.
  - [ADR 0018](../../GeneralContext/Decisions/0018-ui-adjustments-2026-11-07.md): the adjustments after the track: game view, Recent Games, records, Schedule.
  - [ADR 0043](../../GeneralContext/Decisions/0043-track-5b-answers.md): track 5b: no italics with no exception, the floating + overlap accepted, tidy-ups may change tests.
  - [ADR 0050](../../GeneralContext/Decisions/0050-stats-presentation.md): stats show the minimum first with a way to see more, tall whole-row entries, no underline on standalone links; the `ui-evaluator` → human → `ui-dev` review loop.

## What to hand which unit

Never the whole folder (`AGENTS.md` "Context loading"):

| Unit | Hand it |
|---|---|
| Anyone proposing a palette or token change | [ADR 0011](../../GeneralContext/Decisions/0011-brand-palette.md), `tokens.md`, `tokens-contrast.md`, `tokens-check.md` |
| A UI review sweep | the `ui-evaluator` skill, which names its own reading list |
| A unit from a UI-review track | the `ui-dev` skill with `frontend-unit`; its approved findings; the rows below |
| A later frontend unit (`TODO/02-backlog.md`) | its `layout.md` §3 row, `components-shared.md` §2 "As built", the components map part for its area (`components-map-pages.md` or `components-map-posts.md`), `verification.md`, and `verification-browser.md` for a hand-run browser pass |

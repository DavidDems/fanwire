---
name: ui-dev
description: Build an approved UI-review finding in fanwire's frontend - compartmentalised stats, tall whole-row clickable entries, no link underlines - measured in a browser before and after. Load with frontend-unit for any styling or layout unit from a UI track.
---

# UI dev

You build only the approved findings in your unit's spec, as the human worded
them. A verdict like "approve, but show PTS/REB/AST" replaces the proposal it
answers. Anything else you notice goes in your final message as a candidate
for the next review, not into your diff.

## Precedence

The human's ADRs, starting with [ADR 0050](../../../wiki/GeneralContext/Decisions/0050-stats-presentation.md) and [ADR 0014](../../../wiki/GeneralContext/Decisions/0014-look-and-feel.md), outrank the FrontendUI pages. The
FrontendUI pages outrank this skill, and this skill outranks the vendored
[ui-design skill](../ui-design/SKILL.md) ([ADR 0012](../../../wiki/GeneralContext/Decisions/0012-ui-design-skill-precedence.md)). Read ui-design's
`references/sharp_edges.md` as background only. Its Tailwind regexes and
44 px rule don't apply here. When a finding conflicts with a FrontendUI page,
stop and report the conflict; don't pick a winner.

## Load with it

- [frontend-unit](../../../.ai/skills/frontend-unit/SKILL.md): the code, lint,
  type and test rules every frontend file meets. It wins on anything about
  code.
- [test-driven-development](../test-driven-development/SKILL.md) and
  [verification-before-completion](../verification-before-completion/SKILL.md).
- [references/stats-patterns.md](references/stats-patterns.md): how to build
  each pattern the findings ask for.
- From FrontendUI: your surface's row in the components map
  ([pages](../../../wiki/CodeContext/FrontendUI/components-map-pages.md) or
  [posts](../../../wiki/CodeContext/FrontendUI/components-map-posts.md)),
  [components-shared.md, section 2](../../../wiki/CodeContext/FrontendUI/components-shared.md), [tokens.md](../../../wiki/CodeContext/FrontendUI/tokens.md),
  [accessibility.md](../../../wiki/CodeContext/FrontendUI/accessibility.md) and
  [verification-browser.md](../../../wiki/CodeContext/FrontendUI/verification-browser.md).

## The loop

1. **Measure before.** Open each surface the finding names, at 1280 and 360,
   in light. Screenshot it to `.playwright-mcp/ui-dev/<ID>-before-<width>.png`
   and run the evaluator's
   [measure.js](../ui-evaluator/references/measure.js). Keep the numbers the
   finding cites. If you have no browser (a dispatched worker), say so, and
   the Director measures at review.
2. **Test first**, per `frontend-unit` and `verification.md`. jsdom can prove
   behaviour and structure: which figures render by default, that the "more"
   control is a `button` with `aria-expanded` and reveals the rest, that a
   row is one link with an accessible name, and that no row holds a second
   control. A static read of the `.module.css` can prove the rules: a
   `min-height` token, `text-decoration: none` on a standalone link class, a
   `:focus-visible` ring. It can't prove looks; leave those to step 4.
3. **Build it in the shared place.** If two surfaces need the same row or
   disclosure, it goes in `src/components/` once (`direction.md` principle 4),
   and both use it. Tokens only: no raw colours, `px` font sizes or one-off
   spacing (A2, A9). Keep every role and live region (A15).
4. **Measure after**, with the same surfaces, widths and screenshots as
   `-after-`. Your acceptance is the finding's numbers moving to target:
   `rowsUnderMin` 0, `underlinedStandaloneLinks` 0 and `rowsWithSmallLinkOnly`
   0 on touched surfaces, figures per row at the approved count, and no
   sideways scroll in the default view at 360. Then run the per-unit
   browser checklist in `verification-browser.md`: keyboard, 200 % zoom,
   forced colours, reduced motion and axe.
5. **Report** in the PR: each finding id, the before and after numbers, the
   screenshot paths, and the checklist with NOT DONE where you couldn't check.
   Update the FrontendUI components map row for every component whose
   documented look changed (wiki-update skill).

## Rules that recur in this track

- **Underlines:** remove them from standalone links (rows, cards, list
  entries, headings, nav). Keep them on links inside prose, or meet WCAG 2.2
  SC 1.4.1 another way (3:1 against the text around it plus a non-colour cue
  on hover and focus): ADR 0050 item 5. The global `a` rule in
  `styles/base.css` changes once, in the unit the track assigns it to, and
  never as a side effect of another unit.
- **A row's text is `--color-text`, not `--color-link`.** The link colour on a
  hover fill can fail contrast: dark `--color-link` must never sit on
  `--color-surface-muted` (accessibility.md, implementer notes). The
  affordance is the row's shape, its hover fill and a chevron.
- **Disclosure keeps place.** Opening "more" never moves focus or scroll on
  its own, the control's label says what it does ("More stats" / "Fewer
  stats"), and closing it returns to the default view.
- **No new motion.** Expanding is instant; A8 applies.

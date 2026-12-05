---
type: decision
---

# 0050 - Stats presentation: the minimum first, tall rows, no link underlines, and a review loop

Decision: 2026-12-04, the human (items 1–4), and the Director's defaults
(items 5–7), which the human accepted the same day, to be judged on screen
after the first track. **Amends
[ADR 0014](0014-look-and-feel.md)'s "dense" direction for stats surfaces
only**; every other part of 0014 stands.

## Context

After track 41 the human found the layout and the buttons natural, and the
stats weak: "a lot of the stats on the website take up a lot space and show
too much info", and "underlining text to show that something is clickable
just makes it look ugly." `FrontendUI/direction.md` asked for density
("Cards are compact, metadata sits on one line"), and `styles/base.css`
underlines every `<a>`. Both produced what the human now wants changed.

## Choice

**The human's decisions**

1. **Compartmentalise stats.** Every stats surface shows by default only the
   minimum figures the fan came for, with one clear control to see more.
   Secondary columns, splits and long lists sit behind it.
2. **Tall, readable entries.** A stats list or table row is tall enough that
   each entry reads at a glance, rather than compact agate.
3. **Everything that looks like an entry is clickable.** A row or card that
   leads somewhere is one hit area, not a small link inside it.
4. **No underline as the clickable signal.** Clickable things show it by their
   shape (a row, a card, a chevron, a hover fill), not by underlined text.
   A review loop finds what to change: an agent using the `ui-evaluator` skill
   sweeps the site and writes numbered findings. The human gives a verdict on
   each, the approved ones become a track, and that track is built with the
   `ui-dev` skill.

**The Director's defaults, accepted by the human**

5. **Inline links in prose keep a cue.** A link inside a sentence (a post
   body, a help line) is surrounded by plain text, so WCAG 2.2 SC 1.4.1 needs
   more than colour to mark it. It keeps an underline, or it meets 3:1 against
   the surrounding text and shows a non-colour cue on hover and focus
   (technique G183). Item 4 covers standalone items: rows, cards, list entries,
   navigation, tabs and headings.
6. **Tall means at least 48 px.** A clickable stats row is at least 48 px tall
   (the common list-row floor). A row with a second, muted line is at least
   56 px. The 24 px target floor and the 44 px primary-control rule
   (`FrontendUI/accessibility.md` A6) stand.
7. **"The minimum" defaults to three figures.** Before the human names a
   surface's figures, a row shows at most three: the one the fan sorted or
   came for, plus two. The evaluator proposes each surface's figures as a
   finding, and the human's verdict sets them.

## Consequences

- `FrontendUI/direction.md` "Dense" no longer applies to stats; it still
  applies to the feed and post cards.
- Stats rows, cards and tables (`components-map-pages.md`: standings,
  `BoxScore`, `Leaders`, `RecordsLevel`, `PlayerPage`, `RankingsPage`) are
  reworked by the track the review produces, not piecemeal.
- The skills are `.claude/skills/ui-evaluator/` (read-only; writes the review)
  and `.claude/skills/ui-dev/` (builds approved findings). They are
  project-owned and rank like the FrontendUI pages: below the human's ADRs,
  above the vendored `ui-design` skill
  ([ADR 0012](0012-ui-design-skill-precedence.md)).
- Removing `base.css`'s global underline is a decision for the track, since
  it touches every link. Item 5 decides what replaces it in prose.
- The first review runs as track 51
  ([brief](../Prompts/51-ui-review.md)).

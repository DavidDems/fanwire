---
type: decision
---

# 0052 — UI review verdicts, and how track 51 is built and landed

Decision: 2026-12-07, the human (the verdicts and the delivery shape), and
the Director (the unit split and the defaults below), applying
[ADR 0050](0050-stats-presentation.md). It closes phase A of
[track 51](../Prompts/51-ui-review.md) and replaces `TODO/03-ui-review.md`,
which this PR deletes. The review's full text, with every measurement and
screenshot path, is in the git history of that file (PR #286).

## Context

The `ui-evaluator` sweep of the live site (2026-12-04, guest, 1280 and 360)
produced 26 findings: 7 P1, 16 P2 and 3 P3. Signed-in states were not
checked, by the human's choice. The human then answered each finding.

## Choice

**1. Every finding is approved as proposed** (its "Proposal" line, not its
"Other option"), to be validated on screen once built. The human may ask for
further adjustments after seeing each section.

| Id | Surface | Finding | Verdict |
|---|---|---|---|
| F1 | every page | No underline on standalone links | Approved, with note A |
| F2 | stats tables | Shared clickable stat row: ≥ 48 px (56 with a second line), whole row one link, hover fill, chevron | Approved, with note B |
| F3 | Seasons › standings | Team, W–L, GB by default; PCT dropped; Home, Away, Division behind "More stats"; whole-row link | Approved |
| F4 | Seasons | A season in progress shows one muted "Season in progress" line, no court art | Approved |
| F5 | team level | Chart labels stay ≥ 14 px at 360 | Approved |
| F6 | team level | Five most recent games with dates, "Show all N games" | Approved |
| F7 | Records | Titles name their subject ("Most points by a player in a game") | Approved |
| F8 | Records › Top records | Each card shows the holder only | Approved |
| F9 | a record level | Top 10 as stat rows, "Show all 100" | Approved |
| F10 | Records | Historical / Seasonal in one place on every Records view | Approved |
| F11 | Seasonal leaders | Leader cards as stretched `StatCard`s like record cards | Approved |
| F12 | Seasonal leaders | Six boards by default, "More leaders (5)" | Approved |
| F13 | leader dialog | Stat rows: rank, player (team · games muted), value; rows open the player | Approved |
| F14 | Seasonal leaders | Plain qualifying sentence | Approved |
| F15 | player page | Fix the broken game-log chart | Approved |
| F16 | player page | "This season" PTS / REB / AST strip; tables default to PTS, REB, AST, with "More stats" | Approved |
| F17 | player page | Game log: last 10 as stat rows; chart's table in a closed disclosure | Approved |
| F18 | game page | Box score defaults to PTS, REB, AST; "Full box score" toggle with PTS after MIN | Approved |
| F19 | game page | Drop the forecast's "Our prediction" label | Approved |
| F20 | Schedule | Fan picks show their count ("64 % of 52 fans", "2 fans picked BOS") | Approved |
| F21 | Rankings | The Points board's empty state, with the model as one muted line | Approved |
| F22 | model page | Say "past results only" once; one plain figure first; Brier in "Details"; three-column table | Approved |
| F23 | home | Cold first load under 2.5 s largest paint | Approved |
| F24 | feed | Previews show PTS, REB, AST; game preview without the period table | Approved |
| F25 | feed | Post card shows a pointer and hover fill | Approved |
| F26 | search | A "Players" section in site search | Approved |

- **Note A (F1), the human's words:** no underline on any standalone link;
  some links get an icon to make the link evident, the rest are an intuitive
  click on the component around them; links inside sentences keep their
  underline (ADR 0050 item 5). The Director's default: a standalone text link
  that is not a whole row or card ("View all", "How accurate is this?", "Sign
  in to pick", breadcrumbs) carries the chevron icon; rows and cards rely on
  their shape, hover fill and focus ring.
- **Note B (F2), the human's words:** go ahead; the human may later ask for
  stats rows that lead nowhere to look the same as the clickable ones, for
  uniformity. Until then rows that lead nowhere (line score, model tables)
  keep their current look.

**2. One PR per UI section, tested in order.** The human tests each section
against the live site before the next, so the build is split by section,
not by finding:

| Order | Unit | Section | Findings |
|---|---|---|---|
| 1 | FRONTEND-069 | Links, every page | F1 |
| 2 | FRONTEND-070 | Stats › Seasons, and the shared stat row, "More stats" and "Show all" pieces | F2, F3–F6 |
| 3 | FRONTEND-071 | Stats › Records, Historical | F7–F10 |
| 4 | FRONTEND-072 | Stats › Records, Seasonal leaders | F11–F14 |
| 5 | FRONTEND-073 | Player page and Stats › Players | F15–F17, F2 |
| 6 | FRONTEND-074 | Game page | F18, F19 |
| 7 | FRONTEND-075 | Schedule | F20 |
| 8 | FRONTEND-076 | Rankings | F21 |
| 9 | FRONTEND-077 | Model page | F22 |
| 10 | FRONTEND-078 | Feed | F24, F25 |
| 11 | FRONTEND-079 | Search | F26 |
| 12 | to be specified | Cold start (backend) | F23 |

**3. How it is built.** The Director manages; subagents write the code. Each
unit runs the hand-run loop (`Architecture/director-sessions.md`): a test
subagent writes the failing tests, the Director commits them alone, an
implementation subagent makes them pass, and the Director reviews, runs the
gates and checks the section in a browser. Units are cut in order from the
integration branch `outstanding-track-51`. The Director merges each reviewed,
green unit into it (brief 29, "Overnight runs"). The human then lands the
track through one landing PR per unit, in the order above, and tests each
section before merging it. The PR holding this ADR and the unit specs lands
first.

**4. F23 is specified after a read-only diagnosis.** The cause of the 7.6 s
cold load isn't known. The Director reads the existing telemetry first, and
then specifies a unit within [ADR 0051](0051-track50-completion-and-overnight-authority.md) item 4 (no added AWS spend). If
the only fix costs money, the gap and the owner's options are documented
instead. It lands last and separately from the styling units.

## Consequences

- `TODO/03-ui-review.md` is deleted. Its findings live on here and in the unit
  specs (`.ai/tasks/FRONTEND-069` to `FRONTEND-079`).
- The FrontendUI component maps are updated by a Director tidy-up PR at the
  end of the track, because no worker role may write `wiki/CodeContext/FrontendUI/`.
- ADR 0050 items 5–7 are judged by the human on screen, section by section.
  A change of mind on them is a new ADR.

---
type: reference
---

# UI review, 2026-12-05

How to answer: under each finding, fill in **Your call** with approve,
reject, or a change ("approve, but show PTS/REB/AST"). Leave it blank to
decide later. Add your own findings under "Added by the human" at the end.

**How this was checked.** A guest sweep of the live site
(`https://fanwire.daviddems.com`) on 2026-12-04 at 23:54 with the
`ui-evaluator` skill's `sweep.cjs` (headless Chrome, 1280 × 900 and 360 × 900,
light theme). Then guest hand checks with Playwright scripts in headless
Chrome: hovering rows, tabbing to links, opening dialogs, switching tabs,
following links and timing loads. The player chart was also checked in real
Chrome, at 1707 px in dark theme. The Chrome profile used for that was signed
in on the live site, so it was used only to look at that page; every other
check ran as a guest in a fresh context. You chose to leave signed-in states
NOT DONE. Screenshots and `measure.js` JSON are in
`.playwright-mcp/ui-review/` (gitignored; the hand checks are in its `hand/`
folder). Severity: **P1** a fan can't read or use it, or a main stats surface
breaks an ADR 0050 rule; **P2** noticeably slow, crowded or hard to scan;
**P3** polish.

| Surface | 1280 | 360 | Signed in |
|---|---|---|---|
| Stats › Seasons › standings | ✅ live | ✅ live | n/a |
| Stats › Seasons › a team level | ✅ live | ✅ live | n/a |
| Stats › Records › Historical cards | ✅ live | ✅ live | n/a |
| Stats › Records › a record level | ✅ live (hand) | NOT DONE: checked at 1280 only | n/a |
| Stats › Records › Seasonal leaders | ✅ live | ✅ live | n/a |
| Leader dialog | ✅ live (hand) | ✅ live (hand) | n/a |
| Stats › Players (empty and a search) | ✅ live | ✅ live (empty only) | n/a |
| A player page | ✅ live, and real Chrome | ✅ live | n/a |
| A game (line score, box score, forecast) | ✅ live | ✅ live | NOT DONE: you chose to skip signed-in states ("Post" column) |
| Schedule | ✅ live | ✅ live | NOT DONE: you chose to skip signed-in states (pick controls) |
| Rankings (both boards) | ✅ live | ✅ live (Points only) | NOT DONE: you chose to skip signed-in states (own row) |
| Model page | ✅ live | ✅ live | n/a |
| Home rail: Recent games | ✅ live | n/a: the rail isn't shown below 76em | n/a |
| Home rail: Your picks | n/a | n/a | NOT DONE: you chose to skip signed-in states |
| Feed | ✅ live | ✅ live | NOT DONE: you chose to skip signed-in states |
| Search | ✅ live | NOT DONE: checked at 1280 only | n/a |
| A profile | NOT DONE: not swept | NOT DONE | NOT DONE: you chose to skip signed-in states |
| Notifications | guest is sent to Sign in | — | NOT DONE: you chose to skip signed-in states |
| Compose's stats picker | — | — | NOT DONE: you chose to skip signed-in states |

**Fan tasks (guest).** 1, last night's result: 1 click (Schedule, Yesterday),
or the home rail at 1280. 2, the points leader and the margin: 3 clicks
(Stats › Records › Seasonal), readable at a glance. 3, where my team stands
in its conference: 2 clicks plus typing (Stats, then East or West), but at 360
GB is cut off (F3). 4, this season against last for a player: possible only
by reading across a 14-column table that scrolls sideways (F16). 5, the
prediction for tonight's game and how good it is: 1 click (Schedule), then
"How accurate is this?", which needs F22 to make sense. 6, my rank and open
picks: NOT DONE (signed in).

## Stats, every surface

### F1 · P1 · Clickable things are marked by underlines · `styles/base.css`
- **Seen:** 1280 and 360. `measure.js` counts underlined standalone links:
  standings 30 (team names), Seasonal leaders 33 (player names), a player's
  game log 50 (dates), a box score 12 to 13 (player names), and a record
  level about 200 (players and dates, 100 rows). The same underline is on
  every "View all", the breadcrumbs ("2026-27", "Player records"), Stats ›
  Players results, the game page's `h1` team names, "Sign in to pick", "How
  accurate is this? →" and the feed's preview headlines. Screenshots:
  `stats_seasons-1280.png`, `stats_records_view_seasonal-1280.png`,
  `players_412-1280.png`, `hand/record-level.png`.
- **Why it matters:** ADR 0050 item 4. The pages read as walls of teal
  underlines, and the underline marks only a small name instead of the entry.
- **Proposal:** No underline on any standalone link: table rows, cards, list
  entries, headings, breadcrumbs, "View all", "Sign in to pick", "How accurate
  is this?". Their cue is their shape: the whole row or card highlights on
  hover, shows the focus ring on keyboard focus, and a "View all" or
  "How accurate" link gets a chevron (›). Links inside sentences (post text,
  help lines) keep the underline (ADR 0050 item 5). `measure.js`
  `underlinedStandaloneLinks` reads 0 on every swept page, and
  `inlineLinksWithoutUnderline` stays 0.
- **Size:** M · touches `styles/base.css` (one unit), then each surface's
  module CSS where a link stands alone
- **Your call:** Agreed, no underline on any standalone link, some links get an icon to make the link evident, the rest should be an intuitive click on the general component, keep underlined links located inside sentences.

### F2 · P1 · Stats rows are short, and only the name inside them is clickable · shared table rows
- **Seen:** 1280 and 360. Rows are 41 px in standings and 30 px in box
  scores, the game log, a record level, the leader dialog and the model
  tables (`rowsUnderMin` = every row). In standings, the box score and the
  game log only the name or date is a link (`rowsWithSmallLinkOnly` 15, 12,
  50). The link is 19 to 21 px tall. Hovering a standings row changes nothing:
  the row's background stays transparent, and the pointer over the figures
  is an ordinary arrow. Stats › Players results look the same: a 21 px
  underlined name in a 74 px row. Keyboard focus does show the 2 px ring, but
  only around the name (112 × 21 px). The team level's result cards and the
  Schedule's game cards already do this well: the whole card is one link with
  a hover fill.
- **Why it matters:** ADR 0050 items 2, 3 and 6. A fan has to aim at a name
  in a cramped row to go anywhere, and nothing shows that the row leads
  somewhere.
- **Proposal:** One shared clickable stat row, modelled on the team level's
  result cards. It is at least 48 px tall, or 56 px with a muted second line,
  and the whole row is one link: hover fill `--color-surface-muted`, focus
  ring around the row, a chevron at the right end. It is used in standings
  (to the team), box scores (to the player), the player game log (to the
  game), a record level and the leader dialog (to the player or game) and
  Stats › Players results (to the player). Rows that lead nowhere (line
  score, model tables) stay as they are. This is a new shared component,
  needed by F3, F9, F13, F16, F17 and F18.
- **Size:** M · touches a new row component beside `components/ui/ScrollTable`,
  then `SeasonLevel`, `BoxScore`, `PlayerPage`, `RecordLevel`, `Leaders`,
  `PlayersTab`
- **Your call:** Agreed with the new design for these types of links. I will have to see for myself how this ends up looking and might give more adjustement and might ask you to make the stats without links still look the same as the ones with links just for the sake of uniformaty, but go ahead with this plan for now and I will flag it later if I want another change.

## Stats › Seasons

### F3 · P1 · Standings show eight columns and hide GB at 360 · `SeasonLevel` standings
- **Seen:** 1280 and 360. 8 columns, 6 figures a row (W, L, PCT, GB, Home,
  Away), plus Division. 90 figures in each conference panel, and 30 rows with
  no "more". At 360 the table scrolls sideways, and GB, Home, Away and Division
  are off-screen. Screenshots: `stats_seasons-1280.png`, `stats_seasons-360.png`.
- **Why it matters:** "Where does my team stand?" is the main question here,
  and at 360 the games-behind figure, the one that answers it, is cut off.
- **Proposal:** By default each row shows the team (icon and name), **W–L**
  as one figure ("18–5") and **GB**. PCT goes, because it repeats W–L. Home,
  Away and Division go behind a "More stats" toggle above the tables, which
  shows the full table as it is today; the team level already shows Home and
  Away. Each row is one link to the team level (F2), 48 px. All 15 teams in
  each conference stay, because standings are read whole. Nothing scrolls
  sideways at 360 by default.
- **Other option:** Keep PCT instead of GB ("18–5 · .783").
- **Size:** M · touches `SeasonLevel`, `ScrollTable`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F4 · P2 · "No champion yet" pushes the standings below the fold · `SeasonLevel` champion line
- **Seen:** 1280 and 360. During a season in progress the Champion section
  draws the court art and "The 2026-27 season has no champion yet." in about
  200 px. At 360 the standings start at about 790 px, so the first screen
  holds 8 figures and no standings row. Screenshot: `stats_seasons-360.png`.
- **Why it matters:** The first screen goes on a message that the season
  isn't over yet, and the standings a fan came for start below it.
- **Proposal:** For a season in progress, no art and no "Champion" heading:
  one muted line under the season heading, "Season in progress". The
  champion block stays as it is for finished seasons.
- **Size:** S · touches `SeasonLevel`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F5 · P2 · The team's record chart shrinks its labels to about 8 px at 360 · `TeamLevel` chart
- **Seen:** 360. "Wins", "Losses" and the month labels are set at 14 px but
  measure 10 px tall on screen, because the chart scales down to fit.
  Screenshot: `stats_seasons_team_4-360.png`. They are fine at 1280.
- **Why it matters:** Below 14 px, the labels are hard to read on a phone.
- **Proposal:** Labels stay at least 14 px on screen at every width: the chart
  keeps its height at 360 and draws fewer bars per label instead of scaling
  the text. `measure.js` `smallText` lists no chart label at 360.
- **Size:** S · touches `TeamLevel`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F6 · P2 · A team's games are 24 undated cards with no "more" · `TeamLevel` result cards
- **Seen:** 1280 and 360. All 24 games of the season as cards, newest first,
  each "76ers at Hawks · L · 98–107 · Regular season", with no date. At 360 the
  list is about 1,700 px tall. Screenshot: `stats_seasons_team_4-360.png`.
- **Why it matters:** "How did my team do last night?" is answered by the top
  card, but nothing on it says it was last night, and a whole season follows
  without a break.
- **Proposal:** The five most recent games, each card with its date in place
  of the "Regular season" label ("Tue 3 Dec · 98–107"). The label stays only
  for a non-regular game (Cup, playoffs). Under them, "Show all 24 games"
  shows the rest in place.
- **Size:** S · touches `TeamLevel`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Stats › Records

### F7 · P2 · Two cards with the same title · `RecordsLevel` cards
- **Seen:** 1280 and 360. "Most points in a game" appears twice (a player's
  game, then a team's), and so does "Most championships" (a franchise, then a
  player). Only the small muted kind line under each title tells them apart.
  Screenshot: `stats_records-1280.png`.
- **Why it matters:** A fan scanning titles sees a repeat and can't tell which
  card is which without reading the fine print.
- **Proposal:** The title names the subject: "Most points by a player in a
  game", "Most points by a team in a game", "Most titles, franchise", "Most
  titles, player". The muted kind line stays.
- **Size:** S · touches the record titles (backend `EVENTS-` record
  definitions or `RecordsLevel`, whichever owns them)
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F8 · P2 · Top records show 48 entries at once · `RecordsLevel` (Top records)
- **Seen:** 1280 and 360. 16 cards × 3 holders, 130 figures in one panel. At
  360 the page is 4,989 px tall. Each card is already one link (hover tint
  checked), which works well. Screenshots: `stats_records-1280.png`,
  `stats_records-360.png`.
- **Why it matters:** The record holder is the headline, and the second and
  third place on every card triple the reading.
- **Proposal:** On Top records each card shows the holder only: the record
  value large and semibold, then the name and the season or date on the muted
  line. The card still opens the record's top 100. The Team and Player tabs
  keep three entries a card.
- **Other option:** Keep three entries, but show 6 cards and a "Show all 16
  records" control under them.
- **Size:** S · touches `RecordsLevel`, `StatCard`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F9 · P2 · A record level lists 100 rows of 30 px · `RecordLevel`
- **Seen:** 1280. "Most points in a game, top 100": 100 rows, 30 px each, with
  6 columns (#, Player, Team as a full name, Date, Opp, Points). Player and date
  are separate underlined links. Screenshot: `hand/record-level.png`.
- **Why it matters:** A fan opening a record wants the top few and the holder's
  game. A hundred cramped rows with two small links each are hard to scan.
- **Proposal:** The top 10 as stat rows (F2): rank, player, and Points (the
  figure, right-aligned, semibold). A muted second line holds the team
  abbreviation, opponent and date, so rows are 56 px. The whole row opens the
  game (for a game record) or the player (season and career records). Under
  them, "Show all 100".
- **Size:** M · touches `RecordLevel`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F10 · P3 · Two pill bars on one row both look selected · `RecordsTab` view bar and group bar
- **Seen:** 1280. "Top records / Team / Player" and "Historical / Seasonal"
  sit on one row as the same filled-pill style, so two pills look selected.
  On Seasonal the view bar moves up beside the season select, and on a record
  level the group bar disappears. Screenshots: `stats_records-1280.png`,
  `stats_records_view_seasonal-1280.png`, `hand/record-level.png`.
- **Why it matters:** It isn't clear which bar is the main choice, and the
  bar a fan just used changes place.
- **Proposal:** Historical / Seasonal stays in the same place on every Records
  view (the first row under the Stats tabs, above search or the season
  select), and the group bar sits on its own row under it.
- **Size:** S · touches `RecordsTab`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Stats › Records › Seasonal leaders

### F11 · P1 · Leader cards are drawn differently from record cards · `Leaders`, `StatCard`
- **Seen:** 1280 and 360. Every leader is an underlined player link (33), and
  "View all" is a 47 × 21 px button. The card itself does nothing on hover
  or click (checked: no tint, arrow pointer). On Historical the same card
  shape is a single link with a hover tint and no underlines. The leader's
  figure (36.3) is the same size as the name.
  `entriesShortOrPartlyClickable` 44. Screenshot:
  `stats_records_view_seasonal-1280.png`.
- **Why it matters:** ADR 0050 items 3 and 4. Two cards that look the same
  behave differently, and the figure a fan came for isn't the strongest thing
  on the card.
- **Proposal:** Draw leader cards as stretched `StatCard`s like the record
  cards. The whole card opens the leader dialog, the names aren't separate
  links, and there are no underlines. Each entry has the name, then the value
  right-aligned (the leader's value larger and semibold), then the team and
  games on the muted line. Player links move into the dialog (F13).
- **Size:** M · touches `Leaders`, `StatCard`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F12 · P2 · Eleven leader boards at once · `Leaders`
- **Seen:** 1280 and 360. 11 boards, including field goals made, field goals
  attempted and threes attempted per game, 76 figures. `longListsWithoutMore`
  flags the list.
- **Why it matters:** The boards a casual fan looks for (points, rebounds,
  assists) are mixed in with volume boards that few fans read.
- **Proposal:** By default, six boards: Points, Rebounds, Assists, Steals,
  Blocks and Three-point %. A "More leaders (5)" control under them shows the
  rest in place.
- **Other option:** Four by default (Points, Rebounds, Assists, Three-point %).
- **Size:** S · touches `Leaders`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F13 · P2 · The leader dialog cuts off the value at 360, and its rows don't lead anywhere · `Leaders` dialog
- **Seen:** 1280 and 360. Top 10 in a 5-column table (#, Player, Team, GP,
  PPG), 30 px rows. At 360 the PPG column is off the right edge, so the
  dialog shows names without the figure. Player names here are plain text,
  while on the card they are links. Screenshots: `hand/leader-dialog.png`,
  `hand/leader-dialog-360.png`.
- **Why it matters:** The dialog opens to show the ranking, and on a phone it
  hides the very number it ranks by.
- **Proposal:** Stat rows (F2): rank, the player name with "LAL · 20 games"
  on a muted second line, and the value right-aligned and semibold. That is
  three figures (rank, value, games) and fits 360 without scrolling. Each row
  links to the player page. Percentage boards keep made–attempted on the
  muted line.
- **Size:** S · touches `Leaders`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F14 · P2 · The qualifying line can't be read · `Leaders` rule line
- **Seen:** 1280 and 360. "Season in progress: On pace for 65 games: 19, with
  23 team games played." Screenshot: `stats_records_view_seasonal-1280.png`.
- **Why it matters:** A casual fan can't work out what 65, 19 and 23 mean, or
  why a player is missing.
- **Proposal:** "Season in progress: a player needs 19 games so far to
  qualify (the full-season rule is 65)." The finished-season wording stays.
- **Size:** S · touches `Leaders`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## A player page

### F15 · P1 · The game-log chart is broken · `PlayerPage` `PlayerPointsChart`
- **Seen:** 1280 and 360 in headless Chrome, and in real Chrome at 1707 px
  in dark theme. Instead of one line through the ten points, each point has
  its own short segment at a wrong angle. Segments cross, and some run past
  the plot area and over the "Game log" heading. Screenshots:
  `players_412-1280.png`, `hand/player-chart-360.png`.
- **Why it matters:** The chart is wrong, so a fan can't read the player's
  trend from it.
- **Proposal:** One connected line through the ten points, inside the plot,
  with the points marked, as on the team level's chart. A unit test checks
  that the path's points match the ten games in order.
- **Size:** S · touches `PlayerPage` (`PlayerPointsChart`)
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F16 · P1 · Career and season tables show 11 to 12 figures a row · `PlayerPage` career and seasons
- **Seen:** 1280 and 360. Career averages: 11 figures a row (GP, GS, MIN,
  PTS, REB, AST, STL, BLK, FG%, 3P%, FT%). Season by season: 12, and it
  scrolls sideways even at 1280. Above the fold: 96 figures at 1280. At 360
  only GP, GS, MIN and PTS show. Screenshots: `players_412-1280.png`,
  `players_412-360.png`.
- **Why it matters:** "How is he doing this season compared with last?" is
  answered only by reading across two rows of a 14-column table.
- **Proposal:** Under the name and attributes, a "This season" strip: **PTS,
  REB, AST** as three large figures, each with last season's value muted
  beneath ("16.5 · last season 13.8"). Career averages and Season by season
  show Season or Games, then PTS, REB and AST by default, with GP on a muted
  second line. A "More stats" toggle shows the full tables as today.
- **Size:** M · touches `PlayerPage`, `Players.module.css`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F17 · P2 · The game log lists 50 games of 13 columns, and the chart's table repeats the chart · `PlayerPage` game log
- **Seen:** 1280 and 360. "Games played, newest first": 50 rows of 30 px, 13
  columns, 631 figures, cut off at 1280 (3P and on off-screen). Only the date is
  the link. Above it, "Points for Brandin Podziemski, last 10 completed games"
  is a 10-row table that repeats the chart. At 360 that two-column table
  scrolls sideways and shows dates without points. Screenshots:
  `players_412-1280.png`, `hand/player-chart-360.png`.
- **Why it matters:** The page is 3,100 px of tables, and the most recent
  games, the ones a fan checks, are lost among them.
- **Proposal:** The game log shows the last 10 games as stat rows (F2). Each
  row has the opponent and result ("vs UTA · L 110–114"), the date on a muted
  second line, and **PTS, REB, AST** right-aligned. The whole row opens the
  game. "Show more games" loads the rest as today, and "More stats" shows the
  full columns. The chart's points table goes inside a closed "Points in each
  game" disclosure, as the team level does with "Record after each game".
- **Size:** M · touches `PlayerPage`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## A game

### F18 · P1 · The box score hides PTS in the 18th column · `BoxScore`
- **Seen:** 1280 and 360. 18 columns, 17 figures a row. PTS is the last
  column: its left edge measures 1,334 px against the table's right edge of
  1,044 px, so it is off-screen at 1280 as well as at 360. FG and FG% (and
  3P/3P%, FT/FT%) are both shown. The hint "Scroll horizontally to see all
  columns" is 12 px. Rows are 30 px, and only the name is a link. Screenshots:
  `games_29770_line_749174-1280.png`, `hand/game-forecast.png`,
  `hand/game-forecast-360.png`.
- **Why it matters:** Points are the first thing a fan looks for in a box
  score, and they can't be seen without scrolling sideways on any screen.
- **Proposal:** By default, each row shows the player (position and minutes
  on a muted second line), then **PTS, REB, AST**, as stat rows (F2) that open
  the player. Starters and bench keep their divider, and Totals stays last. A
  "Full box score" toggle shows every column, with PTS moved to right after
  MIN. The scroll hint goes; the toggle replaces it. The `?line=` highlight
  stays.
- **Size:** M · touches `BoxScore`, `ScrollTable`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F19 · P3 · The forecast says its figure twice · `GameForecast`
- **Seen:** 1280 and 360. "We gave Portland Trail Blazers 88 %", then the
  label "Our prediction" and the bar "UTA 12 % … 88 % POR". Screenshot:
  `hand/game-forecast.png`.
- **Why it matters:** Small, but three lines carry one figure.
- **Proposal:** Keep the sentence and the bar, and drop the "Our prediction"
  label (the sentence already says it).
- **Size:** S · touches `GameForecast`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Schedule

### F20 · P2 · "100 % of fans picked" on every game · `PickControl` `CommunityLine`
- **Seen:** 1280 and 360. Every locked or final game reads "100 % of fans
  picked X", which most likely means one or two picks. The count isn't shown.
  Screenshot: `schedule-1280.png`.
- **Why it matters:** It reads as unanimous fan opinion when it is one
  person, and every game looks the same.
- **Proposal:** Show the count with the share: "64 % of 52 fans picked BOS".
  Under 10 picks, the count alone: "2 fans picked BOS", or "1 fan picked
  BOS".
- **Size:** S · touches `CommunityLine`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Rankings

### F21 · P2 · The Points board shows a lone model row and no message · `RankingsPage`
- **Seen:** 1280 and 360. With nobody at 15 settled picks yet, Points shows a
  table whose only row is "Our prediction if it picked every game, 10, 1–0,
  100%". Beat the model, in the same state, shows "No one has qualified for
  this board yet." Screenshots: `rankings-1280.png`, `hand/rankings-beat.png`.
- **Why it matters:** An empty board reads as broken, or as if the model is
  the only player.
- **Proposal:** The Points board uses the same empty state as Beat the model
  when nobody qualifies, with the model's line under it as one muted sentence
  ("Our prediction, if it picked every game: 10 points, 1–0").
- **Size:** S · touches `RankingsPage`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## The model page

### F22 · P2 · The model page repeats itself and leads with jargon · `ModelRecordPage`
- **Seen:** 1280 and 360. The intro says "Our model rates teams from past
  results only (no player or injury data)." and then "Team ratings from past
  results only: no player or injury data." "Brier score 0.213" comes before
  the table, unexplained beyond "lower is better". The Since launch table is
  nine rows with one game in them. At 360 "The team won", the column that
  shows whether the model is right, is cut off. Screenshots:
  `predictions_model-1280.png`, `predictions_model-360.png`.
- **Why it matters:** A fan clicking "How accurate is this?" wants one plain
  answer and has to read through repeats and jargon to find it.
- **Proposal:** Say "past results only" once. Each section leads with one
  plain figure: "The favourite won 66 % of 27,061 past games." The Brier line
  moves into a closed "Details" disclosure. The calibration table drops
  "Average forecast" (it repeats the band), so it has three columns that fit
  360: Our prediction, Games, The team won. Since launch shows only its
  sentence until it has 100 games, then the table.
- **Size:** M · touches `ModelRecordPage`, and the backend's model
  description text, which supplies the repeated sentence
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Home and feed

### F23 · P2 · The first visit after a quiet spell takes 7.6 s · feed API (cause not diagnosed)
- **Seen:** 1280, cold, at the start of the sweep: largest paint 7,576 ms, and
  the slowest API call 6,694 ms. Warm loads straight after: 652 ms and 404 ms
  at 1280 and 844 ms at 360. Every other surface loaded with largest paint
  under 1 s. The trial sweep earlier on 2026-12-04 saw the same (6.8 s cold,
  1.0 s warm).
- **Why it matters:** On a site with light traffic, the first fan to arrive
  after a quiet hour waits over seven seconds for the home page.
- **Proposal:** The track diagnoses which request is slow on a cold start and
  why, then brings the cold first load of `/` under 2.5 s largest paint
  (`measure.js` `speed.largestPaintMs`). This needs backend work, and the cost
  of keeping something warm goes through the `aws-cost-latency-review` skill.
- **Size:** M · touches the feed endpoint's cold path (backend), to be found
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F24 · P2 · Stats previews in posts show seven figures and a period table · feed `previews/`
- **Seen:** 1280 and 360. A player-game preview shows MIN, PTS, REB, AST, FG,
  3P and FT, which wrap to three lines at 360. A game preview holds a period
  score table in 12 px text. Each headline is an underlined link. Screenshots:
  `home-1280.png`, `home-360.png`.
- **Why it matters:** The preview is bigger than most posts' text, and it
  shows the box score in place of the post's point.
- **Proposal:** A player-game preview shows **PTS, REB, AST** (the post's
  subject). Minutes and shooting go, and the link leads to them. A game
  preview shows the final score line only, with no period table; the game
  page has it. No underline on the headline (F1); the box highlights on
  hover as one link.
- **Size:** S · touches `GamePreview`, `PlayerGamePreview`,
  `PlayerCareerPreview`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

### F25 · P3 · A post card opens its thread but doesn't look clickable · `PostNode`
- **Seen:** 1280. A click on a post card's surface opens the thread, but
  hovering it changes neither the background nor the pointer (checked: white
  background and an arrow pointer before and after).
- **Why it matters:** Fans find the thread by accident or not at all.
- **Proposal:** Over the card's own surface, a pointer and a light hover fill
  (`--color-surface-muted`). The timestamp link stays the keyboard path.
- **Size:** S · touches `PostNode`
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Search

### F26 · P2 · Searching a player's name finds nothing · `SearchPage`
- **Seen:** 1280. `/search?q=curry` gives "No accounts match" and "No posts
  match". Stats › Players finds Stephen Curry and four others for the same
  word. Screenshot: `hand/search.png`.
- **Why it matters:** The site-wide search is where a fan types a player's
  name, and it reaches a dead end.
- **Proposal:** Search adds a "Players" section above Accounts, with the first
  three matching players as rows that open the player page. "All players
  matching 'curry'" opens Stats › Players with the query filled in.
- **Size:** M · touches `SearchPage`, using the players search the Stats tab
  already calls
- **Your call:** Agreed, I will validate this choice further once I see an implementation.

## Cross-cutting

The components several findings share, in the order a track should build
them:

1. **The standalone-link underline** (F1): `styles/base.css`, one unit. Every
   later unit relies on it.
2. **A clickable stat row** (F2), new shared component: whole-row link, 48 or
   56 px, hover fill, row focus ring, chevron, figure columns right-aligned in
   `tabular-nums`. Used by F3, F9, F13, F16, F17 and F18, and by Stats ›
   Players results.
3. **A "More stats" toggle for tables**, new shared component: by default a
   table shows the essential columns, and the toggle shows the full set. Used
   by F3, F16, F17 and F18; F22 is a simpler case of it.
4. **A "Show all N" list control**, new shared component: the first few entries,
   then the rest in place. Used by F6, F9, F12 and F17, and F8's other option.
5. **Leader cards as stretched `StatCard`s** (F11), using the pattern
   Historical cards already have. F13 builds on it.
6. Then one unit per surface: Seasons (F3, F4, F5, F6), Records (F7, F8, F9,
   F10), Leaders (F12, F13, F14), player page (F15, which could go first as a
   bug fix, then F16 and F17), game (F18, F19), Schedule (F20), Rankings
   (F21), model page (F22), feed (F24, F25), search (F26).
7. **F23** (cold start) is backend work, separate from the styling units.

Counts: 7 P1 (F1, F2, F3, F11, F15, F16, F18), 16 P2 and 3 P3.

## Added by the human


# EVENTS-026: franchise eras

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

From 1979-80, ten franchises played under other names or in other cities:
Kansas City Kings, San Diego Clippers, Seattle SuperSonics, New Jersey Nets,
Washington Bullets, Vancouver Grizzlies, the Charlotte Bobcats and the
1988-2002 Charlotte Hornets, the New Orleans Hornets, and others. Divisions
changed in 1980, 1988-89, 1989-90 and 2004-05. `teams` holds only today's
identity, so a 1985 Seattle game would read "Oklahoma City Thunder", and 1985
standings would use 2004's divisions. The human chose era names (ADR 0058
item 6).

## Design (settled here)

- **Reference data in code, synced to a table.** Like `dataset.TEAMS`, the
  dataset carries no abbreviations, conferences or divisions, so they are
  league reference data with a cited source. The table exists so that SQL
  that groups or joins by abbreviation can use it. The loader keeps it equal
  to the code.
- **The dataset proves it.** Games.csv names each game's teams as they were
  (brief 56's survey confirms this), so the loader's nickname check makes
  every stored game a test of the era table. A wrong boundary season fails
  the load with the game named.
- **One resolution point.** `_team_ref(team)` (`service.py`, about line 333)
  becomes `_team_ref(team, season, eras)`. The SQL that aggregates
  `Team.abbreviation` (`service.py` about lines 573, 668 and 1362) joins
  `team_eras` on the season instead. Records go through the same helper.
- **Charlotte and New Orleans.** nba.com gives the 1988-2002 Hornets'
  history to 1610612766 (today's Charlotte). New Orleans, 1610612740, starts
  in 2002-03. Charlotte has no era for 2002-03 and 2003-04. The eras are
  identities only, and say nothing about rating continuity (brief 57 handles
  that).
- **Icons.** `TeamIcon` draws an unknown abbreviation in its neutral form
  (FRONTEND-031), so era abbreviations need no frontend change here.

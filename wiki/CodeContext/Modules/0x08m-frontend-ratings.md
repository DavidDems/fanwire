---
type: reference
---

# 0x08m — Frontend: the Fanwire Rating

**Agent-facing.** Part of [[0x08-frontend]]. The API it reads is [[0x0A-ratings]] "The routes"; the decision is ADR 0058.

## The reads (`api/ratings.ts`, `FRONTEND-083`)

One shared module beside `api/stats.ts` (the stats navigator may import nothing under `features/`), through `apiClient`, aliases of the generated schema. A 404 or 422 is "no rating" and cached as `null`; the test server answers every `/ratings/*` with 404 by default.

- `useTeamRatings(season)`: `GET /ratings/teams?season=` → team id → whole-number rating, `undefined` while pending, failed or absent. Key `["ratings", "teams", season]`. The standings column "FR" (title "Fanwire Rating") and the team level's "Fanwire Rating" pair read it, shared (`hasRatings`, `FRONTEND-082`: no column without data). Seasons before 1979-80 answer 422.
- `usePlayerRatings(choice)`: one 50-row page of `GET /ratings/players`; the previous page stays while the next loads.
- `usePlayerRating(id)`: `GET /ratings/players/{id}`. `useRatingsMethod()`: `GET /ratings/method`.

## The leaderboards (`features/stats/RatingsBoard.tsx`)

On the Players tab ([[wiki/GeneralContext/Decisions/0059-ratings-in-stats-and-a-short-model-page|ADR 0059]]), `/stats/players`, under the search box; a search (`?q=`) replaces them, and they then ask for nothing. `/ratings`, their first address, redirects there with its query kept (`routes/RatingsRedirect.tsx`).

- `RatingHeading` (`components/`, shared with the player page): an `h2` "Fanwire Rating" in `InfoHeading` (`components/ui/`), an "i" icon link, "How the Fanwire Rating works", to `/predictions/model`, with a tooltip on hover and keyboard focus. Escape hides it; a tap on a phone opens the page.
- A tablist "Leaderboard" (Current, Season, All-time) and one table per tab (`ScrollTable`, `StatRow`: the player's name is the one stretched link): rank, player, team icon and abbreviation, rating (All-time adds the peak season, from 40rem up only (`wideOnly`); a provisional row says so). Below 40em the abbreviation is for assistive tech only, a long name wraps and "Provisional" sits under its figure, so the rating is in view without scrolling.
- 50 a page with Previous and Next. The Season tab has the stats season picker (`GET /events/seasons`, 1981-82 on: 1979-80 and 1980-81 are burn-in).
- **The address is the state**: `?tab=`, `?season=`, `?page=`; defaults are not written and every control replaces the entry.
- Provisional ratings are ranked in All-time only (`usePlayerRatings` sets `include_provisional` from the scope). There is no control for it: the human removed the checkbox on 2026-12-29.

## The player page (`features/players/RatingBlock.tsx`)

After the Stats table, before Recent games: `RatingHeading` with the rating, "Rank N", "Provisional", "Peak N · season", the five newest seasons and a "Career" row (the all-time rating: `peak` and its season, absent when null), and an "All ratings" link to `/stats/players`. With more than five seasons, "Show all" opens every one, and Career, in a small `Dialog`, from the same read. Nothing for a player without a rating, a 404, a pending or failed read.

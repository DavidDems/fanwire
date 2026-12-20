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

## `/ratings` (`features/ratings/RatingsPage.tsx`)

Public, lazy, reached from the Stats page's tab bar (its last link, "Ratings", a sibling route, so never the current tab) and the player page's block; the primary nav is unchanged. An `h1` "Fanwire Rating", a tablist "Leaderboard" (Current, Season, All-time) with a "Show provisional ratings" checkbox, and one table per tab (`ScrollTable`, `StatRow`: the player's name is the one stretched link): rank, player, team icon and abbreviation, rating (All-time adds the peak season; a provisional row says so). 50 a page with Previous and Next. The Season tab has the stats season picker (`GET /events/seasons`, 1981-82 on: 1979-80 and 1980-81 are burn-in). **The address is the state**: `?tab=`, `?season=`, `?page=`, `?provisional=1`; defaults are not written and every control replaces the entry.

## The player page (`features/players/RatingBlock.tsx`)

After the Stats table, before Recent games: "Fanwire Rating" with the rating, "Rank N", "Provisional", "Peak N · season", a per-season list and an "All ratings" link. Nothing for a player without a rating, a 404, a pending or failed read.

## Decisions made without the human (to review)

The layout sketch FRONTEND-083 asks for was not shown (the human was away): the page is a link in the Stats tab bar, not a primary-nav item (the nav's five tests pin its order), and the block sits after the Stats table.

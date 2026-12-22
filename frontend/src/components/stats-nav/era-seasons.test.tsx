/**
 * FRONTEND-082: older seasons on the stats navigator.
 *
 * - **The rating column's rule** (one rule at both call sites): the ratings
 *   Map counts as present only when it is defined and has at least one team.
 *   So `GET /predictions/seasons/{season}/ratings` answering `teams: []`
 *   hides the standings' "Elo" column (header and cells), exactly as a
 *   pending or failed read does; a non-empty list renders as before (a team
 *   missing from it still shows "–" in the standings).
 * - **Team level**: the "Elo" pair renders only when the season's ratings
 *   include this team; otherwise it is absent (not "–").
 * - **Era names**: a 1985-86 season shows "Seattle SuperSonics" (SEA) and
 *   "Los Angeles Lakers" as the API sends them; the neutral `TeamIcon` draws
 *   SEA (no team colours). No component maps or rewrites names.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { teamsAre } from "../../test/auth";
import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import {
  CELTICS,
  ERA_LAKERS,
  ERA_SEASON,
  SEATTLE,
  championStub,
  emptyRatings,
  eraStandings,
  eraTeamSeason,
  eraTeams,
  noChampion,
  ratingsStub,
  seasonsStub,
  standingsStub,
  teamSeasonStub,
  testRatings,
} from "../../test/stats";
import teamIconStyles from "../ui/TeamIcon.module.css";
import { StatsNavigator, type StatsLevel } from "./StatsNavigator";

const adapter = {
  gameLink: (gameId: number, children: ReactNode) => (
    <a href={`#game-${gameId}`}>{children}</a>
  ),
  playerLink: (playerId: number, children: ReactNode) => (
    <a href={`#player-${playerId}`}>{children}</a>
  ),
};

function renderEra(
  stack: StatsLevel[],
  ratings = ratingsStub((season) => emptyRatings(season)),
) {
  server.use(
    teamsAre(eraTeams()),
    seasonsStub([ERA_SEASON]).handler,
    championStub({ [ERA_SEASON]: noChampion(ERA_SEASON) }).handler,
    standingsStub(() => eraStandings()).handler,
    teamSeasonStub(() => eraTeamSeason()).handler,
    ratings.handler,
  );
  render(
    <QueryClientProvider client={createTestQueryClient()}>
      <StatsNavigator
        stack={stack}
        open={() => {}}
        replace={() => {}}
        pop={() => {}}
        adapter={adapter}
      />
    </QueryClientProvider>,
  );
  return ratings;
}

const SEASON_LEVEL: StatsLevel = {
  kind: "season",
  season: ERA_SEASON,
  conf: "all",
};
const TEAM_LEVEL: StatsLevel = {
  kind: "team",
  season: ERA_SEASON,
  teamId: SEATTLE.id,
};

async function standingsRegion(): Promise<HTMLElement> {
  const standings = await screen.findByRole("region", { name: "Standings" });
  await within(standings).findAllByRole("table");
  return standings;
}

function termsOfRecordList(): string[] {
  const lists = [...document.body.querySelectorAll("dl")];
  const list = lists.find(
    (dl) => dl.querySelector("dt")?.textContent?.trim() === "Record",
  );
  if (list === undefined) throw new Error("no record list");
  return [...list.querySelectorAll("dt")].map((dt) =>
    (dt.textContent ?? "").trim(),
  );
}

describe("the standings' rating column (SeasonLevel)", () => {
  it("is hidden when the ratings read answers with no team (header and cells)", async () => {
    const ratings = renderEra([SEASON_LEVEL]);
    const standings = await standingsRegion();
    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await new Promise((resolve) => setTimeout(resolve, 80));

    // Today the empty Map is "present": a rating header and a "–" per row.
    expect(standings.querySelector('abbr[title="Fanwire Rating"]')).toBeNull();
    expect(standings.textContent ?? "").not.toMatch(/\bFR\b/);
    const headers = [...standings.querySelectorAll("thead th")].map((th) =>
      (th.textContent ?? "").trim(),
    );
    expect(headers).not.toContain("FR");
    const cells = [...standings.querySelectorAll("tbody td")].map((td) =>
      (td.textContent ?? "").trim(),
    );
    expect(cells).not.toContain("\u2013");
  });

  it("still renders for a non-empty list, a team missing from it showing –", async () => {
    renderEra(
      [SEASON_LEVEL],
      ratingsStub((season) => testRatings(season, { [ERA_LAKERS.id]: 1600 })),
    );
    const standings = await standingsRegion();
    await waitFor(() =>
      expect(
        standings.querySelector('abbr[title="Fanwire Rating"]'),
      ).not.toBeNull(),
    );
    const rows = [...standings.querySelectorAll("tbody tr")];
    const lakers = rows.find((r) => r.textContent?.includes(ERA_LAKERS.name));
    const seattle = rows.find((r) => r.textContent?.includes(SEATTLE.name));
    expect(lakers?.textContent).toContain("1600");
    expect((seattle?.textContent ?? "").includes("\u2013")).toBe(true);
  });
});

describe("the team level's rating row (TeamLevel)", () => {
  it("is absent when the ratings list is empty", async () => {
    const ratings = renderEra([SEASON_LEVEL, TEAM_LEVEL]);
    await screen.findByText("Record", { selector: "dt" });
    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await new Promise((resolve) => setTimeout(resolve, 80));

    expect(termsOfRecordList()).toEqual(["Record", "Home", "Away"]);
  });

  it("is absent (not –) when the list holds other teams but not this one", async () => {
    const ratings = renderEra(
      [SEASON_LEVEL, TEAM_LEVEL],
      ratingsStub((season) => testRatings(season, { [ERA_LAKERS.id]: 1600 })),
    );
    await screen.findByText("Record", { selector: "dt" });
    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await new Promise((resolve) => setTimeout(resolve, 80));

    expect(termsOfRecordList()).toEqual(["Record", "Home", "Away"]);
  });

  it("shows the Fanwire Rating pair when the list includes this team", async () => {
    renderEra(
      [SEASON_LEVEL, TEAM_LEVEL],
      ratingsStub((season) => testRatings(season, { [SEATTLE.id]: 1480 })),
    );
    await screen.findByText("Record", { selector: "dt" });
    await waitFor(() =>
      expect(termsOfRecordList()).toEqual([
        "Record",
        "Home",
        "Away",
        "Fanwire Rating",
      ]),
    );
    expect(CELTICS.id).not.toBe(SEATTLE.id);
  });
});

describe("a 1985-86 season with the API's era names", () => {
  it("shows the standings with the names as sent and the neutral SEA icon", async () => {
    renderEra([SEASON_LEVEL]);
    const standings = await standingsRegion();

    expect(within(standings).getByText("Seattle SuperSonics")).toBeVisible();
    expect(within(standings).getByText("Los Angeles Lakers")).toBeVisible();
    const row = within(standings)
      .getByText("Seattle SuperSonics")
      .closest("tr") as HTMLElement;
    const icon = [...row.querySelectorAll("span")].find(
      (span) => span.textContent === "SEA",
    ) as HTMLElement;
    expect(icon).toBeDefined();
    // Neutral: no team-colour classes (an unknown abbreviation has none).
    expect(icon.className).toContain(teamIconStyles.icon);
    expect(icon.className).not.toContain(teamIconStyles.team);
  });

  it("shows the team level and a game card with the era names", async () => {
    renderEra([SEASON_LEVEL, TEAM_LEVEL]);
    await screen.findByRole("heading", {
      level: 2,
      name: /Seattle SuperSonics/,
    });
    await screen.findByText("Record", { selector: "dt" });

    const main = document.body;
    await waitFor(() =>
      expect(main.querySelectorAll('a[href^="#game-"]').length).toBe(2),
    );
    // A game card names its opponent by the short name of the API's name.
    const card = main.querySelector('a[href="#game-8501"]') as HTMLElement;
    expect(card.textContent).toContain("Lakers");
    const icon = [...main.querySelectorAll("span")].find(
      (span) =>
        span.textContent === "SEA" &&
        span.className.includes(teamIconStyles.icon),
    );
    expect(icon).toBeDefined();
    expect(icon?.className).not.toContain(teamIconStyles.team);
  });
});

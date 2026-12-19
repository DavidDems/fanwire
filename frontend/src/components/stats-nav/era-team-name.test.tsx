/**
 * FRONTEND-082: a team level's name and abbreviation are the team season's
 * (`GET /events/teams/{id}/seasons/{season}` -> `team`), the era identity for
 * that season, once it has arrived. The cached teams list (today's names) is
 * only a stand-in before then. Where they disagree (id 18: today the
 * Thunder/OKC, in 1985-86 the SuperSonics/SEA) the team season wins in the
 * heading text, the breadcrumb and the heading's icon. No name is mapped.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import { delay, http, HttpResponse } from "msw";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { TEAMS_KEY } from "../../api/stats";
import { teamsAre } from "../../test/auth";
import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import {
  ERA_SEASON,
  OKC_TODAY,
  SEATTLE_ERA_ID18,
  championStub,
  eraStandings,
  eraTeamSeasonId18,
  eraTeamsToday,
  noChampion,
  ratingsStub,
  emptyRatings,
  seasonsStub,
  standingsStub,
  teamSeasonStub,
  testTeamSeason,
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

const CURRENT = "2025-26";

function stack(season: string): StatsLevel[] {
  return [
    { kind: "season", season, conf: "all" },
    { kind: "team", season, teamId: OKC_TODAY.id },
  ];
}

/** Renders with today's teams list already in the cache, as the Seasons tab leaves it. */
function renderCached(levels: StatsLevel[]) {
  const client = createTestQueryClient();
  client.setQueryData(TEAMS_KEY, eraTeamsToday());
  server.use(
    teamsAre(eraTeamsToday()),
    seasonsStub([CURRENT, ERA_SEASON]).handler,
    championStub({ [ERA_SEASON]: noChampion(ERA_SEASON) }).handler,
    standingsStub(() => eraStandings()).handler,
    ratingsStub((season) => emptyRatings(season)).handler,
  );
  render(
    <QueryClientProvider client={client}>
      <StatsNavigator
        stack={levels}
        open={() => {}}
        replace={() => {}}
        pop={() => {}}
        adapter={adapter}
      />
    </QueryClientProvider>,
  );
}

function crumbLast(): HTMLElement {
  const nav = screen.getByRole("navigation", { name: "Stats path" });
  return nav.querySelector('[aria-current="location"]') as HTMLElement;
}

function headingIcon(): HTMLElement | undefined {
  const heading = screen.getByRole("heading", { level: 2 });
  return [...heading.querySelectorAll("span")].find((span) =>
    span.className.includes(teamIconStyles.icon),
  );
}

describe("a historical team level with today's teams list cached", () => {
  it("names the era team in the heading, the breadcrumb and the icon", async () => {
    server.use(teamSeasonStub(() => eraTeamSeasonId18()).handler);
    renderCached(stack(ERA_SEASON));
    await screen.findByText("Record", { selector: "dt" });

    const heading = screen.getByRole("heading", { level: 2 });
    await waitFor(() =>
      expect(heading.textContent).toContain("Seattle SuperSonics, 1985-86"),
    );
    expect(heading.textContent).not.toContain("Oklahoma City Thunder");
    expect(crumbLast().textContent).toBe(SEATTLE_ERA_ID18.name);

    const icon = headingIcon();
    expect(icon?.textContent).toBe("SEA");
    expect(icon?.className).not.toContain(teamIconStyles.team);
    expect(within(heading).queryByText("OKC")).toBeNull();
  });
});

describe("a current-season team level where the list and the season agree", () => {
  it("still shows the one identity", async () => {
    server.use(
      teamSeasonStub((_id, season) => testTeamSeason(OKC_TODAY, season))
        .handler,
    );
    renderCached(stack(CURRENT));
    await screen.findByText("Record", { selector: "dt" });

    const heading = screen.getByRole("heading", { level: 2 });
    expect(heading.textContent).toContain("Oklahoma City Thunder, 2025-26");
    expect(crumbLast().textContent).toBe("Oklahoma City Thunder");
    expect(headingIcon()?.textContent).toBe("OKC");
  });
});

describe("before the team season answers", () => {
  it("the cached list's name stands in (no 'Team' flash)", async () => {
    server.use(
      http.get("*/events/teams/:team_id/seasons/:season", async () => {
        await delay(150);
        return HttpResponse.json(testTeamSeason(OKC_TODAY, CURRENT));
      }),
    );
    renderCached(stack(CURRENT));

    const heading = screen.getByRole("heading", { level: 2 });
    expect(heading.textContent).toContain("Oklahoma City Thunder, 2025-26");
    expect(heading.textContent).not.toContain("Team,");
    expect(crumbLast().textContent).toBe("Oklahoma City Thunder");
    await screen.findByText("Record", { selector: "dt" });
  });
});

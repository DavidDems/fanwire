/**
 * FRONTEND-009 criteria 3, 4 and 6 (the league view), and the table half of
 * 13: the Seasons tab at `/stats/seasons`, through the real route table.
 *
 * The interface this file pins:
 *
 * - **The season picker** is a native select named "Season", filled from
 *   `GET /events/seasons` in the API's order (newest first), with the newest
 *   selected by default. The default is **not** written into the URL: until
 *   the user picks one, `/stats/seasons` stays the address of "the current
 *   season". A picked season is `?season=`, and a page opened at
 *   `?season=` shows that season (a reload or a shared link).
 * - **The league view** is the champion, then the Standings section, a
 *   region named by its heading. (FRONTEND-018 dropped the fourth,
 *   "Games": the human, 2026-10-24. FRONTEND-019 moved the third, "Leaders",
 *   to Records > Seasonal, and its tests with it, to
 *   `RecordsSeasonal.test.tsx`; here one test pins it gone. The conference
 *   tabs, the team level and the request counts are
 *   `SeasonsNavigation.test.tsx` and `stats-requests.test.tsx`.)
 *   - Champion: for a finished season, a "Champion" section (a region named
 *     by its heading) with the champion's and the runner-up's names and the
 *     series result from `GET /events/seasons/{season}/champion`; when they
 *     are null, one muted "Season in progress" line and no Champion region;
 *     when the read fails, the alert alone (FRONTEND-070, F4).
 *   - Standings: one table per conference from
 *     `GET /events/seasons/{season}/standings`, captioned with the conference
 *     name, its teams in the conference's order (win percentage, then wins,
 *     then name: not division by division), and the API's `tie_break` text
 *     in the section. Each team's row header is a link to the Seasons tab
 *     filtered to that team (`/stats/seasons?team=<id>`, with `season=` the
 *     season shown when it carries one).
 *   - No leaders (FRONTEND-019): no "Leaders" region, and
 *     `GET /events/seasons/{season}/leaders` is never asked.
 *   - No season-wide games: no "Games" region, and `GET /events/games` is
 *     never asked.
 * - Every table has a caption, a scope on every header cell, and its own
 *   named, focusable scroll region (`src/test/tables.ts`).
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http } from "msw";
import { describe, expect, it } from "vitest";

import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import {
  CELTICS,
  MAVERICKS,
  NETS,
  NEWEST_SEASON,
  NUGGETS,
  RAPTORS,
  SUNS,
  TEST_SEASON_LIST,
  TIE_BREAK,
  championStub,
  leadersStub,
  seasonGames,
  seasonGamesStub,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  testTeamSeason,
  type GameOut,
  type Stub,
} from "../../test/stats";
import {
  bodyRows,
  tablesCaptioned,
  figure,
  rowText,
  tableCaptioned,
  tableProblems,
} from "../../test/tables";

interface Stubs {
  seasons: Stub;
  champion: Stub;
  standings: Stub;
  leaders: Stub;
  games: Stub;
  teamSeason: Stub;
}

function openSeasons(
  path = "/stats/seasons",
  options: {
    games?: Record<string, GameOut[]>;
    rules?: Record<string, string>;
    tweak?: (stubs: Stubs) => void;
  } = {},
) {
  const stubs: Stubs = {
    seasons: seasonsStub(),
    champion: championStub({ "2023-24": testChampion("2023-24") }),
    standings: standingsStub(),
    leaders: leadersStub(options.rules ?? {}),
    games: seasonGamesStub(
      options.games ?? {
        "2024-25": seasonGames("2024-25", 3),
        "2023-24": seasonGames("2023-24", 4),
        "2022-23": seasonGames("2022-23", 2),
      },
    ),
    teamSeason: teamSeasonStub(),
  };
  options.tweak?.(stubs);
  const { router } = renderAppAt(path, "anonymous", [
    teamsAre(statsTeams()),
    ...Object.values(stubs).map((stub) => stub.handler),
  ]);
  return { stubs, router };
}

function seasonSelect(): HTMLSelectElement {
  return screen.getByRole("combobox", { name: "Season" }) as HTMLSelectElement;
}

async function region(name: string): Promise<HTMLElement> {
  return screen.findByRole("region", { name });
}

function seasonsAsked(stub: Stub): string[] {
  return stub.requests.map((request) => request.path.season);
}

describe("the season picker (criterion 3)", () => {
  it("lists GET /events/seasons newest first, the newest selected, and writes nothing to the URL", async () => {
    const { stubs, router } = openSeasons();

    const select = await screen.findByRole("combobox", { name: "Season" });
    await waitFor(() =>
      expect(
        within(select)
          .getAllByRole("option")
          .map((option) => option.textContent?.trim()),
      ).toEqual(TEST_SEASON_LIST),
    );
    expect((select as HTMLSelectElement).value).toBe(NEWEST_SEASON);
    expect(stubs.seasons.requests.length).toBeGreaterThanOrEqual(1);

    await waitFor(() =>
      expect(seasonsAsked(stubs.champion)).toContain(NEWEST_SEASON),
    );
    expect(router.state.location.pathname).toBe("/stats/seasons");
    expect(
      new URLSearchParams(router.state.location.search).has("season"),
    ).toBe(false);
  });

  // FRONTEND-019 changed this test: the leaders are no longer a league read
  // of Seasons, so it pins that they are not asked instead.
  it("asks every league read for the newest season by default", async () => {
    const { stubs } = openSeasons();

    await waitFor(() => {
      expect(seasonsAsked(stubs.champion)).toEqual([NEWEST_SEASON]);
      expect(seasonsAsked(stubs.standings)).toEqual([NEWEST_SEASON]);
    });
    await within(await region("Standings")).findAllByRole("table");
    // FRONTEND-018: the season-wide games list is gone, and so is its read.
    expect(stubs.games.requests).toEqual([]);
    // FRONTEND-019: the leaders moved to Records > Seasonal.
    expect(stubs.leaders.requests).toEqual([]);
  });

  // FRONTEND-019 changed this test: it asked about the leaders' season.
  it("honours ?season= on load: that season selected, and only it asked for", async () => {
    const { stubs } = openSeasons("/stats/seasons?season=2023-24");

    await waitFor(() => expect(seasonSelect().value).toBe("2023-24"));
    await within(await region("Champion")).findByText(/Boston Celtics/);

    expect(new Set(seasonsAsked(stubs.champion))).toEqual(new Set(["2023-24"]));
    expect(new Set(seasonsAsked(stubs.standings))).toEqual(
      new Set(["2023-24"]),
    );
    expect(stubs.leaders.requests).toEqual([]);
    // FRONTEND-018: the season-wide games list is gone, and so is its read.
    expect(stubs.games.requests).toEqual([]);
  });

  it("keeps a picked season in the URL and shows it", async () => {
    const { stubs, router } = openSeasons();
    const user = userEvent.setup();
    await waitFor(() => expect(seasonSelect().value).toBe(NEWEST_SEASON));

    await user.selectOptions(seasonSelect(), "2023-24");

    await waitFor(() =>
      expect(
        new URLSearchParams(router.state.location.search).get("season"),
      ).toBe("2023-24"),
    );
    expect(seasonSelect().value).toBe("2023-24");
    await within(await region("Champion")).findByText(/Boston Celtics/);
    expect(seasonsAsked(stubs.champion)).toContain("2023-24");
  });

  it("Back returns to the season shown before the pick", async () => {
    const { router } = openSeasons();
    const user = userEvent.setup();
    await waitFor(() => expect(seasonSelect().value).toBe(NEWEST_SEASON));

    await user.selectOptions(seasonSelect(), "2022-23");
    await waitFor(() => expect(seasonSelect().value).toBe("2022-23"));
    await router.navigate(-1);

    await waitFor(() => expect(seasonSelect().value).toBe(NEWEST_SEASON));
  });
});

describe("the champion (criterion 4)", () => {
  it("names the champion, the runner-up and the series result", async () => {
    openSeasons("/stats/seasons?season=2023-24");

    const champion = await region("Champion");
    await within(champion).findByText(/Boston Celtics/);
    expect(champion.textContent).toContain(MAVERICKS.name);
    expect(champion.textContent).toContain("4-1");
  });

  // FRONTEND-070 (F4) changed this test: a season whose champion is null is
  // in progress, shown as one muted line, with no "Champion" region.
  it("says the season is in progress when the API's are null, with no Champion region", async () => {
    openSeasons();

    expect(await screen.findByText("Season in progress")).toBeVisible();
    expect(screen.queryByRole("region", { name: "Champion" })).toBeNull();
    expect(screen.getByRole("main").textContent).not.toMatch(/null|undefined/);
  });

  // FRONTEND-070 (F4) changed this test: the alert stands alone in the
  // champion's place, with no "Champion" section around it.
  it("shows an alert in the champion's place when the request fails, and the rest still renders", async () => {
    openSeasons("/stats/seasons", {
      tweak: (stubs) => stubs.champion.fail(),
    });

    const standings = await region("Standings");
    const alert = await within(screen.getByRole("main")).findByRole("alert");
    expect(alert).toBeVisible();
    expect(standings.contains(alert)).toBe(false);
    expect(await within(standings).findAllByRole("table")).toHaveLength(2);
  });
});

describe("the standings (criterion 4)", () => {
  it("is one table per conference, captioned with its name", async () => {
    openSeasons();

    const standings = await region("Standings");
    const tables = await within(standings).findAllByRole("table");
    expect(tables).toHaveLength(2);
    tableCaptioned(standings, /eastern/i);
    tableCaptioned(standings, /western/i);
  });

  it("shows the API's tie-break note", async () => {
    openSeasons();

    const standings = await region("Standings");
    await within(standings).findAllByRole("table");
    expect(standings.textContent?.replace(/\s+/g, " ")).toContain(TIE_BREAK);
  });

  it.each([
    ["Eastern", [CELTICS, NETS, RAPTORS]],
    ["Western", [NUGGETS, MAVERICKS, SUNS]],
  ])(
    "lists the %s conference in its own order, not division by division",
    async (conference, expected) => {
      openSeasons();

      const standings = await region("Standings");
      await within(standings).findAllByRole("table");
      const table = tableCaptioned(standings, new RegExp(conference, "i"));
      const shown = bodyRows(table).map((row) => {
        const name = expected.find((t) => rowText(row).includes(t.name));
        return name?.name ?? rowText(row);
      });

      expect(shown).toEqual(expected.map((t) => t.name));
    },
  );

  // FRONTEND-070 (F3) changed this test: the default view shows W–L as one
  // figure and drops the win percentage (it is behind "More stats").
  it("shows each team's wins and losses as one W–L figure, without the win percentage", async () => {
    openSeasons();

    const standings = await region("Standings");
    await within(standings).findAllByRole("table");
    const table = tableCaptioned(standings, /eastern/i);
    const boston = bodyRows(table).find((row) =>
      rowText(row).includes(CELTICS.name),
    );
    if (boston === undefined) throw new Error("no Boston row");

    const text = (boston.textContent ?? "").replace(/\s+/g, " ");
    expect(text).toContain(`64${String.fromCodePoint(0x2013)}18`);
    expect(text).not.toMatch(figure(".780"));
  });

  it("links every team to the Seasons tab filtered to it", async () => {
    openSeasons("/stats/seasons?season=2023-24");

    const standings = await region("Standings");
    await within(standings).findAllByRole("table");
    for (const team of statsTeams()) {
      const link = within(standings).getByRole("link", {
        name: new RegExp(team.name),
      });
      const href = new URL(link.getAttribute("href") ?? "", "http://x.test");
      expect(href.pathname).toBe("/stats/seasons");
      expect(href.searchParams.get("team")).toBe(String(team.id));
      const season = href.searchParams.get("season");
      if (season !== null) expect(season).toBe("2023-24");
    }
  });

  it("following a team's link shows that team's season", async () => {
    const { stubs, router } = openSeasons("/stats/seasons?season=2023-24");
    const user = userEvent.setup();

    const standings = await region("Standings");
    await within(standings).findAllByRole("table");
    await user.click(
      within(standings).getByRole("link", { name: new RegExp(CELTICS.name) }),
    );

    await waitFor(() =>
      expect(
        new URLSearchParams(router.state.location.search).get("team"),
      ).toBe(String(CELTICS.id)),
    );
    await waitFor(() =>
      expect(stubs.teamSeason.requests.map((r) => r.path)).toContainEqual({
        team_id: String(CELTICS.id),
        season: "2023-24",
      }),
    );
  });

  // FRONTEND-037 replaced the point-margin chart and its table (five tests
  // stood here: the margins and five-point ticks, the season switch, one and
  // no games, the failure, the pending status) with a chart of the team's
  // cumulative record after each game, in chronological order, its axis in
  // month names only, and an equivalent table, captioned "Record after each
  // game", inside a <details> whose <summary> says the same. The same cases
  // are pinned against it.

  function main(): HTMLElement {
    return screen.getByRole("main");
  }

  /** Open the record table's <details> (if it is closed) and return it. */
  async function recordTable(
    user: ReturnType<typeof userEvent.setup>,
  ): Promise<HTMLTableElement> {
    const summary = await within(main()).findByText("Record after each game", {
      selector: "summary",
    });
    const details = summary.closest("details");
    expect(details, "the summary opens a <details>").not.toBeNull();
    if (!(details as HTMLDetailsElement).open) await user.click(summary);
    const table = tableCaptioned(main(), /record after each game/i);
    expect(table.closest("details")).toBe(details);
    return table;
  }

  /** Each row's record, as "wins-losses". */
  function recordsOf(table: HTMLTableElement): string[] {
    return bodyRows(table).map((row) => {
      const found = rowText(row).match(/\b(\d+)\s*[-–]\s*(\d+)\b/);
      return found === null ? "" : `${found[1]}-${found[2]}`;
    });
  }

  /** Each row's result, "W" or "L" (a letter or the word). */
  function resultsOf(table: HTMLTableElement): string[] {
    return bodyRows(table).map((row) => {
      const text = rowText(row);
      const won = /\b(W|Won)\b/.test(text);
      const lost = /\b(L|Lost)\b/.test(text);
      return won && !lost ? "W" : lost && !won ? "L" : "?";
    });
  }

  it("charts the team's cumulative record, month names only, without the overall record", async () => {
    const { stubs } = openSeasons(
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
    );

    const chart = await screen.findByRole("img", { name: /wins and losses/i });
    expect(chart).not.toHaveAccessibleName(/64\s*[-–]\s*18/);
    expect(chart.textContent ?? "").not.toMatch(/64\s*[-–]\s*18/);
    const labels = [...chart.querySelectorAll("text")]
      .map((text) => (text.textContent ?? "").trim())
      .filter((text) => text !== "");
    // The fixture's games are in January, March and June 2024.
    expect(labels).toEqual(expect.arrayContaining(["Jan", "Mar", "Jun"]));
    for (const label of labels)
      expect(label, "a month with a day").not.toMatch(/[A-Z][a-z]{2} \d{1,2}/);
    expect(main().textContent).not.toMatch(/point margin/i);
    expect(stubs.teamSeason.requests).toHaveLength(1);
  });

  it("gives the chart's values as a table: the record after each game, oldest first", async () => {
    openSeasons(`/stats/seasons?season=2023-24&team=${CELTICS.id}`);
    const user = userEvent.setup();
    await screen.findByRole("img", { name: /wins and losses/i });

    const table = await recordTable(user);
    expect(bodyRows(table)).toHaveLength(3);
    // Oldest first: won in January, lost in March, won in June.
    expect(recordsOf(table)).toEqual(["1-0", "1-1", "2-1"]);
    expect(resultsOf(table)).toEqual(["W", "L", "W"]);
    expect(tableProblems(table.closest("details") as HTMLElement)).toEqual([]);
  });

  it("updates the chart from the selected team-season response without duplicate reads", async () => {
    const { stubs, router } = openSeasons(
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
      {
        tweak: (current) => {
          current.teamSeason = teamSeasonStub((_teamId, season) => {
            const data = testTeamSeason(CELTICS, season);
            return season === "2022-23"
              ? {
                  ...data,
                  games: data.games.map((game) => ({
                    ...game,
                    team_score: 104,
                    opponent_score: 100,
                    won: true,
                  })),
                }
              : data;
          });
        },
      },
    );
    const user = userEvent.setup();

    await waitFor(() => expect(stubs.teamSeason.requests).toHaveLength(1));
    await user.selectOptions(seasonSelect(), "2022-23");
    await waitFor(() =>
      expect(router.state.location.search).toContain("season=2022-23"),
    );
    await waitFor(() => expect(stubs.teamSeason.requests).toHaveLength(2));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(stubs.teamSeason.requests.map((request) => request.path)).toEqual([
      { team_id: String(CELTICS.id), season: "2023-24" },
      { team_id: String(CELTICS.id), season: "2022-23" },
    ]);

    await screen.findByRole("heading", { name: /Boston Celtics, 2022-23/ });
    await screen.findByRole("img", { name: /wins and losses/i });
    await waitFor(() =>
      expect(main().textContent).not.toMatch(/updating the team season/i),
    );
    expect(recordsOf(await recordTable(user))).toEqual(["1-0", "2-0", "3-0"]);
  });

  it("charts a one-game season as one value, with a one-row table", async () => {
    const one = testTeamSeason(CELTICS, "2023-24").games.slice(0, 1);
    const { stubs } = openSeasons(
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
      {
        tweak: (current) => {
          current.teamSeason = teamSeasonStub((_teamId, season) => ({
            ...testTeamSeason(CELTICS, season),
            games: one,
          }));
        },
      },
    );
    const user = userEvent.setup();

    expect(
      await screen.findByRole("img", { name: /wins and losses/i }),
    ).toBeVisible();
    const table = await recordTable(user);
    expect(bodyRows(table)).toHaveLength(1);
    expect(recordsOf(table)).toEqual(["1-0"]);
    expect(resultsOf(table)).toEqual(["W"]);
    expect(stubs.teamSeason.requests).toHaveLength(1);
  });

  it("draws no chart and no record table for a season with no games, and says so", async () => {
    const { stubs } = openSeasons(
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
      {
        tweak: (current) => {
          current.teamSeason = teamSeasonStub((_teamId, season) => ({
            ...testTeamSeason(CELTICS, season),
            games: [],
          }));
        },
      },
    );

    await waitFor(() => expect(main().textContent).toMatch(/played no games/i));
    expect(screen.queryByRole("img", { name: /wins and losses/i })).toBeNull();
    expect(tablesCaptioned(main(), /record after each game/i)).toEqual([]);
    expect(stubs.teamSeason.requests).toHaveLength(1);
  });

  it("keeps a team-season request failure distinct from an empty chart", async () => {
    const { stubs } = openSeasons(
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
    );
    stubs.teamSeason.fail();

    expect(await within(main()).findByRole("alert")).toBeVisible();
    expect(
      within(main()).queryByRole("img", { name: /wins and losses/i }),
    ).toBeNull();
    expect(tablesCaptioned(main(), /record after each game/i)).toEqual([]);
  });

  it("keeps the pending team-season status until its response arrives", async () => {
    const handler = http.get(
      "*/events/teams/:team_id/seasons/:season",
      async () => {
        await new Promise((resolve) => setTimeout(resolve, 80));
        return HttpResponse.json(testTeamSeason(CELTICS, "2023-24"));
      },
    );
    renderAppAt(
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
      "anonymous",
      [teamsAre(statsTeams()), handler],
    );

    expect(await screen.findByRole("status")).toHaveTextContent(
      /loading the team.s season/i,
    );
    expect(
      await screen.findByRole("img", { name: /wins and losses/i }),
    ).toBeVisible();
  });
});

// FRONTEND-019 replaced the six leaders tests that stood here ("asks for the
// points, rebounds and assists leaders", the three boards, the rule and a
// different season's rule): the leaders moved to Records > Seasonal, and
// those tests moved with them, unchanged, to `RecordsSeasonal.test.tsx`.
describe("the leaders moved to Records > Seasonal (FRONTEND-019)", () => {
  it("shows no Leaders section and never asks GET /events/seasons/{season}/leaders", async () => {
    const { stubs } = openSeasons("/stats/seasons?season=2023-24");

    await within(await region("Standings")).findAllByRole("table");
    await within(await region("Champion")).findByText(/Boston Celtics/);
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(screen.queryByRole("region", { name: "Leaders" })).toBeNull();
    expect(screen.queryByRole("heading", { name: /leaders/i })).toBeNull();
    expect(stubs.leaders.requests).toEqual([]);
  });
});

describe("the season-wide games list is gone (FRONTEND-018)", () => {
  it("shows no Games section and never asks GET /events/games", async () => {
    const { stubs } = openSeasons("/stats/seasons?season=2023-24");

    // FRONTEND-019 changed this wait: it waited on the Leaders too.
    await within(await region("Standings")).findAllByRole("table");
    await within(await region("Champion")).findByText(/Boston Celtics/);
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(screen.queryByRole("region", { name: "Games" })).toBeNull();
    expect(
      screen.queryByRole("button", { name: /load more games/i }),
    ).toBeNull();
    expect(stubs.games.requests).toEqual([]);
  });
});

// FRONTEND-019 changed both tests: they waited on the Leaders' tables, and
// the first counted them (five tables; the two standings tables now).
describe("the league view's tables (criterion 13)", () => {
  it("each has a caption, scoped headers and its own scroll region", async () => {
    openSeasons("/stats/seasons?season=2023-24");

    await within(await region("Standings")).findAllByRole("table");
    await within(await region("Champion")).findByText(/Boston Celtics/);
    const main = screen.getByRole("main");

    expect(main.querySelectorAll("table")).toHaveLength(2);
    expect(tableProblems(main)).toEqual([]);
  });

  it("never prints null, undefined or NaN", async () => {
    openSeasons();

    await within(await region("Standings")).findAllByRole("table");
    // FRONTEND-070 (F4) changed this wait: the champion's null is now the
    // "Season in progress" line, not a "Champion" region.
    await screen.findByText("Season in progress");
    expect(screen.getByRole("main").textContent).not.toMatch(
      /\bnull\b|\bundefined\b|\bNaN\b/,
    );
  });
});

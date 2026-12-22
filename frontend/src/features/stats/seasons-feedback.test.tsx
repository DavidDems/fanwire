/**
 * FRONTEND-080: the human's corrections to Stats › Seasons (items 1 to 5),
 * through the real route table, and the season level in the compose
 * picker's shape.
 *
 * The interface this file pins:
 *
 * - **Standings, one set of columns, split by width.** Each conference table
 *   has one header row and, per team, one set of cells: the row header
 *   (Team), W, L and PCT, each carrying `StatsNav.module.css`'s `wideOnly`
 *   class, a W–L cell ("64–18", en dash) carrying its `narrowOnly` class,
 *   then Elo (neither class), then the chevron cell (neither class; its header
 *   cell is empty). Every body cell carries the class of the header above
 *   it. So with the narrow-only cells left out the table reads Team, W, L,
 *   PCT, Elo (a desktop) and with the wide-only ones left out it reads Team,
 *   W–L, Elo (a phone). The CSS that does the hiding is
 *   `seasons-feedback-css.test.ts`'s.
 * - No GB, Home, Away or Division anywhere, and no "More stats" / "Fewer
 *   stats" control (no button at all in the Standings section).
 * - **Elo**: the header is "FR" with the title "Elo rating"; a cell is the
 *   team's rating from `GET /predictions/seasons/{season}/ratings` as sent,
 *   or "–" when the team has none that season. With predictions off (the
 *   ratings read answers 404: `api/ratings.ts` does not wait on the
 *   availability read, so the one request is still sent), or when the
 *   ratings read fails, the Elo column (header and cells) is absent and the
 *   rest of the table is unchanged. The standings never wait for the
 *   ratings. One ratings request per season, whatever All / East / West, and
 *   shared with the team level.
 * - **Team level**: the record list (`dl`) ends with an "FR" pair, the
 *   team's rating (or "–"), absent when the column would be. No
 *   "Record after each game" (`details`, summary or table); the chart and
 *   its accessible name stay. An `h3` "Games" sits after the chart and
 *   directly above the game cards, and labels their list; the empty state
 *   has no such heading.
 * - **The compose picker** draws the same columns, and its rows stay
 *   buttons.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http } from "msw";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { StatsNavigator } from "../../components/stats-nav/StatsNavigator";
import navStyles from "../../components/stats-nav/StatsNav.module.css";
import type { StatsNavAdapter } from "../../components/stats-nav/types";
import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import { predictionsOn } from "../../test/predictions";
import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import {
  CELTICS,
  NETS,
  MAVERICKS,
  NUGGETS,
  RAPTORS,
  SUNS,
  TIE_BREAK,
  championStub,
  ratingsStub,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  testRatings,
  testTeamSeason,
  type Stub,
  type TeamOut,
} from "../../test/stats";
import {
  bodyRows,
  rowText,
  tableCaptioned,
  tableProblems,
  tablesCaptioned,
} from "../../test/tables";

const SEASON = "2023-24";
const EN_DASH = String.fromCodePoint(0x2013);
const W_L = `W${EN_DASH}L`;

const WIDE = ["#", "Team", "W", "L", "PCT", "FR"];
const NARROW = ["#", "Team", W_L, "FR"];
const WIDE_NO_ELO = ["#", "Team", "W", "L", "PCT"];
const NARROW_NO_ELO = ["#", "Team", W_L];

type Predictions = "on" | "off";

/**
 * The app at `path`. Predictions "off" is production's answer: every
 * predictions route 404s, the ratings route included (its stub answers 404,
 * so the test can still count the one request `api/ratings.ts` sends).
 */
function openSeasons(
  path = `/stats/seasons?season=${SEASON}`,
  {
    predictions = "on",
    ratings,
    teamSeason = teamSeasonStub(),
  }: { predictions?: Predictions; ratings?: Stub; teamSeason?: Stub } = {},
) {
  ratings ??= predictions === "on" ? ratingsStub() : ratingsStub(() => null);
  const stubs = {
    seasons: seasonsStub(),
    champion: championStub({ [SEASON]: testChampion(SEASON) }),
    standings: standingsStub(),
    teamSeason,
    ratings,
  };
  const { router } = renderAppAt(path, "anonymous", [
    teamsAre(statsTeams()),
    ...(predictions === "on" ? [predictionsOn().handler] : []),
    ...Object.values(stubs).map((stub) => stub.handler),
  ]);
  return { stubs, router, user: userEvent.setup() };
}

function text(element: Element | null | undefined): string {
  return (element?.textContent ?? "").replace(/\s+/g, " ").trim();
}

async function standingsRegion(): Promise<HTMLElement> {
  const standings = await screen.findByRole("region", { name: "Standings" });
  await within(standings).findAllByRole("table");
  return standings;
}

function standingsTables(standings: HTMLElement): HTMLTableElement[] {
  return within(standings).getAllByRole("table") as HTMLTableElement[];
}

/** The header row's cells, `th` and `td` alike, in order. */
function headerCells(table: HTMLTableElement): HTMLTableCellElement[] {
  const rows = [...(table.tHead?.rows ?? [])];
  expect(rows, "one header row").toHaveLength(1);
  return [...rows[0].cells];
}

function isWide(cell: Element): boolean {
  return cell.classList.contains(navStyles.wideOnly);
}

function isNarrow(cell: Element): boolean {
  return cell.classList.contains(navStyles.narrowOnly);
}

/** The header texts a reader gets when the cells `hidden` picks are display: none. */
function shownHeaders(
  table: HTMLTableElement,
  hidden: (cell: Element) => boolean,
): string[] {
  return headerCells(table)
    .filter((cell) => !hidden(cell))
    .map((cell) => text(cell))
    .filter((label) => label !== "");
}

/** A desktop's headers (narrow-only hidden) and a phone's (wide-only hidden). */
function views(table: HTMLTableElement): { wide: string[]; narrow: string[] } {
  return {
    wide: shownHeaders(table, isNarrow),
    narrow: shownHeaders(table, isWide),
  };
}

function rowFor(table: HTMLTableElement, team: TeamOut): HTMLTableRowElement {
  const found = bodyRows(table).find((row) => rowText(row).includes(team.name));
  if (found === undefined) throw new Error(`no row for ${team.name}`);
  return found;
}

/** The body cell under the header cell whose text is `label`. */
function cellUnder(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
  label: string,
): HTMLTableCellElement {
  const index = headerCells(table).findIndex((cell) => text(cell) === label);
  expect(index, `a "${label}" column`).toBeGreaterThanOrEqual(0);
  return row.cells[index];
}

/** Wait until the Elo column has its ratings (Boston's 1712). */
async function eloShown(standings: HTMLElement): Promise<void> {
  await waitFor(() => {
    const east = tableCaptioned(standings, /^All teams$/);
    expect(text(cellUnder(east, rowFor(east, CELTICS), "FR"))).toBe("1712");
  });
}

/** Let any request that is going to be sent be sent, and its answer land. */
async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 80));
}

function conferenceTab(name: string): HTMLElement {
  return within(screen.getByRole("tablist", { name: "Conference" })).getByRole(
    "tab",
    { name },
  );
}

/** Each header cell's and each body cell's width class agree, column by column. */
function expectColumnsAgree(table: HTMLTableElement): void {
  const head = headerCells(table);
  for (const row of bodyRows(table)) {
    expect(row.cells, `${rowText(row)}: one cell per header cell`).toHaveLength(
      head.length,
    );
    head.forEach((header, index) => {
      const cell = row.cells[index];
      const where = `${rowText(row)}, column "${text(header)}"`;
      expect(isWide(cell), `${where}: wide-only`).toBe(isWide(header));
      expect(isNarrow(cell), `${where}: narrow-only`).toBe(isNarrow(header));
    });
  }
}

// ------------------------------------------------------------- standings

describe("the standings' columns, by width (items 1, 2 and 3)", () => {
  it("reads Team, W, L, PCT, Elo wide and Team, W–L, Elo narrow, in the All table", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    const tables = standingsTables(standings);
    expect(tables).toHaveLength(1);
    for (const table of tables) {
      expect(views(table)).toEqual({ wide: WIDE, narrow: NARROW });
      expectColumnsAgree(table);
    }
    expect(tableProblems(standings)).toEqual([]);
  });

  it("marks W, L and PCT wide-only and W–L narrow-only; Team, Elo and the chevron neither", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    for (const table of standingsTables(standings)) {
      const cells = headerCells(table);
      const byLabel = new Map(cells.map((cell) => [text(cell), cell]));
      for (const label of ["W", "L", "PCT"]) {
        const cell = byLabel.get(label);
        expect(cell, `a ${label} header`).toBeDefined();
        expect(isWide(cell as Element), `${label} is wide-only`).toBe(true);
        expect(isNarrow(cell as Element), `${label} is not narrow-only`).toBe(
          false,
        );
      }
      const wl = byLabel.get(W_L);
      expect(wl, "a W–L header").toBeDefined();
      expect(isNarrow(wl as Element)).toBe(true);
      expect(isWide(wl as Element)).toBe(false);
      for (const label of ["Team", "FR"]) {
        const cell = byLabel.get(label) as Element;
        expect(
          isWide(cell) || isNarrow(cell),
          `${label} shows at every width`,
        ).toBe(false);
      }
      const chevron = cells[cells.length - 1];
      expect(text(chevron), "the chevron column's header is empty").toBe("");
      expect(isWide(chevron) || isNarrow(chevron)).toBe(false);
      expect(
        cells.filter((cell) => text(cell) === ""),
        "one empty header cell, the chevron's",
      ).toHaveLength(1);
    }
  });

  it("titles the FR header 'Fanwire Rating'", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    for (const table of standingsTables(standings)) {
      const elo = headerCells(table).find((cell) => text(cell) === "FR");
      expect(elo?.querySelector('abbr[title="Fanwire Rating"]')).not.toBeNull();
    }
  });

  it("fills each column: 64, 18, .780, 64–18, and the rating", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);
    const east = tableCaptioned(standings, /^All teams$/);
    const west = tableCaptioned(standings, /^All teams$/);
    const boston = rowFor(east, CELTICS);

    expect(text(cellUnder(east, boston, "W"))).toBe("64");
    expect(text(cellUnder(east, boston, "L"))).toBe("18");
    expect(text(cellUnder(east, boston, "PCT"))).toBe(".780");
    expect(text(cellUnder(east, boston, W_L))).toBe(`64${EN_DASH}18`);
    expect(text(cellUnder(east, boston, "FR"))).toBe("1712");
    expect(text(cellUnder(east, rowFor(east, NETS), "FR"))).toBe("1438");
    expect(text(cellUnder(west, rowFor(west, NUGGETS), "FR"))).toBe("1655");
  });

  it("shows – for a team with no rating that season", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);
    const east = tableCaptioned(standings, /^All teams$/);

    expect(text(cellUnder(east, rowFor(east, RAPTORS), "FR"))).toBe(EN_DASH);
  });

  it("has no GB, Home, Away or Division, and no More stats / Fewer stats control", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    for (const table of standingsTables(standings)) {
      const labels = headerCells(table).map((cell) => text(cell));
      for (const gone of ["GB", "Home", "Away", "Division"])
        expect(labels, `no ${gone} column`).not.toContain(gone);
    }
    expect(standings.querySelector('abbr[title="Games behind"]')).toBeNull();
    expect(text(standings)).not.toMatch(/games behind/i);
    expect(text(standings)).not.toMatch(/\bAtlantic\b|\bNorthwest\b/);
    expect(within(standings).queryAllByRole("button")).toEqual([]);
    expect(screen.queryByRole("button", { name: /more stats/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /fewer stats/i })).toBeNull();
  });

  it("keeps the captions, the order, the tie-break line, the row links and the chevrons", async () => {
    openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    const east = tableCaptioned(standings, /^All teams$/);
    expect(bodyRows(east).map((row) => within(row).getByRole("link"))).toEqual(
      [CELTICS, NUGGETS, MAVERICKS, SUNS, NETS, RAPTORS].map((team) =>
        within(east).getByRole("link", { name: new RegExp(team.name) }),
      ),
    );
    for (const row of bodyRows(east)) {
      expect(within(row).getAllByRole("link")).toHaveLength(1);
      const last = row.cells[row.cells.length - 1];
      expect(last.querySelector("svg")).not.toBeNull();
    }
    expect(text(standings)).toContain(`Ties broken by: ${TIE_BREAK}.`);
  });
});

describe("the Elo column when there are no ratings", () => {
  it("is absent with predictions off (the one ratings request 404s), the rest of the table unchanged", async () => {
    const { stubs } = openSeasons(undefined, { predictions: "off" });
    const standings = await standingsRegion();
    await waitFor(() => expect(stubs.ratings.requests).toHaveLength(1));
    await settle();

    for (const table of standingsTables(standings)) {
      expect(views(table)).toEqual({
        wide: WIDE_NO_ELO,
        narrow: NARROW_NO_ELO,
      });
      expectColumnsAgree(table);
    }
    expect(standings.querySelector('abbr[title="Fanwire Rating"]')).toBeNull();
    expect(text(standings)).not.toMatch(/\bFR\b/);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(stubs.ratings.requests.map((request) => request.path)).toEqual([
      { season: SEASON },
    ]);
    const east = tableCaptioned(standings, /^All teams$/);
    expect(text(cellUnder(east, rowFor(east, CELTICS), W_L))).toBe(
      `64${EN_DASH}18`,
    );
  });

  it("is absent when the ratings read fails, the rest of the table unchanged", async () => {
    const ratings = ratingsStub();
    ratings.fail();
    openSeasons(undefined, { ratings });
    const standings = await standingsRegion();
    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await settle();

    for (const table of standingsTables(standings)) {
      expect(views(table)).toEqual({
        wide: WIDE_NO_ELO,
        narrow: NARROW_NO_ELO,
      });
      expectColumnsAgree(table);
    }
    expect(text(standings)).not.toMatch(/\bFR\b/);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("the ratings read", () => {
  it("is one request for the season, across All, East, West and All", async () => {
    const { stubs, user } = openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    await user.click(conferenceTab("East"));
    await user.click(conferenceTab("West"));
    await user.click(conferenceTab("All"));
    await eloShown(await standingsRegion());
    await settle();

    expect(stubs.ratings.requests.map((request) => request.path)).toEqual([
      { season: SEASON },
    ]);
    expect(stubs.standings.requests).toHaveLength(1);
  });

  it("never holds back the standings: the table is drawn while the ratings are pending", async () => {
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const held = http.get("*/ratings/teams", async ({ request }) => {
      await gate;
      return HttpResponse.json(
        testRatings(new URL(request.url).searchParams.get("season") ?? ""),
      );
    });
    renderAppAt(`/stats/seasons?season=${SEASON}`, "anonymous", [
      teamsAre(statsTeams()),
      predictionsOn().handler,
      seasonsStub().handler,
      championStub({ [SEASON]: testChampion(SEASON) }).handler,
      standingsStub().handler,
      teamSeasonStub().handler,
      held,
    ]);

    const standings = await standingsRegion();
    const east = tableCaptioned(standings, /^All teams$/);
    expect(bodyRows(east)).toHaveLength(6);
    expect(
      within(east).getByRole("link", { name: new RegExp(CELTICS.name) }),
    ).toBeVisible();

    release();
    await eloShown(standings);
  });
});

// ------------------------------------------------------------ team level

/** The team level's record list: the `dl` whose first term is Record. */
function recordList(): HTMLElement {
  const lists = [...screen.getByRole("main").querySelectorAll("dl")];
  const found = lists.find((dl) => text(dl.querySelector("dt")) === "Record");
  if (found === undefined) throw new Error("no record list");
  return found as HTMLElement;
}

/** The record list's pairs, as [term, description], in order. */
function pairs(dl: HTMLElement): [string, string][] {
  return [...dl.querySelectorAll("dt")].map((dt) => {
    const dd = dt.nextElementSibling;
    expect(dd?.tagName, `${text(dt)} has its description`).toBe("DD");
    return [text(dt), text(dd)];
  });
}

async function teamLevel(team: TeamOut = CELTICS): Promise<HTMLElement> {
  await screen.findByRole("heading", { name: new RegExp(team.name) });
  await screen.findByText("Record", { selector: "dt" });
  return screen.getByRole("main");
}

const TEAM_PATH = `/stats/seasons?season=${SEASON}&team=${CELTICS.id}`;

describe("the team level (items 3, 4 and 5)", () => {
  it("ends the record list with the team's Elo", async () => {
    openSeasons(TEAM_PATH);
    await teamLevel();

    await waitFor(() =>
      expect(pairs(recordList())).toEqual([
        ["Record", "64-18"],
        ["Home", "37-4"],
        ["Away", "27-14"],
        ["Fanwire Rating", "1712"],
      ]),
    );
  });

  // FRONTEND-082 changed this: the rating row renders only when the season's
  // ratings include this team, so a team missing from a non-empty list has no
  // Elo pair (it used to show "–").
  it("has no Elo pair for a team with no rating that season", async () => {
    const { stubs } = openSeasons(
      `/stats/seasons?season=${SEASON}&team=${RAPTORS.id}`,
    );
    await teamLevel(RAPTORS);
    await waitFor(() => expect(stubs.ratings.requests).toHaveLength(1));
    await settle();

    expect(pairs(recordList()).map(([term]) => term)).toEqual([
      "Record",
      "Home",
      "Away",
    ]);
  });

  it("has no Elo pair with predictions off", async () => {
    const { stubs } = openSeasons(TEAM_PATH, { predictions: "off" });
    await teamLevel();
    await waitFor(() => expect(stubs.ratings.requests).toHaveLength(1));
    await settle();

    expect(pairs(recordList()).map(([term]) => term)).toEqual([
      "Record",
      "Home",
      "Away",
    ]);
    expect(stubs.ratings.requests).toHaveLength(1);
  });

  it("has no Elo pair when the ratings read fails", async () => {
    const ratings = ratingsStub();
    ratings.fail();
    openSeasons(TEAM_PATH, { ratings });
    await teamLevel();
    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await settle();

    expect(pairs(recordList()).map(([term]) => term)).toEqual([
      "Record",
      "Home",
      "Away",
    ]);
  });

  it("has no 'Record after each game', and keeps the chart and its name", async () => {
    openSeasons(TEAM_PATH);
    const main = await teamLevel();

    const chart = await screen.findByRole("img", {
      name: `Wins and losses after each game, ${CELTICS.name}, ${SEASON}`,
    });
    expect(chart).toBeVisible();
    expect(screen.queryByText(/record after each game/i)).toBeNull();
    expect(main.querySelector("details")).toBeNull();
    expect(main.querySelector("summary")).toBeNull();
    expect(tablesCaptioned(main, /record after each game/i)).toEqual([]);
  });

  it("puts an h3 'Games' after the chart, directly above the game cards, naming their list", async () => {
    openSeasons(TEAM_PATH);
    await teamLevel();
    const chart = await screen.findByRole("img", { name: /wins and losses/i });

    const heading = screen.getByRole("heading", { level: 3, name: "Games" });
    const list = screen.getByRole("list", { name: "Games" });
    expect(
      within(list)
        .getAllByRole("link")
        .map(
          (link) => new URL(link.getAttribute("href") ?? "", "http://x.test"),
        )
        .map((href) => href.pathname),
    ).toEqual(testTeamSeason().games.map((game) => `/games/${game.game_id}`));

    expect(
      chart.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING,
      "the heading comes after the chart",
    ).toBeTruthy();
    expect(
      heading.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING,
      "the list comes after the heading",
    ).toBeTruthy();
    // Directly above: nothing that reads between the heading and the cards.
    const between = document.createRange();
    between.setStartAfter(heading);
    between.setEndBefore(list);
    expect(between.toString().trim()).toBe("");
    expect(
      screen.getAllByRole("heading", { name: "Games" }),
      "one Games heading",
    ).toHaveLength(1);
  });

  it("has no Games heading when the team played no games", async () => {
    openSeasons(TEAM_PATH, {
      teamSeason: teamSeasonStub((_teamId, season) => ({
        ...testTeamSeason(CELTICS, season),
        games: [],
      })),
    });
    const main = await teamLevel();

    await waitFor(() => expect(text(main)).toMatch(/played no games/i));
    expect(screen.queryByRole("heading", { name: "Games" })).toBeNull();
  });

  it("shares the season's one ratings request with the standings", async () => {
    const { stubs, user } = openSeasons();
    const standings = await standingsRegion();
    await eloShown(standings);

    await user.click(
      within(standings).getByRole("link", { name: new RegExp(CELTICS.name) }),
    );
    await teamLevel();
    await waitFor(() =>
      expect(pairs(recordList()).at(-1)).toEqual(["Fanwire Rating", "1712"]),
    );
    await settle();

    expect(stubs.ratings.requests).toHaveLength(1);
  });
});

// --------------------------------------------------------- compose picker

describe("in the compose picker's shape (no levelHref)", () => {
  const pickerAdapter: StatsNavAdapter = {
    gameLink: (gameId: number, children: ReactNode) => (
      <a href={`#game-${gameId}`}>{children}</a>
    ),
    playerLink: (playerId: number, children: ReactNode) => (
      <a href={`#player-${playerId}`}>{children}</a>
    ),
  };

  it("draws the same columns, with Elo, and each row's one control is a button", async () => {
    const ratings = ratingsStub();
    server.use(
      predictionsOn().handler,
      teamsAre(statsTeams()),
      seasonsStub().handler,
      championStub({ [SEASON]: testChampion(SEASON) }).handler,
      standingsStub().handler,
      teamSeasonStub().handler,
      ratings.handler,
    );
    render(
      <QueryClientProvider client={createTestQueryClient()}>
        <StatsNavigator
          stack={[{ kind: "season", season: SEASON, conf: "all" }]}
          open={() => {}}
          replace={() => {}}
          pop={() => {}}
          adapter={pickerAdapter}
        />
      </QueryClientProvider>,
    );
    const standings = await standingsRegion();
    await eloShown(standings);

    for (const table of standingsTables(standings)) {
      expect(views(table)).toEqual({ wide: WIDE, narrow: NARROW });
      expectColumnsAgree(table);
      for (const row of bodyRows(table)) {
        expect(within(row).queryAllByRole("link")).toEqual([]);
        expect(within(row).getAllByRole("button")).toHaveLength(1);
      }
    }
    expect(
      within(standings).queryByRole("button", { name: /stats/i }),
    ).toBeNull();
    expect(ratings.requests).toHaveLength(1);
  });
});

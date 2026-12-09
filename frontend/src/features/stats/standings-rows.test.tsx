/**
 * FRONTEND-070 (UI review F3, with F2's shared row and expand control): the
 * standings on Stats › Seasons, through the real route table, and the same
 * season level in the compose picker's shape (no addresses, so buttons).
 *
 * The interface this file pins:
 *
 * - **Columns by width** (FRONTEND-080 changed this: no GB, no Home, Away or
 *   Division, no toggle). Each conference table holds Team, W, L, PCT (each
 *   `StatsNav.module.css`'s `wideOnly`) and W–L (`narrowOnly`), then the
 *   chevron cell; with predictions off, as here, no Elo. So a desktop reads
 *   Team, W, L, PCT and a phone Team, W–L. W–L is one figure joined by an en
 *   dash ("64–18"). The Elo column and the CSS are
 *   `seasons-feedback.test.tsx`'s and `seasons-feedback-css.test.ts`'s.
 * - **Every row is the shared row**: the `tr` carries `StatRow.module.css`'s
 *   `row` class (its rules are `components/ui/stat-row-css.test.ts`'s), holds
 *   exactly one interactive element, the team name's `LevelLink` in the row
 *   header, named by the team, and ends with a cell holding FRONTEND-069's
 *   `LinkChevron`. On Stats it is a link to
 *   `/stats/seasons?season=<season>&team=<id>`; in the picker, a button that
 *   opens the team level. Every team stays, in the conference's order.
 * - **No "More stats" control** (FRONTEND-080 removed FRONTEND-070's
 *   `ExpandToggle`): no button in the Standings section, and All / East /
 *   West make no request.
 * - The captions and the "Ties broken by" line are unchanged.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { StatsNavigator } from "../../components/stats-nav/StatsNavigator";
import type {
  StatsLevel,
  StatsNavAdapter,
} from "../../components/stats-nav/types";
import navStyles from "../../components/stats-nav/StatsNav.module.css";
import linkChevronStyles from "../../components/ui/LinkChevron.module.css";
import statRowStyles from "../../components/ui/StatRow.module.css";
import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import {
  CELTICS,
  MAVERICKS,
  NETS,
  NUGGETS,
  RAPTORS,
  SUNS,
  TIE_BREAK,
  championStub,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  type TeamOut,
} from "../../test/stats";
import {
  bodyRows,
  columnHeaders,
  figure,
  rowText,
  tableCaptioned,
  tableProblems,
} from "../../test/tables";

const SEASON = "2023-24";
const EN_DASH = String.fromCodePoint(0x2013);

// FRONTEND-080 changed these: one set of columns, split by width (no GB, no
// "More stats"). Predictions are off throughout this file, so no Elo.
const WIDE_HEADERS = ["Team", "W", "L", "PCT"];
const NARROW_HEADERS = ["Team", `W${EN_DASH}L`];

const CONFERENCES: [string, TeamOut[]][] = [
  ["Eastern", [CELTICS, NETS, RAPTORS]],
  ["Western", [NUGGETS, MAVERICKS, SUNS]],
];

function openSeasons(path = `/stats/seasons?season=${SEASON}`) {
  const stubs = {
    seasons: seasonsStub(),
    champion: championStub({ [SEASON]: testChampion(SEASON) }),
    standings: standingsStub(),
    teamSeason: teamSeasonStub(),
  };
  const { router } = renderAppAt(path, "anonymous", [
    teamsAre(statsTeams()),
    ...Object.values(stubs).map((stub) => stub.handler),
  ]);
  return { stubs, router, user: userEvent.setup() };
}

async function standingsRegion(): Promise<HTMLElement> {
  const standings = await screen.findByRole("region", { name: "Standings" });
  await within(standings).findAllByRole("table");
  return standings;
}

function standingsTables(standings: HTMLElement): HTMLTableElement[] {
  return within(standings).getAllByRole("table") as HTMLTableElement[];
}

/** The column headers that carry text (the chevron column has none). */
function namedHeaders(table: HTMLTableElement): string[] {
  return columnHeaders(table).filter((label) => label !== "");
}

/** The header texts left when the cells with class `hidden` are display: none. */
function shownHeaders(table: HTMLTableElement, hidden: string): string[] {
  return [...(table.tHead?.querySelectorAll('th[scope="col"]') ?? [])]
    .filter((th) => !th.classList.contains(hidden))
    .map((th) => text(th))
    .filter((label) => label !== "");
}

/** A desktop's headers (narrow-only hidden) and a phone's (wide-only hidden). */
function views(table: HTMLTableElement): { wide: string[]; narrow: string[] } {
  return {
    wide: shownHeaders(table, navStyles.narrowOnly),
    narrow: shownHeaders(table, navStyles.wideOnly),
  };
}

function interactive(element: HTMLElement): HTMLElement[] {
  return [
    ...within(element).queryAllByRole("link"),
    ...within(element).queryAllByRole("button"),
  ];
}

function rowFor(table: HTMLTableElement, team: TeamOut): HTMLTableRowElement {
  const found = bodyRows(table).find((row) => rowText(row).includes(team.name));
  if (found === undefined) throw new Error(`no row for ${team.name}`);
  return found;
}

/** The text of the cell under the header `label`. */
function cellUnder(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
  label: string,
): string {
  const index = columnHeaders(table).indexOf(label);
  expect(index, `a "${label}" column`).toBeGreaterThanOrEqual(0);
  return text(row.cells[index]);
}

/** An element's text as one reads it: textContent, whitespace collapsed. */
function text(element: Element): string {
  return (element.textContent ?? "").replace(/\s+/g, " ").trim();
}

/** Every body row is the shared row: its class, one control in the row header, the chevron last. */
function expectSharedRows(
  table: HTMLTableElement,
  teams: TeamOut[],
  role: "link" | "button",
): void {
  const rows = bodyRows(table);
  expect(rows).toHaveLength(teams.length);
  rows.forEach((row, index) => {
    const team = teams[index];
    expect(row, `${team.name}'s row`).toHaveClass(statRowStyles.row);
    const controls = interactive(row);
    expect(controls, `${team.name}: one control a row`).toHaveLength(1);
    expect(controls[0]).toHaveRole(role);
    expect(controls[0]).toHaveAccessibleName(new RegExp(team.name));
    const header = row.querySelector('th[scope="row"]');
    expect(header, `${team.name}: a row header`).not.toBeNull();
    expect(header?.contains(controls[0])).toBe(true);

    const last = row.cells[row.cells.length - 1];
    expect(last).not.toBe(header);
    const chevron = last.querySelector("svg");
    expect(
      chevron,
      `${team.name}: the chevron in the last cell`,
    ).not.toBeNull();
    expect(chevron).toHaveAttribute("aria-hidden", "true");
    expect(chevron).toHaveClass(linkChevronStyles.chevron);
  });
}

function conferenceTab(name: string): HTMLElement {
  return within(screen.getByRole("tablist", { name: "Conference" })).getByRole(
    "tab",
    { name },
  );
}

// FRONTEND-080 changed this block: it pinned FRONTEND-070's default view
// (Team, W–L, GB, and no PCT, Home, Away or Division); the table now holds
// both views' cells, and the width picks one.
describe("the standings' columns (F3, FRONTEND-080)", () => {
  it("reads Team, W, L, PCT wide and Team, W–L narrow, with no GB, Home, Away or Division", async () => {
    openSeasons();
    const standings = await standingsRegion();

    const tables = standingsTables(standings);
    expect(tables).toHaveLength(2);
    for (const table of tables) {
      expect(views(table)).toEqual({
        wide: WIDE_HEADERS,
        narrow: NARROW_HEADERS,
      });
      for (const gone of ["GB", "Home", "Away", "Division"])
        expect(namedHeaders(table)).not.toContain(gone);
    }
    expect(rowText(standings)).not.toMatch(/\bAtlantic\b|\bNorthwest\b/);
    expect(tableProblems(standings)).toEqual([]);
  });

  it("shows W–L as one figure with an en dash, and W, L and PCT as figures", async () => {
    openSeasons();
    const standings = await standingsRegion();
    const east = tableCaptioned(standings, /eastern/i);
    const west = tableCaptioned(standings, /western/i);

    const wl = `W${EN_DASH}L`;
    expect(cellUnder(east, rowFor(east, CELTICS), wl)).toBe(`64${EN_DASH}18`);
    expect(cellUnder(east, rowFor(east, NETS), wl)).toBe(`32${EN_DASH}50`);
    expect(cellUnder(west, rowFor(west, MAVERICKS), wl)).toBe(`50${EN_DASH}32`);
    expect(cellUnder(east, rowFor(east, CELTICS), "W")).toBe("64");
    expect(cellUnder(east, rowFor(east, CELTICS), "L")).toBe("18");
    expect(cellUnder(east, rowFor(east, CELTICS), "PCT")).toBe(".780");
    expect(cellUnder(west, rowFor(west, NUGGETS), "PCT")).toMatch(
      figure(".695"),
    );
  });

  it("keeps the captions and the tie-break line", async () => {
    openSeasons();
    const standings = await standingsRegion();

    tableCaptioned(standings, /^Eastern Conference$/);
    tableCaptioned(standings, /^Western Conference$/);
    expect(text(standings)).toContain(`Ties broken by: ${TIE_BREAK}.`);
  });
});

describe("each standings row is one link to the team (F2, F3)", () => {
  it.each(CONFERENCES)(
    "%s: every team, in order, is a shared row whose one control is its link, ending in the chevron",
    async (conference, teams) => {
      openSeasons();
      const standings = await standingsRegion();

      expectSharedRows(
        tableCaptioned(standings, new RegExp(conference, "i")),
        teams,
        "link",
      );
    },
  );

  it("links each row to /stats/seasons?season=…&team=<id>", async () => {
    openSeasons();
    const standings = await standingsRegion();

    for (const table of standingsTables(standings))
      for (const row of bodyRows(table)) {
        const link = within(row).getByRole("link");
        const team = statsTeams().find((t) =>
          new RegExp(t.name).test(link.textContent ?? ""),
        );
        expect(team, `a team for ${link.textContent}`).toBeDefined();
        const href = new URL(link.getAttribute("href") ?? "", "http://x.test");
        expect(href.pathname).toBe("/stats/seasons");
        expect(href.searchParams.get("season")).toBe(SEASON);
        expect(href.searchParams.get("team")).toBe(String(team?.id));
      }
  });

  it("opens the team level from the row's link", async () => {
    const { router, stubs, user } = openSeasons();
    const standings = await standingsRegion();

    await user.click(
      within(standings).getByRole("link", { name: new RegExp(NETS.name) }),
    );

    await waitFor(() =>
      expect(
        new URLSearchParams(router.state.location.search).get("team"),
      ).toBe(String(NETS.id)),
    );
    await waitFor(() => expect(stubs.teamSeason.requests).toHaveLength(1));
  });
});

// FRONTEND-080 replaced the five "More stats" tests that stood here (the
// toggle above the tables, its eight expanded columns, Fewer stats, its state
// across East, West and All, and its request count): the human removed the
// control, and the width now picks the columns.
describe("no More stats control (FRONTEND-080)", () => {
  it("has no button in the Standings section, and the conference tabs make no request", async () => {
    const { stubs, user } = openSeasons();
    const standings = await standingsRegion();
    await within(
      await screen.findByRole("region", { name: "Champion" }),
    ).findByText(/Boston Celtics/);

    expect(within(standings).queryAllByRole("button")).toEqual([]);
    expect(screen.queryByRole("button", { name: /more stats/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /fewer stats/i })).toBeNull();

    await user.click(conferenceTab("East"));
    await user.click(conferenceTab("West"));
    await user.click(conferenceTab("All"));
    for (const table of standingsTables(await standingsRegion()))
      expect(views(table)).toEqual({
        wide: WIDE_HEADERS,
        narrow: NARROW_HEADERS,
      });
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(stubs.standings.requests).toHaveLength(1);
    expect(stubs.champion.requests).toHaveLength(1);
    expect(stubs.teamSeason.requests).toEqual([]);
  });
});

describe("in the compose picker's shape (no levelHref), each row is one button", () => {
  /** The picker's adapter: no addresses, so a level control is a button. */
  const pickerAdapter: StatsNavAdapter = {
    gameLink: (gameId: number, children: ReactNode) => (
      <a href={`#game-${gameId}`}>{children}</a>
    ),
    playerLink: (playerId: number, children: ReactNode) => (
      <a href={`#player-${playerId}`}>{children}</a>
    ),
  };

  function renderPicker() {
    server.use(
      teamsAre(statsTeams()),
      seasonsStub().handler,
      championStub({ [SEASON]: testChampion(SEASON) }).handler,
      standingsStub().handler,
      teamSeasonStub().handler,
    );
    const opened: StatsLevel[] = [];
    render(
      <QueryClientProvider client={createTestQueryClient()}>
        <StatsNavigator
          stack={[{ kind: "season", season: SEASON, conf: "all" }]}
          open={(level) => opened.push(level)}
          replace={() => {}}
          pop={() => {}}
          adapter={pickerAdapter}
        />
      </QueryClientProvider>,
    );
    return { opened, user: userEvent.setup() };
  }

  // FRONTEND-080 changed this test: it pressed More stats and read the eight
  // columns; there is no toggle now, and the width picks the columns.
  it("draws the same shared rows and columns, each control a button named by the team", async () => {
    renderPicker();
    const standings = await standingsRegion();

    for (const [conference, teams] of CONFERENCES) {
      const table = tableCaptioned(standings, new RegExp(conference, "i"));
      expect(views(table)).toEqual({
        wide: WIDE_HEADERS,
        narrow: NARROW_HEADERS,
      });
      expectSharedRows(table, teams, "button");
    }
    expect(
      within(standings).queryByRole("button", { name: /stats/i }),
    ).toBeNull();
  });

  it("opens the team level from the row's button", async () => {
    const { opened, user } = renderPicker();
    const standings = await standingsRegion();

    await user.click(
      within(standings).getByRole("button", { name: new RegExp(SUNS.name) }),
    );

    expect(opened).toEqual([{ kind: "team", season: SEASON, teamId: SUNS.id }]);
  });
});

/**
 * FRONTEND-070 (UI review F3, with F2's shared row and expand control): the
 * standings on Stats › Seasons, through the real route table, and the same
 * season level in the compose picker's shape (no addresses, so buttons).
 *
 * The interface this file pins:
 *
 * - **By default** each conference table has three column headers with text,
 *   Team, W–L and GB, plus the chevron cell (a header with no text, if any).
 *   PCT, Home, Away and Division are not shown. W–L is one figure joined by an
 *   en dash ("64–18"); GB is "–" for the leader.
 * - **Every row is the shared row**: the `tr` carries `StatRow.module.css`'s
 *   `row` class (its rules are `components/ui/stat-row-css.test.ts`'s), holds
 *   exactly one interactive element, the team name's `LevelLink` in the row
 *   header, named by the team, and ends with a cell holding FRONTEND-069's
 *   `LinkChevron`. On Stats it is a link to
 *   `/stats/seasons?season=<season>&team=<id>`; in the picker, a button that
 *   opens the team level. Every team stays, in the conference's order.
 * - **One `ExpandToggle`**, "More stats", inside the Standings section and
 *   above the tables, with `aria-expanded` and `aria-controls` covering every
 *   standings table shown. Expanded ("Fewer stats"), each table shows today's
 *   eight columns (Team, W, L, PCT, GB, Home, Away, Division) and keeps the
 *   row link and the chevron. The state is local: it survives All / East /
 *   West and makes no request. Pressing again returns the default.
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

const DEFAULT_HEADERS = ["Team", `W${EN_DASH}L`, "GB"];
const EXPANDED_HEADERS = [
  "Team",
  "W",
  "L",
  "PCT",
  "GB",
  "Home",
  "Away",
  "Division",
];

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

function toggle(standings: HTMLElement, name: string | RegExp): HTMLElement {
  return within(standings).getByRole("button", { name });
}

/** The elements `aria-controls` names, each one present. */
function controlled(button: HTMLElement): HTMLElement[] {
  const ids = (button.getAttribute("aria-controls") ?? "")
    .split(/\s+/)
    .filter((id) => id !== "");
  expect(ids.length, "aria-controls names something").toBeGreaterThan(0);
  return ids.map((id) => {
    const element = document.getElementById(id);
    expect(element, `#${id} exists`).not.toBeNull();
    return element as HTMLElement;
  });
}

function expectControlsEveryTable(
  button: HTMLElement,
  tables: HTMLTableElement[],
): void {
  const targets = controlled(button);
  for (const table of tables)
    expect(
      targets.some((target) => target.contains(table)),
      `the toggle controls ${table.caption?.textContent}`,
    ).toBe(true);
}

function conferenceTab(name: string): HTMLElement {
  return within(screen.getByRole("tablist", { name: "Conference" })).getByRole(
    "tab",
    { name },
  );
}

describe("the standings' default columns (F3)", () => {
  it("shows Team, W–L and GB in each conference table, and no PCT, Home, Away or Division", async () => {
    openSeasons();
    const standings = await standingsRegion();

    const tables = standingsTables(standings);
    expect(tables).toHaveLength(2);
    for (const table of tables)
      expect(namedHeaders(table)).toEqual(DEFAULT_HEADERS);
    expect(rowText(standings)).not.toMatch(figure(".780"));
    expect(rowText(standings)).not.toMatch(/\bAtlantic\b|\bNorthwest\b/);
    expect(tableProblems(standings)).toEqual([]);
  });

  it("shows W–L as one figure with an en dash, and GB as – for the leader", async () => {
    openSeasons();
    const standings = await standingsRegion();
    const east = tableCaptioned(standings, /eastern/i);
    const west = tableCaptioned(standings, /western/i);

    const wl = `W${EN_DASH}L`;
    expect(cellUnder(east, rowFor(east, CELTICS), wl)).toBe(`64${EN_DASH}18`);
    expect(cellUnder(east, rowFor(east, NETS), wl)).toBe(`32${EN_DASH}50`);
    expect(cellUnder(east, rowFor(east, CELTICS), "GB")).toBe(EN_DASH);
    expect(cellUnder(east, rowFor(east, NETS), "GB")).toBe("32");
    expect(cellUnder(west, rowFor(west, NUGGETS), "GB")).toBe(EN_DASH);
    expect(cellUnder(west, rowFor(west, MAVERICKS), wl)).toBe(`50${EN_DASH}32`);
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

describe("More stats (F2's ExpandToggle on the standings)", () => {
  it("is one button inside the Standings section, above the tables, collapsed, controlling every table", async () => {
    openSeasons();
    const standings = await standingsRegion();

    const button = toggle(standings, "More stats");
    expect(button).toHaveAttribute("aria-expanded", "false");
    const tables = standingsTables(standings);
    for (const table of tables)
      expect(
        button.compareDocumentPosition(table) &
          Node.DOCUMENT_POSITION_FOLLOWING,
        "the toggle comes before the table",
      ).toBeTruthy();
    expectControlsEveryTable(button, tables);
    expect(
      within(standings).getAllByRole("button", { name: /stats/i }),
    ).toHaveLength(1);
  });

  it("expanded, shows today's eight columns, keeps the row links and chevrons, and keeps focus", async () => {
    const { user } = openSeasons();
    const standings = await standingsRegion();

    await user.click(toggle(standings, "More stats"));

    const button = toggle(standings, "Fewer stats");
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveFocus();
    const tables = standingsTables(standings);
    expect(tables).toHaveLength(2);
    for (const table of tables)
      expect(namedHeaders(table)).toEqual(EXPANDED_HEADERS);
    expectControlsEveryTable(button, tables);
    for (const [conference, teams] of CONFERENCES)
      expectSharedRows(
        tableCaptioned(standings, new RegExp(conference, "i")),
        teams,
        "link",
      );

    const east = tableCaptioned(standings, /eastern/i);
    const boston = rowFor(east, CELTICS);
    expect(cellUnder(east, boston, "W")).toBe("64");
    expect(cellUnder(east, boston, "L")).toBe("18");
    expect(cellUnder(east, boston, "PCT")).toBe(".780");
    expect(cellUnder(east, boston, "Home")).toMatch(/^37[-–]4$/);
    expect(cellUnder(east, boston, "Away")).toMatch(/^27[-–]14$/);
    expect(cellUnder(east, boston, "Division")).toBe("Atlantic");
    expect(tableProblems(standings)).toEqual([]);
  });

  it("pressing Fewer stats returns the default columns", async () => {
    const { user } = openSeasons();
    const standings = await standingsRegion();

    await user.click(toggle(standings, "More stats"));
    await user.click(toggle(standings, "Fewer stats"));

    const button = toggle(standings, "More stats");
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
    for (const table of standingsTables(standings))
      expect(namedHeaders(table)).toEqual(DEFAULT_HEADERS);
  });

  it("stays open across East, West and All", async () => {
    const { user } = openSeasons();
    const standings = await standingsRegion();
    await user.click(toggle(standings, "More stats"));

    for (const [tab, captions] of [
      ["East", [/eastern/i]],
      ["West", [/western/i]],
      ["All", [/eastern/i, /western/i]],
    ] as const) {
      await user.click(conferenceTab(tab));
      const region = await standingsRegion();
      await waitFor(() =>
        expect(standingsTables(region)).toHaveLength(captions.length),
      );
      const button = toggle(region, "Fewer stats");
      expect(button).toHaveAttribute("aria-expanded", "true");
      for (const caption of captions) {
        const table = tableCaptioned(region, caption);
        expect(namedHeaders(table)).toEqual(EXPANDED_HEADERS);
      }
      expectControlsEveryTable(button, standingsTables(region));
    }
  });

  it("makes no request: the standings and the champion are read once", async () => {
    const { stubs, user } = openSeasons();
    const standings = await standingsRegion();
    await within(
      await screen.findByRole("region", { name: "Champion" }),
    ).findByText(/Boston Celtics/);

    await user.click(toggle(standings, "More stats"));
    await user.click(conferenceTab("East"));
    await user.click(conferenceTab("All"));
    await user.click(toggle(await standingsRegion(), "Fewer stats"));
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

  it("draws the same shared rows, each control a button named by the team, and More stats", async () => {
    const { user } = renderPicker();
    const standings = await standingsRegion();

    for (const [conference, teams] of CONFERENCES) {
      const table = tableCaptioned(standings, new RegExp(conference, "i"));
      expect(namedHeaders(table)).toEqual(DEFAULT_HEADERS);
      expectSharedRows(table, teams, "button");
    }

    await user.click(toggle(standings, "More stats"));
    for (const [conference, teams] of CONFERENCES) {
      const table = tableCaptioned(standings, new RegExp(conference, "i"));
      expect(namedHeaders(table)).toEqual(EXPANDED_HEADERS);
      expectSharedRows(table, teams, "button");
    }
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

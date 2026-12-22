/**
 * FRONTEND-081: the player's "See all" stats page, `/players/:playerId/stats`,
 * as the human specified it (2026-12-09, item 7: "nothing more, nothing
 * less"), through the real route table.
 *
 * The interface this file pins (`.ai/tasks/FRONTEND-081/task.json`):
 *
 * - **Route.** `/players/:playerId/stats` renders `PlayerStatsPage`
 *   (`features/players/PlayerStatsPage.tsx`, a lazy route). It reads only
 *   `GET /events/players/{id}` (the player page's query key,
 *   `playerKey(id)`), never the games read; coming from the player page it
 *   makes no second player request. An unknown or malformed id shows the
 *   player page's not-found state ("Player not found", "Search for a
 *   player"). Stats is the current nav item.
 * - **Heading.** The `h1` is "<name>: Stats" ("LeBron James: Stats"). Above
 *   it (before it in the document, outside it), a standalone link back to
 *   `/players/<id>` whose accessible name holds the player's name, ending in
 *   FRONTEND-069's chevron (exactly one `svg[aria-hidden="true"]`).
 * - **Sections.** The page's `h2`s are exactly "Regular Season Averages",
 *   "Regular Season Totals", then, when the player has any playoff line,
 *   "Playoff Averages" and "Playoff Totals"; each is followed by its table,
 *   whose `caption` is the same text, before the next `h2`. Each table is a
 *   `ScrollTable`: a `role="region"` named by the caption, `tabIndex` 0.
 * - **Rows.** One `tbody` row per line of that game type, oldest season
 *   first, its row header (`th scope="row"`) the season ("2003-04"). The
 *   Career row (`th scope="row"` "Career", from `career_regular` or
 *   `career_playoffs`) is the one row of the table's `tfoot`.
 * - **Averages columns:** SEASON, TEAM, GP, GS, MIN, FG, FG%, 3PT, 3P%, FT,
 *   FT%, OR, DR, REB, AST, BLK, STL, PF, TO, PTS. FG, 3PT and FT are
 *   made–attempted per game to one place with an en dash ("8.5–19.8"), from
 *   the totals over `games_played`; percentages to one place ("47.5", "–"
 *   when null); GP and GS whole; the rest per game to one place.
 * - **Totals columns:** SEASON, TEAM, FG, FG%, 3PT, 3P%, FT, FT%, OR, DR, REB,
 *   AST, BLK, STL, PF, TO, PTS, whole numbers ("397–835").
 * - **TEAM** holds each team's `TeamIcon` then its abbreviation, in the order
 *   played; the Career row's TEAM cell is empty.
 * - **The stylesheet** is `PlayerStatsPage.module.css`: tokens only, mobile
 *   first, a scroll region with `overflow-x: auto`, figures right-aligned
 *   and `tabular-nums`, the `tfoot` (Career) row bold, and no underline.
 *   How it looks at 1280 and 360 is the Director's browser pass.
 * - **In the modal flow**, the player page's "See all" is an ordinary link:
 *   following it leaves the dialog for the full stats page.
 *
 * `TeamIcon` is replaced by a stand-in that keeps its interface and renders
 * no text (as `player-page-order.test.tsx` does).
 */
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay } from "msw";
import { describe, expect, it, vi } from "vitest";

import { renderAppAt, type AppRouter } from "../../test/app-route";
import {
  allBlocks,
  isAtRule,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";
import { moduleCssViolations } from "../../test/module-css";
import {
  noPlayoffsPlayerDetail,
  playerDetailStub,
  playerGamesStub,
  statsPagePlayerDetail,
  testStatLine,
  type PlayerDetailOut,
} from "../../test/stats";
import { openDialog } from "../../test/thread";
import {
  bodyRows,
  columnHeaders,
  rowText,
  scrollRegionOf,
  tableProblems,
  tablesCaptioned,
} from "../../test/tables";

vi.mock("../../components/ui/TeamIcon", async () => {
  const { createElement } = await import("react");
  return {
    TeamIcon: ({
      abbreviation,
      size,
      label,
    }: {
      abbreviation: string | null | undefined;
      size: string;
      label?: string;
    }) =>
      createElement("span", {
        "data-team-icon": abbreviation ?? "",
        "data-size": size,
        ...(label === undefined
          ? { "aria-hidden": "true" }
          : { role: "img", "aria-label": label }),
      }),
  };
});

/** The whole app renders, and the pages are lazy chunks. */
const WHOLE_APP_TIMEOUT = 20_000;

const LEBRON = statsPagePlayerDetail();
const NO_PLAYOFFS = noPlayoffsPlayerDetail();
const STATS_PATH = `/players/${LEBRON.id}/stats`;
const TITLE = "LeBron James: Stats";
const EN_DASH = "–";

const AVERAGES = "Regular Season Averages";
const TOTALS = "Regular Season Totals";
const PLAYOFF_AVERAGES = "Playoff Averages";
const PLAYOFF_TOTALS = "Playoff Totals";

const AVERAGES_HEADERS = [
  "SEASON",
  "TEAM",
  "GP",
  "GS",
  "MIN",
  "FG",
  "FG%",
  "3PT",
  "3P%",
  "FT",
  "FT%",
  "OR",
  "DR",
  "REB",
  "AST",
  "BLK",
  "STL",
  "PF",
  "TO",
  "PTS",
  "+/-",
];
const TOTALS_HEADERS = [
  "SEASON",
  "TEAM",
  "FG",
  "FG%",
  "3PT",
  "3P%",
  "FT",
  "FT%",
  "OR",
  "DR",
  "REB",
  "AST",
  "BLK",
  "STL",
  "PF",
  "TO",
  "PTS",
];

// ---------------------------------------------------------------- helpers

function openStatsPage(
  player: PlayerDetailOut = LEBRON,
  path = `/players/${player.id}/stats`,
) {
  const detail = playerDetailStub([player]);
  const games = playerGamesStub({ [player.id]: [] });
  const app = renderAppAt(path, "anonymous", [detail.handler, games.handler]);
  return { app, detail, games };
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

async function title(name = TITLE): Promise<HTMLElement> {
  return screen.findByRole("heading", { level: 1, name }, { timeout: 5000 });
}

function h2s(): HTMLElement[] {
  return within(main()).queryAllByRole("heading", { level: 2 });
}

function h2Texts(): string[] {
  return h2s().map((heading) => norm(heading.textContent));
}

function norm(value: string | null | undefined): string {
  return (value ?? "").replace(/\s+/g, " ").trim();
}

function before(a: Node, b: Node): boolean {
  return Boolean(
    a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

/** The one table in `main` captioned exactly `caption`. */
function table(caption: string): HTMLTableElement {
  const escaped = caption.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const found = tablesCaptioned(main(), new RegExp(`^${escaped}$`));
  if (found.length !== 1)
    throw new Error(`expected one table captioned "${caption}"`);
  return found[0];
}

function rowHeader(row: HTMLTableRowElement): string {
  return norm(row.querySelector('th[scope="row"]')?.textContent);
}

function seasonRows(t: HTMLTableElement): HTMLTableRowElement[] {
  return bodyRows(t);
}

function seasonRow(t: HTMLTableElement, season: string): HTMLTableRowElement {
  const row = seasonRows(t).find(
    (candidate) => rowHeader(candidate) === season,
  );
  if (row === undefined) throw new Error(`no ${season} row`);
  return row;
}

function footRows(t: HTMLTableElement): HTMLTableRowElement[] {
  return t.tFoot === null ? [] : [...t.tFoot.rows];
}

function careerRow(t: HTMLTableElement): HTMLTableRowElement {
  const rows = footRows(t);
  expect(rows, "one row in the tfoot").toHaveLength(1);
  return rows[0];
}

/** The row's cells keyed by the table's column headers. */
function cells(
  t: HTMLTableElement,
  row: HTMLTableRowElement,
): Record<string, HTMLTableCellElement> {
  const headers = columnHeaders(t);
  return Object.fromEntries(
    headers.map((header, index) => [header, row.cells[index]]),
  );
}

/** The row's text by column header, the given headers only. */
function figures(
  t: HTMLTableElement,
  row: HTMLTableRowElement,
  headers: string[],
): Record<string, string> {
  const byHeader = cells(t, row);
  return Object.fromEntries(
    headers.map((header) => [header, norm(byHeader[header]?.textContent)]),
  );
}

function iconsIn(element: Element): string[] {
  return [...element.querySelectorAll("[data-team-icon]")].map(
    (icon) => icon.getAttribute("data-team-icon") ?? "",
  );
}

/** The stats page has loaded every table it will show. */
async function loaded(): Promise<void> {
  await title();
  await within(main()).findByRole("heading", { level: 2, name: AVERAGES });
}

async function at(router: AppRouter, path: string): Promise<void> {
  await waitFor(() => expect(router.state.location.pathname).toBe(path));
}

// ------------------------------------------------------------------ route

describe("the route", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("renders the stats page at /players/:playerId/stats, titled <name>: Stats", async () => {
    const { app } = openStatsPage();

    expect(await title()).toBeInTheDocument();
    expect(app.router.state.location.pathname).toBe(STATS_PATH);
    expect(openDialog()).toBeNull();
  });

  it("reads the player once, for the id in the path, and not the games", async () => {
    const { detail, games } = openStatsPage();
    await loaded();
    await delay(50);

    expect(detail.requests).toHaveLength(1);
    expect(detail.requests[0].path).toEqual({ player_id: String(LEBRON.id) });
    expect(games.requests).toHaveLength(0);
  });

  it("marks Stats as the current nav item", async () => {
    openStatsPage();
    await loaded();

    const nav = screen.getByRole("navigation", { name: "Primary" });
    expect(within(nav).getByRole("link", { name: "Stats" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("shows the player page's not-found state for an unknown player", async () => {
    openStatsPage(LEBRON, "/players/999999/stats");

    await title("Player not found");
    expect(
      screen.getByRole("link", { name: "Search for a player" }),
    ).toHaveAttribute("href", "/stats/players");
    expect(within(main()).queryByRole("table")).toBeNull();
  });

  it("shows the not-found state for an id that is not a number, asking nothing", async () => {
    const { detail } = openStatsPage(LEBRON, "/players/not-a-number/stats");

    await title("Player not found");
    await delay(50);
    expect(detail.requests).toHaveLength(0);
  });
});

describe("the heading and the way back", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("puts a standalone link back to the player page above the h1, ending with the chevron", async () => {
    openStatsPage();
    const h1 = await title();

    const back = within(main())
      .getAllByRole("link")
      .filter((link) => link.getAttribute("href") === `/players/${LEBRON.id}`);
    expect(back, "one link back to the player page").toHaveLength(1);
    const link = back[0];
    expect(link).toHaveAccessibleName(/LeBron James/);
    expect(h1.contains(link)).toBe(false);
    expect(before(link, h1)).toBe(true);
    expect(link.querySelectorAll('svg[aria-hidden="true"]')).toHaveLength(1);
    expect(link.querySelectorAll("svg")).toHaveLength(1);
  });
});

// --------------------------------------------------------------- sections

describe(
  "the sections, in the human's order",
  { timeout: WHOLE_APP_TIMEOUT },
  () => {
    it("shows Regular Season Averages, Regular Season Totals, Playoff Averages and Playoff Totals, each heading its own table", async () => {
      openStatsPage();
      await loaded();

      const names = [AVERAGES, TOTALS, PLAYOFF_AVERAGES, PLAYOFF_TOTALS];
      expect(h2Texts()).toEqual(names);
      const headings = h2s();
      names.forEach((name, index) => {
        const t = table(name);
        expect(before(headings[index], t), `${name} heads its table`).toBe(
          true,
        );
        const next = headings[index + 1];
        if (next !== undefined)
          expect(before(t, next), `${name}'s table before the next h2`).toBe(
            true,
          );
      });
      expect(within(main()).getAllByRole("table")).toHaveLength(4);
    });

    it("makes each table a named, focusable scroll region of its own", async () => {
      openStatsPage();
      await loaded();

      expect(tableProblems(main())).toEqual([]);
      for (const name of [AVERAGES, TOTALS, PLAYOFF_AVERAGES, PLAYOFF_TOTALS]) {
        const region = scrollRegionOf(table(name));
        expect(region, `${name}'s region`).not.toBeNull();
        expect(region).toHaveAttribute("role", "region");
        expect(region).toHaveAccessibleName(name);
        expect(region?.tabIndex).toBe(0);
      }
    });

    it("shows no playoff section or heading for a player with no playoff line", async () => {
      openStatsPage(NO_PLAYOFFS);
      await loaded();
      await within(main()).findByRole("heading", { level: 2, name: TOTALS });

      expect(h2Texts()).toEqual([AVERAGES, TOTALS]);
      expect(tablesCaptioned(main(), /playoff/i)).toEqual([]);
      expect(within(main()).queryByText(/playoff/i)).toBeNull();
    });
  },
);

// ------------------------------------------------- regular season averages

describe("Regular Season Averages", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("has the human's columns, in order", async () => {
    openStatsPage();
    await loaded();

    expect(columnHeaders(table(AVERAGES))).toEqual(AVERAGES_HEADERS);
  });

  it("lists the regular lines oldest season first, the season as each row's header", async () => {
    openStatsPage();
    await loaded();
    const t = table(AVERAGES);

    expect(seasonRows(t).map(rowHeader)).toEqual([
      "2003-04",
      "2004-05",
      "2023-24",
    ]);
    for (const row of seasonRows(t)) expect(row.cells[0].tagName).toBe("TH");
  });

  it("shows a season per game: made–attempted to one place, percentages to one place", async () => {
    openStatsPage();
    await loaded();
    const t = table(AVERAGES);

    expect(
      figures(t, seasonRow(t, "2023-24"), AVERAGES_HEADERS.slice(2)),
    ).toEqual({
      GP: "71",
      GS: "71",
      MIN: "35.3",
      FG: "8.5–19.8",
      "FG%": "43.0",
      "3PT": "2.1–5.2",
      "3P%": "41.0",
      FT: "4.3–5.8",
      "FT%": "74.9",
      OR: "0.9",
      DR: "6.4",
      REB: "7.3",
      AST: "8.3",
      BLK: "0.5",
      STL: "1.3",
      PF: "1.1",
      TO: "3.2",
      PTS: "23.5",
      "+/-": "–",
    });
  });

  it('shows a null percentage as "–" and no attempts as 0.0–0.0', async () => {
    openStatsPage();
    await loaded();
    const t = table(AVERAGES);

    expect(
      figures(t, seasonRow(t, "2004-05"), [
        "GP",
        "MIN",
        "FG",
        "FG%",
        "3PT",
        "3P%",
        "FT",
        "FT%",
        "PTS",
      ]),
    ).toEqual({
      GP: "47",
      MIN: "40.0",
      FG: "8.4–17.8",
      "FG%": "47.5",
      "3PT": "0.0–0.0",
      "3P%": EN_DASH,
      FT: "3.2–4.3",
      "FT%": "75.0",
      PTS: "20.1",
    });
  });

  it("ends with the Career row in the tfoot, from career_regular, its TEAM empty", async () => {
    openStatsPage();
    await loaded();
    const t = table(AVERAGES);
    const career = careerRow(t);

    expect(rowHeader(career)).toBe("Career");
    expect(career.cells[0].tagName).toBe("TH");
    expect(seasonRows(t).map(rowHeader)).not.toContain("Career");
    expect(figures(t, career, AVERAGES_HEADERS.slice(1))).toEqual({
      TEAM: "",
      GP: "197",
      GS: "197",
      MIN: "38.1",
      FG: "8.2–18.9",
      "FG%": "43.5",
      "3PT": "1.1–3.0",
      "3P%": "36.6",
      FT: "4.1–5.4",
      "FT%": "75.1",
      OR: "1.1",
      DR: "5.2",
      REB: "6.3",
      AST: "6.8",
      BLK: "0.6",
      STL: "1.6",
      PF: "1.6",
      TO: "3.3",
      PTS: "21.6",
      "+/-": "–",
    });
    expect(iconsIn(cells(t, career).TEAM)).toEqual([]);
  });

  it("shows each team's icon and abbreviation, in the order played", async () => {
    openStatsPage();
    await loaded();
    const t = table(AVERAGES);

    const split = cells(t, seasonRow(t, "2003-04")).TEAM;
    expect(iconsIn(split)).toEqual(["MIA", "CLE"]);
    expect(rowText(split)).toMatch(/^MIA\W*CLE$/);
    const [mia, cle] = [...split.querySelectorAll("[data-team-icon]")];
    expect(before(mia, cle)).toBe(true);

    const one = cells(t, seasonRow(t, "2023-24")).TEAM;
    expect(iconsIn(one)).toEqual(["LAL"]);
    expect(rowText(one)).toBe("LAL");
  });
});

// --------------------------------------------------- regular season totals

describe("Regular Season Totals", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("has the human's columns, in order: no GP, GS or MIN", async () => {
    openStatsPage();
    await loaded();

    expect(columnHeaders(table(TOTALS))).toEqual(TOTALS_HEADERS);
  });

  it("lists the same seasons, oldest first", async () => {
    openStatsPage();
    await loaded();

    expect(seasonRows(table(TOTALS)).map(rowHeader)).toEqual([
      "2003-04",
      "2004-05",
      "2023-24",
    ]);
  });

  it("shows a season's totals as whole numbers, made–attempted with an en dash", async () => {
    openStatsPage();
    await loaded();
    const t = table(TOTALS);

    expect(
      figures(t, seasonRow(t, "2004-05"), TOTALS_HEADERS.slice(1)),
    ).toEqual({
      TEAM: "CLE",
      FG: "397–835",
      "FG%": "47.5",
      "3PT": "0–0",
      "3P%": EN_DASH,
      FT: "150–200",
      "FT%": "75.0",
      OR: "47",
      DR: "235",
      REB: "282",
      AST: "282",
      BLK: "33",
      STL: "94",
      PF: "94",
      TO: "141",
      PTS: "944",
    });
  });

  it("ends with the Career row's totals in the tfoot, its TEAM empty", async () => {
    openStatsPage();
    await loaded();
    const t = table(TOTALS);
    const career = careerRow(t);

    expect(rowHeader(career)).toBe("Career");
    expect(
      figures(t, career, [
        "TEAM",
        "FG%",
        "3PT",
        "3P%",
        "FT%",
        "OR",
        "BLK",
        "STL",
        "PF",
        "TO",
      ]),
    ).toEqual({
      TEAM: "",
      "FG%": "43.5",
      "3PT": "215–588",
      "3P%": "36.6",
      "FT%": "75.1",
      OR: "207",
      BLK: "128",
      STL: "313",
      PF: "321",
      TO: "644",
    });
    expect(iconsIn(cells(t, career).TEAM)).toEqual([]);
  });

  it("shows both teams of a split season", async () => {
    openStatsPage();
    await loaded();
    const t = table(TOTALS);

    expect(iconsIn(cells(t, seasonRow(t, "2003-04")).TEAM)).toEqual([
      "MIA",
      "CLE",
    ]);
  });
});

// ----------------------------------------------------------------- playoffs

describe("the playoff sections", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("Playoff Averages: the averages' columns, playoff lines oldest first, the playoff career in the tfoot", async () => {
    openStatsPage();
    await loaded();
    const t = table(PLAYOFF_AVERAGES);

    expect(columnHeaders(t)).toEqual(AVERAGES_HEADERS);
    expect(seasonRows(t).map(rowHeader)).toEqual(["2005-06", "2023-24"]);
    expect(
      figures(t, seasonRow(t, "2005-06"), ["TEAM", "GP", "FG", "PTS"]),
    ).toEqual({ TEAM: "CLE", GP: "13", FG: "10.2–21.5", PTS: "31.5" });
    const career = careerRow(t);
    expect(rowHeader(career)).toBe("Career");
    expect(figures(t, career, ["TEAM", "GP", "FG"])).toEqual({
      TEAM: "",
      GP: "18",
      FG: "10.0–20.1",
    });
  });

  it("Playoff Totals: the totals' columns and whole numbers, the playoff career in the tfoot", async () => {
    openStatsPage();
    await loaded();
    const t = table(PLAYOFF_TOTALS);

    expect(columnHeaders(t)).toEqual(TOTALS_HEADERS);
    expect(seasonRows(t).map(rowHeader)).toEqual(["2005-06", "2023-24"]);
    expect(figures(t, seasonRow(t, "2023-24"), ["FG", "PTS"])).toEqual({
      FG: "47–83",
      PTS: "129",
    });
    expect(figures(t, careerRow(t), ["TEAM", "FG", "PTS"])).toEqual({
      TEAM: "",
      FG: "180–362",
      PTS: "539",
    });
  });
});

// ------------------------------------------------ from the player page

describe("from the player page", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("See all opens the stats page with no second player request", async () => {
    const user = userEvent.setup();
    const { app, detail } = openStatsPage(LEBRON, `/players/${LEBRON.id}`);
    await title("LeBron James");
    const stats = await within(main()).findByRole("heading", {
      level: 2,
      name: "Stats",
    });
    const section = stats.closest("section");
    if (section === null) throw new Error("Stats heads no section");

    await user.click(within(section).getByRole("link", { name: /^See all/ }));

    await at(app.router, STATS_PATH);
    await loaded();
    await delay(50);
    expect(detail.requests).toHaveLength(1);
  });

  it("is an ordinary link in the detail modal: it leaves the dialog for the stats page", async () => {
    const user = userEvent.setup();
    const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    try {
      const origin = "/no-such-page-exists";
      const { app } = openStatsPage(LEBRON, origin);
      await screen.findByRole("heading", { level: 1, name: /not found/i });
      await act(async () => {
        await app.router.navigate(`/players/${LEBRON.id}`, {
          state: {
            background: {
              pathname: origin,
              search: "",
              hash: "",
              state: null,
              key: "origin",
            },
            depth: 1,
          },
        });
      });
      const dialog = await screen.findByRole("dialog", { name: "Player" });
      const link = await within(dialog).findByRole(
        "link",
        { name: /^See all/ },
        { timeout: 5000 },
      );
      expect(link).toHaveAttribute("href", STATS_PATH);

      await user.click(link);

      await at(app.router, STATS_PATH);
      await loaded();
      await waitFor(() => expect(openDialog()).toBeNull());
      expect(app.router.state.location.state ?? null).toBeNull();
    } finally {
      scrollTo.mockRestore();
    }
  });
});

// ------------------------------------------------------------- stylesheet

const SHEET = "features/players/PlayerStatsPage.module.css";

function sheet(): CssBlock[] {
  return parseCss(readSrcFile(SHEET));
}

/** Every style rule at every depth: inside an at-rule or nested. */
function everyRule(blocks: CssBlock[]): CssBlock[] {
  return allBlocks(blocks).filter((block) => !isAtRule(block));
}

function declaresValue(
  rule: CssBlock,
  property: string,
  value: RegExp,
): boolean {
  return rule.declarations.some(
    (d) => d.property === property && value.test(normaliseValue(d.value)),
  );
}

describe("PlayerStatsPage.module.css", () => {
  it("passes the shared raw-value scanner (tokens only)", () => {
    expect(moduleCssViolations(readSrcFile(SHEET))).toEqual([]);
  });

  it("is mobile first: no max-width media query", () => {
    for (const block of sheet().filter((b) => /^@media\b/i.test(b.prelude)))
      expect(block.prelude).not.toMatch(/max-width/i);
  });

  it("lets a table's region scroll sideways", () => {
    expect(
      everyRule(sheet()).some((rule) =>
        declaresValue(rule, "overflow-x", /^auto$/),
      ),
    ).toBe(true);
  });

  it("right-aligns the figures with tabular numbers", () => {
    const rules = everyRule(sheet());
    expect(
      rules.some((rule) => declaresValue(rule, "text-align", /^right$/)),
    ).toBe(true);
    expect(
      rules.some((rule) =>
        declaresValue(rule, "font-variant-numeric", /tabular-nums/),
      ),
    ).toBe(true);
  });

  it("makes the Career row (the tfoot) bold", () => {
    const career = everyRule(sheet()).filter((rule) =>
      selectors(rule).some((selector) => /\btfoot\b/.test(selector)),
    );
    expect(career.length, "a rule for the tfoot").toBeGreaterThan(0);
    expect(
      career.some((rule) =>
        declaresValue(
          rule,
          "font-weight",
          /^var\(--font-weight-(bold|semibold)\)$/,
        ),
      ),
    ).toBe(true);
  });

  it("underlines nothing: every link on the page is standalone", () => {
    for (const rule of everyRule(sheet()))
      expect(
        declaresValue(rule, "text-decoration", /underline/) ||
          declaresValue(rule, "text-decoration-line", /underline/),
        selectors(rule).join(", "),
      ).toBe(false);
  });
});

// EVENTS-028: plus-minus is a fact column, the per-game average over the
// games that recorded it (ADR 0058 item 3). Never sorted or ranked.
describe("the +/- column", () => {
  const WITH_PLUS_MINUS = statsPagePlayerDetail({
    career_regular: testStatLine({
      ...LEBRON.career_regular,
      plus_minus: 1234,
      plus_minus_games: 400,
    }),
    seasons: LEBRON.seasons.map((line) => {
      if (line.game_type !== "regular") return line;
      if (line.season === "2023-24")
        return { ...line, plus_minus: 213, plus_minus_games: 71 };
      if (line.season === "2004-05")
        return { ...line, plus_minus: -50, plus_minus_games: 80 };
      return line;
    }),
  });

  it("is the last of the averages' columns, headed +/-", async () => {
    openStatsPage(WITH_PLUS_MINUS);
    await loaded();

    expect(columnHeaders(table(AVERAGES)).at(-1)).toBe("+/-");
  });

  it("shows a season's average with its sign, a true minus, and a dash when none was recorded", async () => {
    openStatsPage(WITH_PLUS_MINUS);
    await loaded();
    const t = table(AVERAGES);

    expect(figures(t, seasonRow(t, "2023-24"), ["+/-"])).toEqual({
      "+/-": "+3.0",
    });
    expect(figures(t, seasonRow(t, "2004-05"), ["+/-"])["+/-"]).toMatch(
      /^[-−]0\.6$/,
    );
    expect(figures(t, seasonRow(t, "2003-04"), ["+/-"])).toEqual({
      "+/-": "–",
    });
  });

  it("shows the career average on the Career row", async () => {
    openStatsPage(WITH_PLUS_MINUS);
    await loaded();

    expect(
      figures(table(AVERAGES), careerRow(table(AVERAGES)), ["+/-"]),
    ).toEqual({
      "+/-": "+3.1",
    });
  });

  it("is not in the totals table", async () => {
    openStatsPage(WITH_PLUS_MINUS);
    await loaded();

    expect(columnHeaders(table(TOTALS))).not.toContain("+/-");
  });
});

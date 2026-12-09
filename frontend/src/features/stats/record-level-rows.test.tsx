/**
 * FRONTEND-071 (UI review F9, with FRONTEND-070's shared row and expand
 * control): a record's level shows its top 10 as whole-row stat rows, and
 * "Show all N". Through the real route table, as a guest, except the one
 * case of an adapter with no `teamLink`, which renders the level alone.
 *
 * The interface this file pins:
 *
 * - **The table.** The same caption ("<title>, top <total>"), and three
 *   column headers with text: "#", the holder ("Player" or "Team") and the
 *   unit's header ("Points", "Record", ...); a header with no text for the
 *   chevron column is allowed. By default the body holds the first 10
 *   entries, in the API's order.
 * - **The value** (`RecordValue`) sits in the last header's column,
 *   right-aligned and semibold in every row.
 * - **The holder cell** is the row header. Its second line, muted, joins
 *   what the entry has with " · ": for a player's game record the team
 *   abbreviation, "against <opponent>" and the game's date ("MIA · against
 *   WAS · 10 Mar 2026"); for a player's season record the team abbreviation
 *   and the season ("GSW · 2015-16"). A team record's has no team
 *   abbreviation (the holder is the team): "against <opponent> · <date>"
 *   for a game record, the season for a season record. A career or title
 *   record has no second line. The second line stays outside the row link's
 *   accessible name, which is the holder's name.
 * - **The row** is FRONTEND-070's `StatRow`: the `tr` carries
 *   `StatRow.module.css`'s `row`, and its `tall` (56 px) exactly when the
 *   holder has a second line. It holds one link, in the row header, and ends
 *   in a cell holding FRONTEND-069's `LinkChevron`. A game record's row opens
 *   the game (`/games/<id>`), a player's season or career record's row the
 *   player (`/players/<id>`), a team record's row the team's Seasons level
 *   (`/stats/seasons?season=<season>&team=<id>`, or no season). The player in
 *   a game record is plain text: no second link.
 * - **Without `teamLink`** a team record's row has no link, no button and no
 *   chevron.
 * - **Show all.** Under the table, an `ExpandToggle` "Show all <N>" (N = the
 *   entries the API sent), `aria-expanded` false, `aria-controls` naming the
 *   table or an element holding it. Pressed, every entry in the same table,
 *   "Show fewer", `aria-expanded` true, and no request; pressed again, 10.
 *   With 10 entries or fewer there is no such control.
 * - **One list read** for the level, whatever the toggle does.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement, type ReactNode } from "react";
import { beforeAll, describe, expect, it } from "vitest";

import { RecordLevel } from "../../components/stats-nav/RecordLevel";
import type { StatsNavAdapter } from "../../components/stats-nav/types";
import linkChevronStyles from "../../components/ui/LinkChevron.module.css";
import statRowStyles from "../../components/ui/StatRow.module.css";
import { formatGameDate } from "../../lib/format";
import { renderWithProviders } from "../../test/render";
import { SEMIBOLD, holding, styleOf } from "../../test/record-cards";
import {
  ADEBAYO,
  ADEBAYO_GAME,
  CURRY,
  HEAT,
  LEBRON,
  NUGGETS_GAME,
  RONDO,
  WARRIORS,
  playerName,
  recordDefinition,
  recordListStub,
  testRecordList,
} from "../../test/records";
import { elementWithText, norm, openRecords } from "../../test/records-screen";
import { server } from "../../test/server";
import { CELTICS, NUGGETS } from "../../test/stats";
import { bodyRows, columnHeaders, rowText } from "../../test/tables";

// As the other Records files: warm the lazy chunk outside any test.
beforeAll(async () => {
  await import("./RecordsTab");
}, 30_000);

const SEP = " · ";

async function recordTable(id: string): Promise<HTMLTableElement> {
  await screen.findByRole("heading", {
    level: 2,
    name: recordDefinition(id).title,
  });
  const main = screen.getByRole("main");
  await waitFor(() => expect(main.querySelectorAll("table")).toHaveLength(1));
  return main.querySelector("table") as HTMLTableElement;
}

/** The column headers that carry text (the chevron column has none). */
function namedHeaders(table: HTMLTableElement): string[] {
  return columnHeaders(table).filter((label) => label !== "");
}

function controlsIn(element: HTMLElement): HTMLElement[] {
  return [
    ...within(element).queryAllByRole("link"),
    ...within(element).queryAllByRole("button"),
  ];
}

function rowHeader(row: HTMLTableRowElement): HTMLElement {
  const header = row.querySelector<HTMLElement>('th[scope="row"]');
  expect(header, "a row header").not.toBeNull();
  return header as HTMLElement;
}

/** The value's cell: the one under the unit's header. */
function valueCell(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
): HTMLElement {
  const named = namedHeaders(table);
  const index = columnHeaders(table).indexOf(named[named.length - 1]);
  return row.cells[index];
}

/** The row's one control, in its row header, ending in the chevron. */
function expectOneLinkRow(row: HTMLTableRowElement, href: string): void {
  expect(row).toHaveClass(statRowStyles.row);
  const controls = controlsIn(row);
  expect(
    controls,
    `one control in the row: ${controls.map((c) => c.textContent).join(" | ")}`,
  ).toHaveLength(1);
  const [link] = controls;
  expect(link).toHaveRole("link");
  expect(rowHeader(row).contains(link)).toBe(true);
  const target = new URL(link.getAttribute("href") ?? "", "http://x.test");
  const expected = new URL(href, "http://x.test");
  expect(target.pathname).toBe(expected.pathname);
  expect(Object.fromEntries(target.searchParams)).toEqual(
    Object.fromEntries(expected.searchParams),
  );

  const last = row.cells[row.cells.length - 1];
  expect(last).not.toBe(rowHeader(row));
  const chevron = last.querySelector("svg");
  expect(chevron, "the chevron in the last cell").not.toBeNull();
  expect(chevron).toHaveAttribute("aria-hidden", "true");
  expect(chevron).toHaveClass(linkChevronStyles.chevron);
}

/** The holder cell's muted second line, exactly `text`. */
function expectSecondLine(row: HTMLTableRowElement, text: string): void {
  const header = rowHeader(row);
  const line = elementWithText(header, text);
  expect(
    line,
    `no second line "${text}" in: ${norm(header.textContent)}`,
  ).not.toBeNull();
  expect(styleOf(line as HTMLElement, "color")).toBe("var(--color-text-muted)");
  expect(row).toHaveClass(statRowStyles.tall);
}

/** The holder cell has no muted second line: the 48 px row. */
function expectNoSecondLine(row: HTMLTableRowElement): void {
  const header = rowHeader(row);
  const muted = Array.from(header.querySelectorAll<HTMLElement>("*")).filter(
    (element) =>
      element.closest('[aria-hidden="true"]') === null &&
      norm(element.textContent) !== "" &&
      styleOf(element, "color") === "var(--color-text-muted)",
  );
  expect(
    muted.map((element) => norm(element.textContent)),
    "no muted second line",
  ).toEqual([]);
  expect(row).toHaveClass(statRowStyles.row);
  expect(row).not.toHaveClass(statRowStyles.tall);
}

function showAll(): HTMLElement | null {
  return screen.queryByRole("button", { name: /^Show all \d+$/ });
}

function expectControls(button: HTMLElement, table: HTMLTableElement): void {
  const id = button.getAttribute("aria-controls") ?? "";
  expect(id, "aria-controls").not.toBe("");
  const target = document.getElementById(id);
  expect(target, `#${id} exists`).not.toBeNull();
  expect(target === table || target?.contains(table)).toBe(true);
}

// ------------------------------------------------------------ the table

describe("the top 10, in three columns", () => {
  it("player-points-game: the same caption, #, Player and Points, the first 10 entries in order", async () => {
    openRecords("/stats/records?record=player-points-game");

    const table = await recordTable("player-points-game");
    const list = testRecordList("player-points-game");
    expect(norm(table.querySelector("caption")?.textContent)).toBe(
      `${list.title}, top ${list.total}`,
    );
    expect(namedHeaders(table)).toEqual(["#", "Player", "Points"]);
    expect(columnHeaders(table).length).toBeLessThanOrEqual(4);

    const rows = bodyRows(table);
    expect(rows).toHaveLength(10);
    rows.forEach((row, index) => {
      const entry = list.entries[index];
      expect(norm(row.cells[0].textContent)).toBe(String(entry.rank));
      expect(norm(rowHeader(row).textContent)).toContain(
        playerName(entry.player as NonNullable<typeof entry.player>),
      );
    });
  });

  it.each([
    ["team-best-season", ["#", "Team", "Record"]],
    ["team-championships", ["#", "Team", "Titles"]],
    ["player-career-points", ["#", "Player", "Points"]],
    ["player-threes-season", ["#", "Player", "Threes"]],
  ] as const)("%s: three headers, %j", async (id, headers) => {
    openRecords(`/stats/records?record=${id}`);

    const table = await recordTable(id);
    expect(namedHeaders(table)).toEqual(headers);
    expect(bodyRows(table)).toHaveLength(testRecordList(id).entries.length);
  });

  it("the value is right-aligned and semibold in every row, not only the holder's", async () => {
    openRecords("/stats/records?record=player-points-game");

    const table = await recordTable("player-points-game");
    const rows = bodyRows(table);
    for (const [row, figure] of [
      [rows[0], "83"],
      [rows[1], "81"],
      [rows[9], "77"],
    ] as const) {
      const cell = valueCell(table, row);
      expect(styleOf(cell, "text-align")).toBe("right");
      expect(
        SEMIBOLD,
        `${figure} resolves to ${styleOf(holding(cell, figure), "font-weight")}`,
      ).toContain(styleOf(holding(cell, figure), "font-weight"));
    }
  });
});

describe("the holder's muted second line, by record kind", () => {
  it("a player's game record: team · against opponent · date", async () => {
    openRecords("/stats/records?record=player-points-game");

    const [first] = bodyRows(await recordTable("player-points-game"));
    expectSecondLine(
      first,
      [
        HEAT.abbreviation,
        `against ${ADEBAYO_GAME.opponent_abbreviation}`,
        formatGameDate(ADEBAYO_GAME.date),
      ].join(SEP),
    );
  });

  it("a player's season record: team · season", async () => {
    openRecords("/stats/records?record=player-threes-season");

    const [first] = bodyRows(await recordTable("player-threes-season"));
    expect(norm(rowHeader(first).textContent)).toContain(playerName(CURRY));
    expectSecondLine(first, [WARRIORS.abbreviation, "2015-16"].join(SEP));
  });

  // The Director's ruling: a team record's second line has no team
  // abbreviation (the holder is the team); a player record's keeps it.
  it("a team's game record: against opponent · date, no team abbreviation", async () => {
    openRecords("/stats/records?record=team-most-points-game");

    const [first] = bodyRows(await recordTable("team-most-points-game"));
    expect(norm(rowHeader(first).textContent)).toContain(NUGGETS.name);
    expectSecondLine(
      first,
      [
        `against ${NUGGETS_GAME.opponent_abbreviation}`,
        formatGameDate(NUGGETS_GAME.date),
      ].join(SEP),
    );
  });

  it("a team's season record: the season alone, no team abbreviation", async () => {
    openRecords("/stats/records?record=team-best-season");

    const [first] = bodyRows(await recordTable("team-best-season"));
    expect(norm(rowHeader(first).textContent)).toContain(WARRIORS.name);
    expectSecondLine(first, "2015-16");
  });

  it("a team's title record (no season or game): no second line, the 48 px row", async () => {
    openRecords("/stats/records?record=team-championships");

    const [first] = bodyRows(await recordTable("team-championships"));
    expect(norm(rowHeader(first).textContent)).toContain(CELTICS.name);
    expectNoSecondLine(first);
  });

  it.each([
    ["player-career-points", LEBRON],
    ["player-championships", LEBRON],
  ] as const)(
    "%s (no team, season or game): the name alone, the 48 px row",
    async (id, holder) => {
      openRecords(`/stats/records?record=${id}`);

      const [first] = bodyRows(await recordTable(id));
      expect(norm(rowHeader(first).textContent)).toBe(playerName(holder));
      expectNoSecondLine(first);
    },
  );
});

describe("each row is one link", () => {
  it("a player's game record opens the game; the player is plain text", async () => {
    openRecords("/stats/records?record=player-points-game");

    const table = await recordTable("player-points-game");
    const [first] = bodyRows(table);
    expectOneLinkRow(first, `/games/${ADEBAYO_GAME.id}`);
    // The muted line stays outside the link's name.
    expect(controlsIn(first)[0]).toHaveAccessibleName(playerName(ADEBAYO));
    expect(table.querySelectorAll('a[href^="/players/"]')).toHaveLength(0);
    for (const row of bodyRows(table))
      expect(controlsIn(row), rowText(row)).toHaveLength(1);
  });

  it("a player's season record opens the player", async () => {
    openRecords("/stats/records?record=player-threes-season");

    const [first] = bodyRows(await recordTable("player-threes-season"));
    expectOneLinkRow(first, `/players/${CURRY.id}`);
  });

  it("a player's career record opens the player", async () => {
    openRecords("/stats/records?record=player-career-points");

    const [first] = bodyRows(await recordTable("player-career-points"));
    expectOneLinkRow(first, `/players/${LEBRON.id}`);
  });

  it("a player's title record opens the player", async () => {
    openRecords("/stats/records?record=player-championships");

    const [first] = bodyRows(await recordTable("player-championships"));
    expectOneLinkRow(first, `/players/${LEBRON.id}`);
  });

  it("a team's season record opens the team's Seasons level for that season", async () => {
    openRecords("/stats/records?record=team-best-season");

    const rows = bodyRows(await recordTable("team-best-season"));
    expectOneLinkRow(
      rows[0],
      `/stats/seasons?season=2015-16&team=${WARRIORS.id}`,
    );
    // The muted line stays outside the link's name (detail-modal.test.tsx
    // finds the team's link by its name alone).
    expect(controlsIn(rows[0])[0]).toHaveAccessibleName(WARRIORS.name);
    expectOneLinkRow(
      rows[1],
      `/stats/seasons?season=2023-24&team=${CELTICS.id}`,
    );
  });

  it("a team's title record opens the team's Seasons level, no season", async () => {
    openRecords("/stats/records?record=team-championships");

    const [first] = bodyRows(await recordTable("team-championships"));
    expectOneLinkRow(first, `/stats/seasons?team=${CELTICS.id}`);
  });

  it("a team's game record opens the game", async () => {
    openRecords("/stats/records?record=team-most-points-game");

    const table = await recordTable("team-most-points-game");
    const [first] = bodyRows(table);
    expectOneLinkRow(first, `/games/${NUGGETS_GAME.id}`);
    expect(table.querySelectorAll('a[href^="/stats/seasons"]')).toHaveLength(0);
  });

  it("a player's tied game record: every row one link to its game", async () => {
    openRecords("/stats/records?record=player-assists-game");

    const table = await recordTable("player-assists-game");
    const rows = bodyRows(table);
    expect(rows).toHaveLength(3);
    expectOneLinkRow(rows[0], "/games/9601");
    expect(controlsIn(rows[0])[0]).toHaveAccessibleName(
      new RegExp(playerName(RONDO)),
    );
    expectOneLinkRow(rows[1], "/games/9602");
    expectOneLinkRow(rows[2], "/games/9603");
  });
});

describe("without teamLink", () => {
  it("a team record's row has no link, no button and no chevron", async () => {
    server.use(recordListStub().handler);
    const adapter: StatsNavAdapter = {
      gameLink: (gameId: number, children: ReactNode) =>
        createElement("a", { href: `/g/${gameId}` }, children),
      playerLink: (playerId: number, children: ReactNode) =>
        createElement("a", { href: `/p/${playerId}` }, children),
    };
    renderWithProviders(
      createElement(RecordLevel, {
        level: { kind: "record", id: "team-best-season" },
        adapter,
      }),
    );

    const table = (await screen.findByRole("table")) as HTMLTableElement;
    const rows = bodyRows(table);
    expect(rows).toHaveLength(4);
    for (const row of rows) {
      expect(controlsIn(row), rowText(row)).toEqual([]);
      expect(row.querySelector(`.${linkChevronStyles.chevron}`)).toBeNull();
    }
    expect(rowText(rows[0])).toContain(WARRIORS.name);
  });
});

// ------------------------------------------------------------- Show all

describe("Show all N", () => {
  it("sits under the table, reads 'Show all 100', collapsed, controlling the table", async () => {
    openRecords("/stats/records?record=player-points-game");

    const table = await recordTable("player-points-game");
    const button = showAll();
    expect(button, "no Show all control").not.toBeNull();
    expect(button).toHaveAccessibleName("Show all 100");
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(table.contains(button)).toBe(false);
    expect(
      table.compareDocumentPosition(button as HTMLElement) &
        Node.DOCUMENT_POSITION_FOLLOWING,
      "the control comes after the table",
    ).toBeTruthy();
    expectControls(button as HTMLElement, table);
  });

  it("pressed, shows all 100 in the same table, reads 'Show fewer', asks nothing; pressed again, 10", async () => {
    const { stubs } = openRecords("/stats/records?record=player-points-game");
    const user = userEvent.setup();
    const table = await recordTable("player-points-game");
    const list = testRecordList("player-points-game");

    await user.click(showAll() as HTMLElement);

    const fewer = screen.getByRole("button", { name: "Show fewer" });
    expect(fewer).toHaveAttribute("aria-expanded", "true");
    expect(fewer).toHaveFocus();
    expect(screen.getByRole("main").querySelector("table")).toBe(table);
    const rows = bodyRows(table);
    expect(rows).toHaveLength(100);
    expect(rows.map((row) => norm(row.cells[0].textContent))).toEqual(
      list.entries.map((entry) => String(entry.rank)),
    );
    expect(norm(rowHeader(rows[99]).textContent)).toContain("Test Scorer 99");
    for (const row of rows)
      expect(controlsIn(row), rowText(row)).toHaveLength(1);
    expect(norm(table.querySelector("caption")?.textContent)).toBe(
      `${list.title}, top ${list.total}`,
    );

    await user.click(fewer);

    expect(bodyRows(table)).toHaveLength(10);
    expect(showAll()).toHaveAttribute("aria-expanded", "false");
    expect(stubs.list.requests).toHaveLength(1);
  });

  it.each([
    "team-best-season",
    "team-championships",
    "player-assists-game",
    "player-career-points",
  ])("%s (10 entries or fewer) has no such control", async (id) => {
    openRecords(`/stats/records?record=${id}`);

    await recordTable(id);
    expect(showAll()).toBeNull();
    expect(
      within(screen.getByRole("main")).queryAllByRole("button", {
        name: /^show (all|fewer)/i,
      }),
    ).toEqual([]);
  });

  it("a list of exactly 11 shows 10 and 'Show all 11'", async () => {
    const full = testRecordList("player-points-game");
    const eleven = { ...full, total: 11, entries: full.entries.slice(0, 11) };
    openRecords("/stats/records?record=player-points-game", {
      list: (id) => (id === "player-points-game" ? eleven : testRecordList(id)),
    });

    const table = await recordTable("player-points-game");
    expect(bodyRows(table)).toHaveLength(10);
    expect(showAll()).toHaveAccessibleName("Show all 11");
  });
});

describe("one list read", () => {
  it("the level reads its list once", async () => {
    const { stubs } = openRecords("/stats/records?record=player-points-game");

    await recordTable("player-points-game");
    expect(stubs.list.requests).toHaveLength(1);
  });
});

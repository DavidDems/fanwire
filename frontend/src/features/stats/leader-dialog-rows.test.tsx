/**
 * FRONTEND-072 (UI review F13): a leader board's dialog shows its top 10 as
 * three-column stat rows, each opening the player. Through the real route
 * table, as a guest; the data is `test/leader-boards.ts`'s.
 *
 * The interface this file pins:
 *
 * - **The dialog**, opened by a card's View all, is titled "<board title>
 *   leaders, <season>". It holds one table captioned "<board title>, top
 *   <n>" whose column headers with text are exactly "#", "Player" and the
 *   board's abbreviation ("PPG", "FG%"); a header with no text for the
 *   chevron column is allowed, and no other column exists (no Team, GP, Made
 *   or Att). Every body row has as many cells as there are column headers.
 * - **Rank**: tied values share a rank (10.9, 10.9, 10.8 → 1, 1, 3).
 * - **The player cell** is the row header: the name, then a muted line
 *   (`--color-text-muted`) "<teams, joined by ', '> · <n> games", and on a
 *   percentage board " · <made>–<attempted>" after it.
 * - **The value** is in the abbreviation's column, right-aligned and
 *   semibold in every row.
 * - **The row** is FRONTEND-070's `StatRow`, tall (56 px): the `tr` carries
 *   `StatRow.module.css`'s `row` and `tall`. Its one control is a link in
 *   the row header to `/players/<id>`, and its last cell holds the hidden
 *   chevron.
 * - **Following a row's link** closes the leader dialog first: the player
 *   opens as the detail modal, the one open dialog. Closing the detail modal
 *   returns to the Seasonal page with no dialog open.
 *
 * That the value column shows without sideways scroll at 360, and the rows'
 * measured height, are the Director's browser check.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it } from "vitest";

import statRowStyles from "../../components/ui/StatRow.module.css";
import nav from "../../components/stats-nav/StatsNav.module.css";
import {
  COMPLETE_SEASON,
  LIMIT,
  LUKA,
  boardName,
  boardOf,
  leaderName,
  testLeaderBoards,
  type BoardLeaderOut,
  type BoardStat,
} from "../../test/leader-boards";
import { SEMIBOLD, holding, styleOf } from "../../test/record-cards";
import {
  elementWithText,
  norm,
  openRecords,
  panelOf,
  params,
  viewBar,
} from "../../test/records-screen";
import {
  playerDetailStub,
  playerGamesStub,
  testPlayerDetail,
} from "../../test/stats";
import { bodyRows, columnHeaders } from "../../test/tables";

// The Records tab and the player page are lazy routes: warm their chunks
// outside any test.
beforeAll(async () => {
  await Promise.all([import("./RecordsTab"), import("../players/PlayerPage")]);
}, 30_000);

const SEASONAL = `/stats/records?view=seasonal&season=${COMPLETE_SEASON}`;

/** The points leader, so his row's link opens a player the stubs know. */
function playerHandlers() {
  return [
    playerDetailStub([
      testPlayerDetail({
        id: LUKA.player_id,
        first_name: LUKA.first_name,
        last_name: LUKA.last_name,
      }),
    ]).handler,
    playerGamesStub({ [LUKA.player_id]: [] }).handler,
  ];
}

function openDialogs(): HTMLDialogElement[] {
  return [...document.querySelectorAll<HTMLDialogElement>("dialog[open]")];
}

function titleOf(dialog: HTMLDialogElement): string {
  const id = dialog.getAttribute("aria-labelledby") ?? "";
  return norm(document.getElementById(id)?.textContent);
}

/** Opens `stat`'s dialog from its card's View all (More leaders if needed). */
async function openBoard(
  stat: BoardStat,
  user: ReturnType<typeof userEvent.setup>,
): Promise<{ dialog: HTMLDialogElement; table: HTMLTableElement }> {
  const { title } = boardName(stat);
  const name = `View all ${title} leaders`;
  const panel = () => panelOf(viewBar());
  await waitFor(
    () =>
      expect(
        panel().querySelectorAll(`.${nav.cards} > li`).length,
      ).toBeGreaterThan(0),
    { timeout: 3000 },
  );
  if (within(panel()).queryByRole("button", { name }) === null)
    await user.click(
      within(panel()).getByRole("button", { name: /^More leaders/ }),
    );
  await user.click(await within(panel()).findByRole("button", { name }));
  await waitFor(() => expect(openDialogs()).toHaveLength(1));
  const [dialog] = openDialogs();
  expect(titleOf(dialog)).toBe(`${title} leaders, ${COMPLETE_SEASON}`);
  const tables = dialog.querySelectorAll("table");
  expect(tables, "the dialog holds one table").toHaveLength(1);
  return { dialog, table: tables[0] };
}

function namedHeaders(table: HTMLTableElement): string[] {
  return columnHeaders(table).filter((label) => label !== "");
}

function rowHeader(row: HTMLTableRowElement): HTMLElement {
  const header = row.querySelector<HTMLElement>('th[scope="row"]');
  expect(header, "a row header").not.toBeNull();
  return header as HTMLElement;
}

function valueCell(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
): HTMLElement {
  const named = namedHeaders(table);
  return row.cells[columnHeaders(table).indexOf(named[named.length - 1])];
}

function controlsIn(element: HTMLElement): HTMLElement[] {
  return [
    ...within(element).queryAllByRole("link"),
    ...within(element).queryAllByRole("button"),
  ];
}

function expectMutedLine(row: HTMLTableRowElement, text: string): void {
  const header = rowHeader(row);
  const line = elementWithText(header, text);
  expect(
    line,
    `no line "${text}" in: ${norm(header.textContent)}`,
  ).not.toBeNull();
  expect(styleOf(line as HTMLElement, "color")).toBe("var(--color-text-muted)");
}

function mutedLineOf(who: BoardLeaderOut, percentage: boolean): string {
  return [
    who.teams.join(", "),
    `${who.games_played} games`,
    ...(percentage ? [`${who.made}–${who.attempted}`] : []),
  ].join(" · ");
}

// ------------------------------------------------------------- the table

describe("a leader dialog's table", () => {
  it("points: the caption, #, Player and PPG only, ten rows", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("points", userEvent.setup());

    expect(norm(table.querySelector("caption")?.textContent)).toBe(
      `Points per game, top ${LIMIT}`,
    );
    expect(namedHeaders(table)).toEqual(["#", "Player", "PPG"]);
    expect(columnHeaders(table).length).toBeLessThanOrEqual(4);
    const rows = bodyRows(table);
    expect(rows).toHaveLength(LIMIT);
    for (const row of rows)
      expect(row.cells).toHaveLength(columnHeaders(table).length);
  });

  it("a percentage board: #, Player and FG%, no Made or Att column", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("field_goal_pct", userEvent.setup());

    expect(namedHeaders(table)).toEqual(["#", "Player", "FG%"]);
    expect(columnHeaders(table).length).toBeLessThanOrEqual(4);
  });

  it("tied values share a rank", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("assists", userEvent.setup());

    const ranks = bodyRows(table)
      .slice(0, 3)
      .map((row) => norm(row.cells[0].textContent));
    expect(ranks).toEqual(["1", "1", "3"]);
  });

  it("the player cell: the name, then a muted 'teams · games' line", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("points", userEvent.setup());

    const leaders = boardOf(
      testLeaderBoards(COMPLETE_SEASON),
      "points",
    ).leaders;
    bodyRows(table).forEach((row, index) => {
      const who = leaders[index];
      expect(norm(rowHeader(row).textContent)).toMatch(
        new RegExp(`^${leaderName(who)}`),
      );
      expectMutedLine(row, mutedLineOf(who, false));
    });
  });

  it("a percentage board's muted line adds made–attempted", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("field_goal_pct", userEvent.setup());

    const leaders = boardOf(
      testLeaderBoards(COMPLETE_SEASON),
      "field_goal_pct",
    ).leaders;
    bodyRows(table).forEach((row, index) =>
      expectMutedLine(row, mutedLineOf(leaders[index], true)),
    );
    expect(rowHeader(bodyRows(table)[0]).textContent).toContain(
      "WAS, DAL · 74 games · 343–473",
    );
  });

  it("the value is right-aligned and semibold in every row", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("points", userEvent.setup());

    const leaders = boardOf(
      testLeaderBoards(COMPLETE_SEASON),
      "points",
    ).leaders;
    bodyRows(table).forEach((row, index) => {
      const cell = valueCell(table, row);
      const value = leaders[index].value.toFixed(1);
      expect(norm(cell.textContent)).toBe(value);
      expect(styleOf(cell, "text-align")).toBe("right");
      const weight = styleOf(holding(cell, value), "font-weight");
      expect(SEMIBOLD, `${value} resolves to ${weight}`).toContain(weight);
    });
  });
});

// --------------------------------------------------------------- the rows

describe("a leader dialog's rows", () => {
  it("each is a tall StatRow whose one control is the player's link", async () => {
    openRecords(SEASONAL);
    const { table } = await openBoard("points", userEvent.setup());

    const leaders = boardOf(
      testLeaderBoards(COMPLETE_SEASON),
      "points",
    ).leaders;
    bodyRows(table).forEach((row, index) => {
      const who = leaders[index];
      expect(row).toHaveClass(statRowStyles.row);
      expect(row).toHaveClass(statRowStyles.tall);
      const controls = controlsIn(row);
      expect(controls, leaderName(who)).toHaveLength(1);
      const [link] = controls;
      expect(link).toHaveRole("link");
      expect(rowHeader(row).contains(link)).toBe(true);
      expect(link).toHaveAttribute("href", `/players/${who.player_id}`);
      expect(link).toHaveAccessibleName(new RegExp(leaderName(who)));
      const last = row.cells[row.cells.length - 1];
      const chevron = last.querySelector("svg");
      expect(chevron, "the chevron in the last cell").not.toBeNull();
      expect(chevron).toHaveAttribute("aria-hidden", "true");
    });
  });

  it("following a row closes the leader dialog: the player is the one open dialog, and Close returns to Seasonal", async () => {
    const user = userEvent.setup();
    const { router } = openRecords(SEASONAL, { handlers: playerHandlers() });
    const { dialog, table } = await openBoard("points", user);

    const link = within(bodyRows(table)[0]).getByRole("link");
    await user.click(link);

    await waitFor(() =>
      expect(router.state.location.pathname).toBe(`/players/${LUKA.player_id}`),
    );
    await waitFor(() => {
      expect(dialog.open, "the leader dialog is closed").toBe(false);
      expect(openDialogs()).toHaveLength(1);
    });
    const [detail] = openDialogs();
    expect(detail).not.toBe(dialog);
    await within(detail).findByRole("heading", { name: leaderName(LUKA) });

    await user.click(within(detail).getByRole("button", { name: "Close" }));

    await waitFor(() => expect(openDialogs()).toEqual([]));
    await waitFor(() =>
      expect(router.state.location.pathname).toBe("/stats/records"),
    );
    expect(params(router).get("view")).toBe("seasonal");
    expect(params(router).get("season")).toBe(COMPLETE_SEASON);
    expect(
      screen.getByRole("heading", {
        level: 2,
        name: `${COMPLETE_SEASON} leaders`,
      }),
    ).toBeVisible();
  });
});

/**
 * FRONTEND-074 (UI review F18, as the human corrected it on screen, item 6):
 * each team's box score on the game page, through the real route table
 * (`renderAppAt`) with the game from msw (`src/test/games.ts`).
 *
 * The interface this file pins:
 *
 * - **Columns.** The table captioned "<team> box score" has these named
 *   column headers, in order: Player, MIN, PTS, FG, 3PT, FT, REB, AST, TO,
 *   STL, BLK, PF, +/- (then, signed in, "Post"). The chevron column's header
 *   cell has no text. OREB, DREB, FG%, 3P% and FT% are gone. No cell spans
 *   columns, so a cell's index is its column's.
 * - **Columns by width, no toggle.** In the header row, every body row and the
 *   Totals row, the FG, 3PT, FT, TO, STL, BLK and PF cells carry
 *   `Games.module.css`'s `wideOnly` class and no other cell does: a phone
 *   reads Player, MIN, PTS, REB, AST, +/-. What the class does is
 *   `box-score-css.test.ts`'s. No button in the box score; no "Scroll
 *   horizontally" text; the region has no `aria-describedby`.
 * - **Figures.** FG, 3PT and FT are made–attempted with an en dash ("8–13");
 *   MIN is m:ss; +/- is signed ("+12", "-3" or "−3", "0").
 * - **The player cell.** The row header (`th scope="row"`) holds the player
 *   link (named exactly the full name, `href` `/players/<id>`), then, for a
 *   starter only, an element with `Games.module.css`'s `position` class
 *   reading the starting position ("F"), outside the link. A bench player's
 *   header holds the link alone.
 * - **One link a row.** Every player row is the shared `StatRow` (its `tr`
 *   has `StatRow.module.css`'s `row` and `tall` classes), whose one control
 *   is the player link, with a cell after +/- holding the `LinkChevron`.
 *   Starters come first, then the bench, whose first row has `benchStart`.
 * - **Post, signed in.** A trailing "Post" column header (hidden text), and in
 *   each played row a second control, a link with `Games.module.css`'s
 *   `postLink` class in a `td` (never the row header), named "Post about
 *   <name>’s game". A guest has neither.
 * - **The foot.** `tfoot` holds two rows: Totals (row header "Totals", the
 *   team's sums in the same columns, the +/- cell empty, no link), then a row
 *   with `Games.module.css`'s `wideOnlyRow` class whose row header reads
 *   "Percentages", giving the totals' `field_goal_pct`, `three_point_pct` and
 *   `free_throw_pct` to one decimal ("56.3"), or "–" when null, in the FG,
 *   3PT and FT columns, every other cell empty.
 * - **`?line=<line_id>`** marks its row: `aria-current="true"`, the
 *   `current` class, still a shared row; only that row; scrolled into view.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import linkChevronStyles from "../../components/ui/LinkChevron.module.css";
import statRowStyles from "../../components/ui/StatRow.module.css";
import { renderAppAt, type Visitor } from "../../test/app-route";
import {
  AWAY_DID_NOT_PLAY,
  AWAY_PLAYERS,
  HOME_DID_NOT_PLAY,
  HOME_PLAYERS,
  TEST_HOME_TEAM,
  gameDetailStub,
  testGameDetail,
  testTeamBoxScore,
  totalsOf,
  type BoxScorePlayerOut,
  type GameDetailOut,
  type TeamRefOut,
} from "../../test/games";
import styles from "./Games.module.css";

const EN_DASH = String.fromCodePoint(0x2013);

const COLUMNS = [
  "Player",
  "MIN",
  "PTS",
  "FG",
  "3PT",
  "FT",
  "REB",
  "AST",
  "TO",
  "STL",
  "BLK",
  "PF",
  "+/-",
] as const;

type Column = (typeof COLUMNS)[number];

const WIDE_ONLY: readonly Column[] = [
  "FG",
  "3PT",
  "FT",
  "TO",
  "STL",
  "BLK",
  "PF",
];

const NARROW: readonly Column[] = ["Player", "MIN", "PTS", "REB", "AST", "+/-"];

/** Each line its own id, from `first` (the fixtures share one by default). */
function withLineIds(
  players: BoxScorePlayerOut[],
  first: number,
): BoxScorePlayerOut[] {
  return players.map((player, index) => ({
    ...player,
    line_id: first + index,
  }));
}

const BARNES_LINE = 74001;

function game(overrides: Partial<GameDetailOut> = {}): GameDetailOut {
  return testGameDetail({
    home_box_score: testTeamBoxScore(
      withLineIds(HOME_PLAYERS, BARNES_LINE),
      HOME_DID_NOT_PLAY,
    ),
    away_box_score: testTeamBoxScore(
      withLineIds(AWAY_PLAYERS, 74101),
      AWAY_DID_NOT_PLAY,
    ),
    ...overrides,
  });
}

const originalScrollIntoView = Element.prototype.scrollIntoView;
const scrollIntoView = vi.fn();

beforeEach(() => {
  // jsdom has no scrollIntoView; a `?line=` row calls it.
  scrollIntoView.mockReset();
  Element.prototype.scrollIntoView = scrollIntoView;
});

afterEach(() => {
  Element.prototype.scrollIntoView = originalScrollIntoView;
});

function text(element: Element | null | undefined): string {
  return (element?.textContent ?? "").replace(/\s+/g, " ").trim();
}

function fullName(player: BoxScorePlayerOut): string {
  return [player.first_name, player.last_name]
    .filter((part): part is string => part !== null && part !== "")
    .join(" ");
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

/** Open the game's page as `as` and wait for the home team's box score. */
async function openGame(
  detail: GameDetailOut = game(),
  as: Visitor = "anonymous",
  path = `/games/${detail.id}`,
): Promise<HTMLTableElement> {
  renderAppAt(path, as, [gameDetailStub([detail]).handler]);
  return (await screen.findByRole("table", {
    name: `${detail.home_team.name} box score`,
  })) as HTMLTableElement;
}

function headerRow(table: HTMLTableElement): HTMLTableRowElement {
  const row = table.tHead?.rows[0];
  if (row === undefined) throw new Error("the box score has no header row");
  return row;
}

/** The header texts, the chevron's empty header left out. */
function namedHeaders(table: HTMLTableElement): string[] {
  return [...headerRow(table).cells].map(text).filter((label) => label !== "");
}

/** The index of the column headed `label`. */
function columnIndex(table: HTMLTableElement, label: string): number {
  const index = [...headerRow(table).cells].findIndex(
    (cell) => text(cell) === label,
  );
  expect(index, `a "${label}" column`).toBeGreaterThanOrEqual(0);
  return index;
}

function cellUnder(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
  label: string,
): HTMLTableCellElement {
  const cell = row.cells[columnIndex(table, label)];
  expect(cell, `a cell under ${label}`).toBeDefined();
  return cell;
}

/** A row's text per column, keyed by the column names. */
function cellsByColumn(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
): Record<Column, string> {
  return Object.fromEntries(
    COLUMNS.map((column) => [column, text(cellUnder(table, row, column))]),
  ) as Record<Column, string>;
}

function bodyRows(table: HTMLTableElement): HTMLTableRowElement[] {
  return [...table.tBodies].flatMap((body) => [...body.rows]);
}

function footRows(table: HTMLTableElement): HTMLTableRowElement[] {
  return [...(table.tFoot?.rows ?? [])];
}

function rowOf(table: HTMLTableElement, name: string): HTMLTableRowElement {
  const row = within(table)
    .getByRole("link", { name: new RegExp(`^${name}$`) })
    .closest("tr");
  if (row === null) throw new Error(`${name} has no row`);
  return row;
}

function interactive(element: HTMLElement): HTMLElement[] {
  return [
    ...within(element).queryAllByRole("link"),
    ...within(element).queryAllByRole("button"),
  ];
}

function rowHeader(row: HTMLTableRowElement): HTMLTableCellElement {
  const header = row.querySelector<HTMLTableCellElement>('th[scope="row"]');
  if (header === null) throw new Error(`${text(row)}: no row header`);
  return header;
}

describe("the columns (F18, item 6)", () => {
  it("reads Player, MIN, PTS, FG, 3PT, FT, REB, AST, TO, STL, BLK, PF, +/- in that order, each th scope=col", async () => {
    const table = await openGame();

    expect(namedHeaders(table)).toEqual([...COLUMNS]);
    for (const gone of ["OREB", "DREB", "FG%", "3P%", "FT%", "3P"])
      expect(namedHeaders(table)).not.toContain(gone);
    for (const cell of headerRow(table).cells)
      if (text(cell) !== "") {
        expect(cell.tagName).toBe("TH");
        expect(cell).toHaveAttribute("scope", "col");
      }
  });

  it("spans no cell over two columns, so each cell sits under its header", async () => {
    const table = await openGame();

    for (const row of table.rows)
      for (const cell of row.cells) expect(cell.colSpan).toBe(1);
  });

  it("marks FG, 3PT, FT, TO, STL, BLK and PF wide-only in the head, every body row and Totals, and nothing else", async () => {
    const table = await openGame();
    const rows = [headerRow(table), ...bodyRows(table), footRows(table)[0]];

    for (const row of rows)
      for (const column of COLUMNS) {
        const cell = cellUnder(table, row, column);
        const wide = WIDE_ONLY.includes(column);
        expect(
          cell.classList.contains(styles.wideOnly),
          `${text(row.cells[0]) || "header"}: ${column} wide-only? ${wide}`,
        ).toBe(wide);
      }
  });

  it("leaves a phone Player, MIN, PTS, REB, AST and +/-", async () => {
    const table = await openGame();

    const narrow = [...headerRow(table).cells]
      .filter((cell) => !cell.classList.contains(styles.wideOnly))
      .map(text)
      .filter((label) => label !== "");
    expect(narrow).toEqual([...NARROW]);
  });

  it("has no toggle, no scroll hint, and a region named for the team with no description", async () => {
    const table = await openGame();
    const section = table.closest("section") ?? main();

    expect(within(section).queryAllByRole("button")).toEqual([]);
    expect(
      screen.queryByRole("button", { name: /full box score|more stats/i }),
    ).toBeNull();
    expect(screen.queryByText(/scroll horizontally/i)).toBeNull();
    const region = screen.getByRole("region", {
      name: `${TEST_HOME_TEAM.name} box score`,
    });
    expect(region.contains(table)).toBe(true);
    expect(region.tabIndex).toBe(0);
    expect(region).not.toHaveAttribute("aria-describedby");
  });
});

describe("a player's line", () => {
  it("shows Barnes's figures under the new columns", async () => {
    const table = await openGame();

    expect(cellsByColumn(table, rowOf(table, "Scottie Barnes"))).toEqual({
      Player: "Scottie Barnes F",
      MIN: "27:04",
      PTS: "22",
      FG: `8${EN_DASH}13`,
      "3PT": `2${EN_DASH}5`,
      FT: `4${EN_DASH}4`,
      REB: "7",
      AST: "5",
      TO: "2",
      STL: "1",
      BLK: "0",
      PF: "3",
      "+/-": "+12",
    });
  });

  it("signs +/- as -3 and 0, and shows 0–0 for nothing attempted", async () => {
    const table = await openGame();
    const dick = cellsByColumn(table, rowOf(table, "Gradey Dick"));
    const boucher = cellsByColumn(table, rowOf(table, "Chris Boucher"));

    expect(dick["+/-"]).toMatch(/^[-−]3$/);
    expect(dick.FG).toBe(`0${EN_DASH}0`);
    expect(dick.MIN).toBe("4:05");
    expect(boucher["+/-"]).toBe("0");
    expect(boucher.FG).toBe(`1${EN_DASH}1`);
    expect(boucher.MIN).toBe("0:59");
  });

  it("shows an en dash under +/- for a plus-minus that was not recorded, and the figure for a numbered one", async () => {
    // The generated type still says number until schema.d.ts is regenerated.
    const notRecorded = null as unknown as number;
    const detail = game({
      home_box_score: testTeamBoxScore(
        withLineIds(
          HOME_PLAYERS.map((player) =>
            fullName(player) === "Gradey Dick"
              ? { ...player, plus_minus: notRecorded }
              : player,
          ),
          BARNES_LINE,
        ),
        HOME_DID_NOT_PLAY,
      ),
    });
    const table = await openGame(detail);

    expect(cellsByColumn(table, rowOf(table, "Gradey Dick"))["+/-"]).toBe(
      EN_DASH,
    );
    expect(cellsByColumn(table, rowOf(table, "Scottie Barnes"))["+/-"]).toBe(
      "+12",
    );
    expect(cellsByColumn(table, rowOf(table, "Chris Boucher"))["+/-"]).toBe(
      "0",
    );
  });

  it("gives a starter a muted second line with the position only, and a bench player none", async () => {
    const table = await openGame();

    for (const player of HOME_PLAYERS) {
      const header = rowHeader(rowOf(table, fullName(player)));
      const link = within(header).getByRole("link");
      expect(link).toHaveAccessibleName(fullName(player));
      const muted = header.querySelectorAll(`.${styles.position}`);
      if (player.starter) {
        expect(muted, fullName(player)).toHaveLength(1);
        expect(text(muted[0])).toBe(player.starting_position);
        expect(link.contains(muted[0])).toBe(false);
        expect(text(header)).toBe(
          `${fullName(player)} ${player.starting_position}`,
        );
      } else {
        expect(muted, fullName(player)).toHaveLength(0);
        expect(text(header)).toBe(fullName(player));
      }
    }
  });
});

describe("every player row is one link to the player (F18, StatRow)", () => {
  it("is the tall shared row: one control, the player link in the row header, the chevron after +/-", async () => {
    const table = await openGame();
    const rows = bodyRows(table);

    expect(rows).toHaveLength(HOME_PLAYERS.length);
    rows.forEach((row, index) => {
      const player = HOME_PLAYERS[index];
      const name = fullName(player);
      expect(row, name).toHaveClass(statRowStyles.row);
      expect(row, name).toHaveClass(statRowStyles.tall);

      const controls = interactive(row);
      expect(controls, `${name}: one control a row`).toHaveLength(1);
      expect(controls[0]).toHaveRole("link");
      expect(controls[0]).toHaveAccessibleName(name);
      expect(controls[0]).toHaveAttribute(
        "href",
        `/players/${player.player_id}`,
      );
      expect(rowHeader(row).contains(controls[0])).toBe(true);

      const chevron = row.querySelector(`svg.${linkChevronStyles.chevron}`);
      expect(chevron, `${name}: a chevron`).not.toBeNull();
      expect(chevron).toHaveAttribute("aria-hidden", "true");
      const chevronCell = chevron?.closest("td") as HTMLTableCellElement;
      expect(chevronCell.cellIndex).toBeGreaterThan(columnIndex(table, "+/-"));
    });
  });

  it("puts starters first, then the bench, the first bench row marked benchStart", async () => {
    const table = await openGame();
    const rows = bodyRows(table);

    expect(rows.map((row) => text(within(row).getByRole("link")))).toEqual(
      HOME_PLAYERS.map(fullName),
    );
    const firstBench = HOME_PLAYERS.findIndex((player) => !player.starter);
    rows.forEach((row, index) =>
      expect(row.classList.contains(styles.benchStart)).toBe(
        index === firstBench,
      ),
    );
  });
});

describe("Post, the one sanctioned second control (signed in)", () => {
  it("adds a Post column and, in each played row, a Post link in a td beside the player link", async () => {
    const table = await openGame(game(), "member");
    // The box score can arrive before the account read that offers Post:
    // wait for the Post links, not just the table.
    await within(table).findAllByRole("link", { name: /^Post about/ });

    expect(namedHeaders(table)).toEqual([...COLUMNS, "Post"]);
    for (const player of HOME_PLAYERS) {
      const name = fullName(player);
      const row = rowOf(table, name);
      const controls = interactive(row);
      expect(controls, `${name}: the player link and Post`).toHaveLength(2);
      const post = within(row).getByRole("link", {
        name: `Post about ${name}’s game`,
      });
      expect(post).toHaveClass(styles.postLink);
      expect(post.closest("th")).toBeNull();
      expect(post.closest("td")).not.toBeNull();
      expect(rowHeader(row).contains(post)).toBe(false);
    }
  });

  it("is absent for a guest: no Post header and no Post link", async () => {
    const table = await openGame();

    expect(namedHeaders(table)).not.toContain("Post");
    expect(
      within(table).queryAllByRole("link", { name: /^post about/i }),
    ).toEqual([]);
  });
});

describe("the foot: Totals, then Percentages", () => {
  it("holds the Totals row then the Percentages row", async () => {
    const table = await openGame();
    const rows = footRows(table);

    expect(rows).toHaveLength(2);
    expect(text(rowHeader(rows[0]))).toBe("Totals");
    expect(text(rowHeader(rows[1]))).toBe("Percentages");
    expect(within(table.tFoot as HTMLElement).queryAllByRole("link")).toEqual(
      [],
    );
  });

  it("sums the team in the same columns, with +/- empty", async () => {
    const table = await openGame();

    expect(cellsByColumn(table, footRows(table)[0])).toEqual({
      Player: "Totals",
      MIN: "67:08",
      PTS: "49",
      FG: `18${EN_DASH}32`,
      "3PT": `5${EN_DASH}13`,
      FT: `8${EN_DASH}9`,
      REB: "11",
      AST: "12",
      TO: "2",
      STL: "1",
      BLK: "0",
      PF: "3",
      "+/-": "",
    });
  });

  it("gives the team's FG%, 3P% and FT% to one decimal under FG, 3PT and FT, every other cell empty, on a wide-only row", async () => {
    const table = await openGame();
    const row = footRows(table)[1];

    expect(row).toHaveClass(styles.wideOnlyRow);
    // 18/32, 5/13 and 8/9, as the backend rounds them: .563, .385, .889.
    expect(cellsByColumn(table, row)).toEqual({
      Player: "Percentages",
      MIN: "",
      PTS: "",
      FG: "56.3",
      "3PT": "38.5",
      FT: "88.9",
      REB: "",
      AST: "",
      TO: "",
      STL: "",
      BLK: "",
      PF: "",
      "+/-": "",
    });
  });

  it("reads the percentages from the totals, keeps the trailing zero, and shows – for null", async () => {
    const box = testTeamBoxScore(
      withLineIds(HOME_PLAYERS, BARNES_LINE),
      HOME_DID_NOT_PLAY,
    );
    const table = await openGame(
      game({
        home_box_score: {
          ...box,
          totals: {
            ...totalsOf(HOME_PLAYERS),
            field_goal_pct: 0.475,
            three_point_pct: 0.4,
            free_throw_pct: null,
          },
        },
      }),
    );
    const foot = footRows(table);
    expect(foot, "Totals, then Percentages").toHaveLength(2);
    const cells = cellsByColumn(table, foot[1]);

    expect(cells.FG).toBe("47.5");
    expect(cells["3PT"]).toBe("40.0");
    expect(cells.FT).toBe(EN_DASH);
  });
});

describe("?line=<line_id> marks its row", () => {
  it("is aria-current with the current class, alone, still a shared row, and scrolled into view", async () => {
    const table = await openGame(
      game(),
      "anonymous",
      `/games/501?line=${BARNES_LINE}`,
    );
    const row = rowOf(table, "Scottie Barnes");

    await waitFor(() => expect(row).toHaveAttribute("aria-current", "true"));
    expect(row).toHaveClass(styles.current);
    expect(row).toHaveClass(statRowStyles.row);
    expect([...main().querySelectorAll("table [aria-current]")]).toEqual([row]);
    for (const other of bodyRows(table).filter((each) => each !== row))
      expect(other.classList.contains(styles.current)).toBe(false);
    await waitFor(() =>
      expect(
        (scrollIntoView.mock.contexts as unknown[]).some(
          (target) => target instanceof Element && row.contains(target),
        ),
      ).toBe(true),
    );
  });

  it("marks a bench row on the other team's tab the same way", async () => {
    const detail = game();
    const allen = detail.away_box_score.players.find(
      (player) => player.last_name === "Allen",
    );
    if (allen === undefined) throw new Error("the fixture has no Allen");
    renderAppAt(`/games/501?line=${allen.line_id}`, "anonymous", [
      gameDetailStub([detail]).handler,
    ]);
    const away: TeamRefOut = detail.away_team;
    const table = (await screen.findByRole("table", {
      name: `${away.name} box score`,
    })) as HTMLTableElement;
    const row = rowOf(table, "Grayson Allen");

    await waitFor(() => expect(row).toHaveAttribute("aria-current", "true"));
    expect(row).toHaveClass(styles.current);
    expect(row).toHaveClass(statRowStyles.tall);
  });
});

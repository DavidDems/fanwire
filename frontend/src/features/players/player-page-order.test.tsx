/**
 * FRONTEND-073: the player page as the human specified it (2026-12-09, item
 * 7), through the real route table. "Remove everything that isn't the
 * following in its exact order."
 *
 * The interface this file pins (`.ai/tasks/FRONTEND-073/task.json`):
 *
 * - **Order, and nothing else.** In `main`: the `h1` name and the facts `dl`;
 *   then, each a `section` labelled by its `h2`: "<season> Regular Season
 *   Stats", "Next Game", "Stats", "Recent Games". Those are the page's only
 *   `h2`s. No Career, Seasons or Game log section, no points chart or its
 *   table, no "Load more games".
 * - **Active** means the newest regular-season line is today's season,
 *   `seasonKey(easternToday())`. The clock here is noon Eastern on Wed
 *   9 Dec 2026, so 2026-27. An inactive player gets only the facts and
 *   Stats (with its Career row alone), and asks neither ranks nor schedule.
 * - **Season card**: a `dl` in the section; each figure's `dt` is its label
 *   (PTS, REB, AST, FG%) and its `dd` holds the figure (one decimal, FG% as a
 *   percentage, from the player read's current regular line) in an element
 *   with `styles.seasonFigure`, and the ordinal ("6th") in an element with
 *   `styles.seasonRank`, or no ordinal for a null rank, a ranks read not yet
 *   answered or a failed one.
 * - **Next-game card**: from `GET /events/seasons/2026-27/schedule?team_id=
 *   <team.id of the newest games row>&date_from=2026-12-09`, its first
 *   `scheduled` game: the label, the away team (`TeamIcon` and name), the
 *   date ("Fri 11 Dec") and start time in the viewer's zone (date-fns
 *   `h:mm a` of the game's real instant) or "Time TBD", then the home team.
 *   Absent with no scheduled game or on a failed read.
 * - **Stats table**: headers STATS, GP, MIN, FG%, 3P%, FT%, REB, AST, BLK,
 *   STL, PF, TO, PTS (signed in, a last "Post" header); rows "Regular Season"
 *   (active only) and "Career", averages and percentages to one place. Every
 *   cell of MIN, FG%, 3P%, FT%, BLK, STL, PF and TO, header and body, carries
 *   `styles.wide`; STATS, GP, REB, AST and PTS never do. No regular games: the
 *   text "No regular-season games" instead of the table. Signed in, the Career
 *   row alone holds the one "Post about this" link (scope `regular`).
 * - **Recent games**: a list of the six newest played games of the first
 *   games page (did-not-plays skipped), each `li` one link to `/games/<id>`
 *   holding "vs" or "@", the opponent's `TeamIcon` and name, the date ("Tue
 *   8 Dec"), a "W" or "L" chip with `styles.win` / `styles.loss` (the link's
 *   name says "Won" or "Lost"), no score, and "33 PTS · 10 REB · 3 AST".
 * - **Requests**: player, games (offset 0, limit 50), ranks, schedule: once
 *   each.
 * - **See all** (FRONTEND-081): the Stats section's heading row is the `h2`
 *   and, after it in the same parent, one link whose text is "See all" to
 *   `/players/<id>/stats`, ending in the chevron (one hidden svg).
 *
 * `TeamIcon` is replaced by a stand-in that keeps its interface and renders
 * no text (as `team-icons.test.tsx` does).
 */
import { screen, waitFor, within } from "@testing-library/react";
import { format } from "date-fns";
import { HttpResponse, delay, http } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderAppAt, type Visitor } from "../../test/app-route";
import { server } from "../../test/server";
import {
  composeLinks,
  composeTarget,
  expectSpaceOutsideHiddenText,
  playerCareerAddress,
  postAboutLinks,
  signedInShown,
  signedOutShown,
} from "../../test/post-about";
import {
  finalGame,
  scheduleStub,
  scheduledGame,
  testSchedule,
  type ScheduleGameOut,
} from "../../test/schedule";
import {
  CURRENT_SEASON,
  NUGGETS,
  PLAYER_NOON,
  PLAYER_TEAM,
  SUNS,
  CELTICS,
  activePlayerDetail,
  activePlayerGames,
  limitOf,
  offsetOf,
  playerDetailStub,
  playerGamesStub,
  playerRanksStub,
  ref,
  sparsePlayerDetail,
  testPlayerDetail,
  testPlayerRanks,
  type PlayerDetailOut,
  type PlayerGameOut,
  type PlayerSeasonRanksOut,
} from "../../test/stats";
import {
  bodyRows,
  columnHeaders,
  rowText,
  tableProblems,
} from "../../test/tables";
import styles from "./Players.module.css";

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

const ACTIVE = activePlayerDetail();
const INACTIVE = testPlayerDetail(); // newest regular line 2023-24
const SPARSE = sparsePlayerDetail();
const SEASON_HEADING = `${CURRENT_SEASON} Regular Season Stats`;

/** Fri 11 Dec, 1:00 PM Eastern: the NBA Cup final, Lakers at Suns. */
const NEXT_GAME = scheduledGame({
  nba_game_id: 22600400,
  date: "2026-12-11T13:00:00",
  label: "NBA Cup Championship",
  away_team: PLAYER_TEAM,
  home_team: ref(SUNS),
});
/** Its real instant: 1:00 PM EST is 18:00 UTC. */
const NEXT_GAME_INSTANT = new Date("2026-12-11T18:00:00Z");
/** Played today: final, so never the next game. */
const TODAY_FINAL = finalGame({
  game_id: 9400,
  nba_game_id: 22600390,
  date: "2026-12-09T13:00:00",
  away_team: ref(NUGGETS),
  home_team: PLAYER_TEAM,
});
/** After the next game: never shown. */
const LATER_GAME = scheduledGame({
  nba_game_id: 22600410,
  date: "2026-12-13T19:30:00",
  away_team: ref(CELTICS),
  home_team: PLAYER_TEAM,
});

const WIDE = new Set(["MIN", "FG%", "3P%", "FT%", "BLK", "STL", "PF", "TO"]);
const HEADERS = [
  "STATS",
  "GP",
  "MIN",
  "FG%",
  "3P%",
  "FT%",
  "REB",
  "AST",
  "BLK",
  "STL",
  "PF",
  "TO",
  "PTS",
];

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(PLAYER_NOON));
});

afterEach(() => {
  vi.useRealTimers();
});

interface Options {
  player?: PlayerDetailOut;
  games?: PlayerGameOut[];
  ranks?: PlayerSeasonRanksOut | null;
  schedule?: ScheduleGameOut[];
  as?: Visitor;
}

function openPlayer({
  player = ACTIVE,
  games = activePlayerGames(),
  ranks = testPlayerRanks(),
  schedule = [TODAY_FINAL, NEXT_GAME, LATER_GAME],
  as = "anonymous",
}: Options = {}) {
  const detail = playerDetailStub([player]);
  const log = playerGamesStub({ [player.id]: games });
  const rankStub = playerRanksStub(() => ranks);
  const scheduleRead = scheduleStub((season) => testSchedule(season, schedule));
  renderAppAt(`/players/${player.id}`, as, [
    detail.handler,
    log.handler,
    rankStub.handler,
    scheduleRead.handler,
  ]);
  return { detail, games: log, ranks: rankStub, schedule: scheduleRead };
}

async function name(player: PlayerDetailOut = ACTIVE): Promise<HTMLElement> {
  const full = `${player.first_name ?? ""} ${player.last_name ?? ""}`.trim();
  return screen.findByRole("heading", { level: 1, name: full });
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function h2s(): string[] {
  return within(main())
    .queryAllByRole("heading", { level: 2 })
    .map((heading) => (heading.textContent ?? "").trim());
}

/** The `section` an `h2` named `title` heads, or null. */
function sectionNamed(title: string): HTMLElement | null {
  const heading = within(main()).queryByRole("heading", {
    level: 2,
    name: title,
  });
  return heading?.closest("section") ?? null;
}

function section(title: string): HTMLElement {
  const found = sectionNamed(title);
  if (found === null) throw new Error(`no section headed "${title}"`);
  return found;
}

async function findSection(title: string): Promise<HTMLElement> {
  await within(main()).findByRole("heading", { level: 2, name: title });
  return section(title);
}

function before(a: Element, b: Element): boolean {
  return Boolean(
    a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

/** Everything the page shows once every read has answered. */
async function settled(): Promise<void> {
  await findSection("Recent Games");
  await findSection("Next Game");
  await within(section(SEASON_HEADING)).findByText("6th");
}

// ------------------------------------------------------------------ order

describe("the page, in the human's order and nothing else", () => {
  it("shows the facts, the season card, the next game, Stats and recent games, in that order", async () => {
    openPlayer();
    const h1 = await name();
    await settled();

    expect(h2s()).toEqual([
      SEASON_HEADING,
      "Next Game",
      "Stats",
      "Recent Games",
    ]);
    const facts = main().querySelector("dl");
    if (facts === null) throw new Error("no facts list");
    expect(before(h1, facts)).toBe(true);
    const sections = [SEASON_HEADING, "Next Game", "Stats", "Recent Games"].map(
      section,
    );
    expect(before(facts, sections[0])).toBe(true);
    for (let index = 1; index < sections.length; index += 1)
      expect(before(sections[index - 1], sections[index])).toBe(true);
    // The facts as today.
    const factsText = rowText(facts);
    for (const label of [
      "Team",
      "Position",
      "Jersey",
      "Height",
      "Weight",
      "Born",
      "Country",
      "School",
      "Draft",
    ])
      expect(factsText, label).toContain(label);
  });

  it("has no Career, Seasons or Game log section, no points chart and no Load more", async () => {
    openPlayer();
    await name();
    await settled();

    for (const gone of [/^career$/i, /^seasons$/i, /^game log$/i])
      expect(within(main()).queryByRole("heading", { name: gone })).toBeNull();
    expect(screen.queryByRole("img", { name: /points/i })).toBeNull();
    const captions = [...main().querySelectorAll("caption")].map(
      (c) => c.textContent ?? "",
    );
    expect(
      captions.filter((c) =>
        /points|season by season|games played|career averages/i.test(c),
      ),
    ).toEqual([]);
    expect(
      within(main()).queryByRole("button", {
        name: /load more|show more games/i,
      }),
    ).toBeNull();
    expect(tableProblems(main())).toEqual([]);
  });

  it("shows an inactive player only the facts and Stats", async () => {
    const { games } = openPlayer({
      player: INACTIVE,
      games: activePlayerGames(),
    });
    await name(INACTIVE);
    await findSection("Stats");
    await waitFor(() => expect(games.requests).toHaveLength(1));

    expect(h2s()).toEqual(["Stats"]);
    expect(sectionNamed("Next Game")).toBeNull();
    expect(sectionNamed("Recent Games")).toBeNull();
    expect(
      within(main()).queryByRole("heading", { name: /regular season stats/i }),
    ).toBeNull();
  });
});

// ------------------------------------------------------------ season card

/** The `dd` of the season card's figure labelled `label`. */
function seasonFigure(label: string): HTMLElement {
  const card = section(SEASON_HEADING);
  const term = [...card.querySelectorAll("dt")].find(
    (dt) => (dt.textContent ?? "").trim() === label,
  );
  const value = term?.nextElementSibling;
  if (!(value instanceof HTMLElement) || value.tagName !== "DD")
    throw new Error(`no ${label} figure in the season card`);
  return value;
}

function figureText(dd: HTMLElement): string {
  return (
    dd.querySelector(`.${styles.seasonFigure}`)?.textContent ?? ""
  ).trim();
}

function rankText(dd: HTMLElement): string {
  return (dd.querySelector(`.${styles.seasonRank}`)?.textContent ?? "").trim();
}

const ORDINAL = /\d+(st|nd|rd|th)\b/;

describe("the season card", () => {
  it("shows PTS, REB, AST and FG% to one place, each with its league rank", async () => {
    openPlayer();
    await name();
    await settled();

    const card = section(SEASON_HEADING);
    expect(
      [...card.querySelectorAll("dt")].map((dt) => dt.textContent?.trim()),
    ).toEqual(["PTS", "REB", "AST", "FG%"]);
    expect(figureText(seasonFigure("PTS"))).toBe("24.4");
    expect(figureText(seasonFigure("REB"))).toBe("8.1");
    expect(figureText(seasonFigure("AST"))).toBe("9.2");
    expect(figureText(seasonFigure("FG%"))).toBe("53.6");
    expect(rankText(seasonFigure("PTS"))).toBe("6th");
    expect(rankText(seasonFigure("REB"))).toBe("22nd");
    expect(rankText(seasonFigure("AST"))).toBe("13th");
  });

  it("shows no ordinal for a null rank", async () => {
    openPlayer();
    await name();
    await settled();

    const fg = seasonFigure("FG%");
    expect(figureText(fg)).toBe("53.6");
    expect(fg.textContent ?? "").not.toMatch(ORDINAL);
  });

  it.each([
    [
      { points: 1, rebounds: 2, assists: 3, field_goal_pct: 111 },
      ["1st", "2nd", "3rd", "111th"],
    ],
    [
      { points: 21, rebounds: 112, assists: 101, field_goal_pct: 11 },
      ["21st", "112th", "101st", "11th"],
    ],
  ])("writes ranks %j as ordinals", async (ranks, expected) => {
    openPlayer({
      ranks: testPlayerRanks({
        points: { value: 24.4, rank: ranks.points },
        rebounds: { value: 8.1, rank: ranks.rebounds },
        assists: { value: 9.2, rank: ranks.assists },
        field_goal_pct: { value: 0.536, rank: ranks.field_goal_pct },
      }),
    });
    await name();
    await findSection(SEASON_HEADING);
    await within(section(SEASON_HEADING)).findByText(expected[0]);

    expect(
      ["PTS", "REB", "AST", "FG%"].map((label) =>
        rankText(seasonFigure(label)),
      ),
    ).toEqual(expected);
  });

  it("shows the figures from the player read while the ranks load, with no ordinals", async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    openPlayer();
    // Installed after the page's own stubs, so it answers first.
    server.use(
      http.get(
        "*/events/players/:player_id/seasons/:season/ranks",
        async () => {
          await gate;
          return HttpResponse.json(testPlayerRanks());
        },
      ),
    );
    await name();
    await findSection(SEASON_HEADING);

    expect(figureText(seasonFigure("PTS"))).toBe("24.4");
    expect(section(SEASON_HEADING).textContent ?? "").not.toMatch(ORDINAL);
    release();
    await within(section(SEASON_HEADING)).findByText("6th");
  });

  it("leaves the ranks empty when the ranks read fails", async () => {
    const opened = openPlayer();
    opened.ranks.fail();
    await name();
    await findSection(SEASON_HEADING);
    await waitFor(() =>
      expect(opened.ranks.requests.length).toBeGreaterThan(0),
    );
    await findSection("Recent Games");

    expect(figureText(seasonFigure("PTS"))).toBe("24.4");
    expect(section(SEASON_HEADING).textContent ?? "").not.toMatch(ORDINAL);
    expect(within(section(SEASON_HEADING)).queryByRole("alert")).toBeNull();
  });
});

// -------------------------------------------------------- next-game card

describe("the next-game card", () => {
  it("asks the schedule for the player's team from today", async () => {
    const { schedule } = openPlayer();
    await name();
    await settled();

    expect(schedule.requests).toHaveLength(1);
    expect(schedule.requests[0].season).toBe(CURRENT_SEASON);
    expect(schedule.requests[0].query.get("team_id")).toBe(
      String(PLAYER_TEAM.id),
    );
    expect(schedule.requests[0].query.get("date_from")).toBe("2026-12-09");
  });

  it("shows the first scheduled game: its label, the away team, the date and time, then the home team", async () => {
    openPlayer();
    await name();
    const card = await findSection("Next Game");
    const time = format(NEXT_GAME_INSTANT, "h:mm a");
    await waitFor(() =>
      expect(rowText(card)).toContain("NBA Cup Championship"),
    );
    const text = rowText(card);

    expect(text).toContain("Fri 11 Dec");
    expect(text).toContain(time);
    const away = text.indexOf("Lakers");
    const date = text.indexOf("Fri 11 Dec");
    const home = text.indexOf("Suns");
    expect(away).toBeGreaterThanOrEqual(0);
    expect(away).toBeLessThan(date);
    expect(date).toBeLessThan(home);
    expect(card.querySelector('[data-team-icon="LAL"]')).not.toBeNull();
    expect(card.querySelector('[data-team-icon="PHX"]')).not.toBeNull();
    // Neither today's final nor the later game.
    expect(card.querySelector('[data-team-icon="DEN"]')).toBeNull();
    expect(card.querySelector('[data-team-icon="BOS"]')).toBeNull();
    expect(text).not.toMatch(/Time TBD/);
  });

  it('shows "Time TBD" for a game with no start time', async () => {
    openPlayer({
      schedule: [
        scheduledGame({
          nba_game_id: 22600420,
          date: "2026-12-11T00:00:00",
          time_tbd: true,
          away_team: ref(SUNS),
          home_team: PLAYER_TEAM,
        }),
      ],
    });
    await name();
    const card = await findSection("Next Game");
    await waitFor(() => expect(rowText(card)).toContain("Time TBD"));
    const text = rowText(card);

    expect(text).toContain("Fri 11 Dec");
    expect(text.indexOf("Suns")).toBeLessThan(text.indexOf("Lakers"));
    expect(text).not.toMatch(/\d{1,2}:\d{2}/);
  });

  it("is absent when the team has no scheduled game", async () => {
    const { schedule } = openPlayer({ schedule: [TODAY_FINAL] });
    await name();
    await findSection("Recent Games");
    await waitFor(() => expect(schedule.requests).toHaveLength(1));
    await findSection("Stats");

    expect(sectionNamed("Next Game")).toBeNull();
  });

  it("is absent when the schedule read fails", async () => {
    const opened = openPlayer();
    opened.schedule.fail();
    await name();
    await findSection("Recent Games");
    await waitFor(() =>
      expect(opened.schedule.requests.length).toBeGreaterThan(0),
    );

    expect(sectionNamed("Next Game")).toBeNull();
    expect(h2s()).toEqual([SEASON_HEADING, "Stats", "Recent Games"]);
  });
});

// ------------------------------------------------------------ Stats table

function statsTable(): HTMLTableElement {
  const table = section("Stats").querySelector("table");
  if (table === null) throw new Error("no table in Stats");
  return table;
}

function rowHeaders(table: HTMLTableElement): string[] {
  return bodyRows(table).map((row) =>
    (row.querySelector('th[scope="row"]')?.textContent ?? "").trim(),
  );
}

function rowNamed(table: HTMLTableElement, title: string): HTMLTableRowElement {
  const row = bodyRows(table).find(
    (candidate) =>
      (candidate.querySelector('th[scope="row"]')?.textContent ?? "").trim() ===
      title,
  );
  if (row === undefined) throw new Error(`no "${title}" row`);
  return row;
}

/** The row's cells by the table's column headers (the first 13). */
function cellsByHeader(
  table: HTMLTableElement,
  row: HTMLTableRowElement,
): Record<string, string> {
  const headers = columnHeaders(table);
  return Object.fromEntries(
    HEADERS.map((header) => [
      header,
      (row.cells[headers.indexOf(header)]?.textContent ?? "").trim(),
    ]),
  );
}

describe("the Stats table", () => {
  it("has the human's columns, a Regular Season row and a Career row", async () => {
    openPlayer();
    await name();
    await settled();
    const table = statsTable();

    expect(columnHeaders(table)).toEqual(HEADERS);
    expect(rowHeaders(table)).toEqual(["Regular Season", "Career"]);
    expect(tableProblems(section("Stats"))).toEqual([]);
  });

  it("shows the current season's regular line per game, percentages to one place", async () => {
    openPlayer();
    await name();
    await settled();
    const table = statsTable();

    expect(cellsByHeader(table, rowNamed(table, "Regular Season"))).toEqual({
      STATS: "Regular Season",
      GP: "20",
      MIN: "34.6",
      "FG%": "53.6",
      "3P%": "39.1",
      "FT%": "83.6",
      REB: "8.1",
      AST: "9.2",
      BLK: "0.6",
      STL: "1.1",
      PF: "1.7",
      TO: "3.4",
      PTS: "24.4",
    });
  });

  it("shows the career regular line on the Career row", async () => {
    openPlayer();
    await name();
    await settled();
    const table = statsTable();
    const { GP, ...rest } = cellsByHeader(table, rowNamed(table, "Career"));

    expect(GP).toMatch(/^1,?492$/);
    expect(rest).toEqual({
      STATS: "Career",
      MIN: "37.9",
      "FG%": "50.6",
      "3P%": "34.8",
      "FT%": "73.6",
      REB: "7.5",
      AST: "7.4",
      BLK: "0.7",
      STL: "1.5",
      PF: "1.8",
      TO: "3.5",
      PTS: "27.1",
    });
  });

  it("marks every cell outside STATS, GP, PTS, REB and AST wide-only, header and body", async () => {
    openPlayer();
    await name();
    await settled();
    const table = statsTable();
    const headers = columnHeaders(table);
    const rows = [...(table.tHead?.rows ?? []), ...bodyRows(table)];
    expect(rows.length).toBe(3);

    for (const row of rows) {
      HEADERS.forEach((header) => {
        const cell = row.cells[headers.indexOf(header)];
        expect(
          cell.classList.contains(styles.wide),
          `${header} in "${rowText(row)}"`,
        ).toBe(WIDE.has(header));
      });
    }
  });

  it("has only the Career row for an inactive player", async () => {
    openPlayer({ player: INACTIVE });
    await name(INACTIVE);
    await findSection("Stats");

    expect(rowHeaders(statsTable())).toEqual(["Career"]);
  });

  it('says "No regular-season games" instead of a table for a player with none', async () => {
    openPlayer({ player: SPARSE, games: [] });
    await name(SPARSE);
    const stats = await findSection("Stats");

    expect(stats.textContent).toContain("No regular-season games");
    expect(stats.querySelector("table")).toBeNull();
  });
});

// FRONTEND-081: the Stats section's heading row ends with "See all", a
// standalone link with FRONTEND-069's chevron to `/players/<id>/stats`. The
// `h2` stays named "Stats": the link is beside it, not inside it. The page
// it opens is `player-stats-page.test.tsx`'s.
describe("the Stats section's See all", () => {
  function seeAll(): HTMLElement {
    const links = within(section("Stats")).queryAllByRole("link", {
      name: /^See all/,
    });
    expect(links, "one See all link in Stats").toHaveLength(1);
    return links[0];
  }

  it.each([
    ["an active", ACTIVE],
    ["an inactive", INACTIVE],
  ])(
    "ends the heading row for %s player, linking to the stats page",
    async (_kind, player) => {
      openPlayer({ player });
      await name(player);
      const stats = await findSection("Stats");
      const heading = within(stats).getByRole("heading", { level: 2 });

      const link = seeAll();
      expect(link).toHaveAttribute("href", `/players/${player.id}/stats`);
      expect((link.textContent ?? "").trim()).toBe("See all");
      expect(heading).toHaveAccessibleName("Stats");
      expect(heading.contains(link)).toBe(false);
      // The heading row: the h2 and the link share a parent, the link last.
      expect(link.parentElement).toBe(heading.parentElement);
      expect(heading.parentElement?.lastElementChild).toBe(link);
      expect(before(heading, link)).toBe(true);
      const table = stats.querySelector("table");
      if (table !== null) expect(before(link, table)).toBe(true);
    },
  );

  it("ends with the chevron, the link's one hidden svg", async () => {
    openPlayer();
    await name();
    await findSection("Stats");

    const link = seeAll();
    expect(link.querySelectorAll('svg[aria-hidden="true"]')).toHaveLength(1);
    expect(link.querySelectorAll("svg")).toHaveLength(1);
  });
});

describe("the Career row's Post cell", () => {
  it("holds the one Post about this link, scope regular, when signed in", async () => {
    openPlayer({ as: "member" });
    await name();
    await signedInShown();
    await settled();
    const table = statsTable();
    const career = rowNamed(table, "Career");

    const links = postAboutLinks(career);
    expect(links).toHaveLength(1);
    expect(composeTarget(links[0].getAttribute("href"))).toEqual(
      playerCareerAddress(ACTIVE.id, "regular"),
    );
    expect(links[0]).toHaveAccessibleName(/LeBron James/);
    expect(links[0]).toHaveAccessibleName(/career/i);
    expectSpaceOutsideHiddenText(links[0]);
    expect(composeLinks(rowNamed(table, "Regular Season"))).toEqual([]);
    expect(composeLinks(main())).toHaveLength(1);
    expect(columnHeaders(table).slice(0, HEADERS.length)).toEqual(HEADERS);
  });

  it("is not there for a guest", async () => {
    openPlayer();
    await name();
    await signedOutShown();
    await settled();

    expect(composeLinks(main())).toEqual([]);
    expect(columnHeaders(statsTable())).toEqual(HEADERS);
  });
});

// ----------------------------------------------------------- recent games

function recentItems(): HTMLElement[] {
  const list = within(section("Recent Games")).getByRole("list");
  return within(list).getAllByRole("listitem");
}

function onlyLink(item: HTMLElement): HTMLElement {
  const links = within(item).queryAllByRole("link");
  const buttons = within(item).queryAllByRole("button");
  expect(links, rowText(item)).toHaveLength(1);
  expect(buttons).toHaveLength(0);
  return links[0];
}

describe("the recent games", () => {
  it("are the six newest played games, did-not-plays skipped, each one link to its game", async () => {
    openPlayer();
    await name();
    await settled();

    const items = recentItems();
    expect(items).toHaveLength(6);
    expect(items.map((item) => onlyLink(item).getAttribute("href"))).toEqual(
      [8100, 8101, 8103, 8104, 8105, 8106].map((id) => `/games/${id}`),
    );
  });

  it("shows a home win: vs, the opponent, the date, W and the player's line, with no score", async () => {
    openPlayer();
    await name();
    await settled();

    const link = onlyLink(recentItems()[0]);
    const text = rowText(link);
    expect(text).toMatch(/\bvs\b/);
    expect(text).toContain("Suns");
    expect(link.querySelector('[data-team-icon="PHX"]')).not.toBeNull();
    expect(text).toContain("Tue 8 Dec");
    expect(text).toContain("33 PTS · 10 REB · 3 AST");
    expect(text).not.toMatch(figureOf(118));
    expect(text).not.toMatch(figureOf(104));
    const chip = within(link).getByText("W");
    expect(chip.classList.contains(styles.win)).toBe(true);
    expect(link).toHaveAccessibleName(/\bwon\b/i);
  });

  it("shows an away loss with @ and L", async () => {
    openPlayer();
    await name();
    await settled();

    const link = onlyLink(recentItems()[1]);
    const text = rowText(link);
    expect(text).toContain("@");
    expect(text).not.toMatch(/\bvs\b/);
    expect(text).toContain("Suns");
    expect(text).toContain("Sun 6 Dec");
    expect(text).not.toMatch(figureOf(99));
    expect(text).not.toMatch(figureOf(107));
    const chip = within(link).getByText("L");
    expect(chip.classList.contains(styles.loss)).toBe(true);
    expect(link).toHaveAccessibleName(/\blost\b/i);
  });
});

function figureOf(n: number): RegExp {
  return new RegExp(`(?<!\\d)${n}(?!\\d)`);
}

// --------------------------------------------------------------- requests

describe("the requests", () => {
  it("reads the player, the first games page, the ranks and the schedule once each", async () => {
    const opened = openPlayer();
    await name();
    await settled();
    // Give any stray refetch its chance.
    await delay(50);

    expect(opened.detail.requests).toHaveLength(1);
    expect(opened.games.requests).toHaveLength(1);
    expect(offsetOf(opened.games.requests[0].query)).toBe(0);
    expect(limitOf(opened.games.requests[0].query, 50)).toBe(50);
    expect(opened.ranks.requests).toHaveLength(1);
    expect(opened.ranks.requests[0].path).toEqual({
      player_id: String(ACTIVE.id),
      season: CURRENT_SEASON,
    });
    expect(opened.schedule.requests).toHaveLength(1);
  });

  it("asks an inactive player for neither ranks nor schedule", async () => {
    const opened = openPlayer({ player: INACTIVE });
    await name(INACTIVE);
    await findSection("Stats");
    await waitFor(() => expect(opened.games.requests).toHaveLength(1));
    await delay(50);

    expect(opened.detail.requests).toHaveLength(1);
    expect(opened.ranks.requests).toHaveLength(0);
    expect(opened.schedule.requests).toHaveLength(0);
  });
});

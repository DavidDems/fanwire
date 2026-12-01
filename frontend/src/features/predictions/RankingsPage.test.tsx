/**
 * FRONTEND-066: the Rankings page at `/rankings`, through the real route
 * table (`renderAppAt`), with predictions on (`predictionsOn`, the shell's
 * one `GET /predictions/model`) and the leaderboards stub of `test/rankings.ts`.
 * Contract: `.ai/tasks/FRONTEND-066/task.json` (every acceptance criterion)
 * and `.ai/tasks/FRONTEND-066/brief.md`; the route is
 * `wiki/CodeContext/Modules/0x09-predictions.md` "Boards".
 *
 * The interface this file pins:
 *
 * - `routes/routes.tsx` maps the public path "rankings" to a `lazy()`
 *   `RankingsPage` (`features/predictions/RankingsPage.tsx`); its one h1 is
 *   "Rankings". A 404 from the leaderboards read renders `NotFoundView`
 *   (h1 "Not found") and nothing more is requested.
 * - The address holds `?board=points|beat_model`, `?period=YYYY-MM|YYYY-YY`
 *   and `?scope=global|following`; a missing or invalid value is the default
 *   (points, the current Eastern month, global; the season on Beat the
 *   model). A control change replaces the history entry.
 * - Controls in order: a `SegmentedTabs` tablist "Board" (Points, Beat the
 *   model), a native select "Period" (Points) or the text "2026–27 season"
 *   (Beat the model), a tablist "Scope" (Global, Following).
 * - Each board is one `GET /predictions/leaderboards` with exactly
 *   `board`, `period` (month|season), `key` and `scope`, plus `before_rank`
 *   on Load more. A guest never requests a following board.
 * - The table (a `ScrollTable`) is named by its caption ("Points · November
 *   2026 · Global"); columns Rank, Player, Points|Net, W–L, Accuracy; the
 *   player cell is the row header with a link to `/profile/<id>`.
 * - Ties: a visible "T-2" that is `aria-hidden`, beside visually hidden
 *   "Tied for 2nd". Unranked: "—" with hidden "Not ranked".
 * - The viewer's `me` row is pinned in the first `tbody`, with hidden
 *   "(you)"; their loaded row has `aria-current="true"` and `styles.current`.
 * - The ghost row ("Our prediction" / "if it picked every game") carries
 *   `styles.ghost`; a player cell's second line carries `styles.note`; Load
 *   more is `Button` secondary plus `styles.loadMore`
 *   (`rankings-css.test.ts` reads those classes from the stylesheet).
 *
 * Request counts read only the leaderboards stub's own requests, so the
 * shell's one `GET /predictions/model` is left out
 * (`wiki/CodeContext/Modules/0x08l-frontend-predictions.md` "Availability").
 */
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  afterEach,
  beforeAll,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { setTokenProvider } from "../../api/client";
import buttonStyles from "../../components/ui/Button.module.css";
import { renderAppAt, type AppRender } from "../../test/app-route";
import { TEST_ID_TOKEN } from "../../test/auth";
import {
  elementWithText,
  elementsWithText,
  predictionsOn,
  predictionsSettled,
} from "../../test/predictions";
import {
  BAD_CURSOR,
  BEAT_MODEL_GLOBAL,
  EMPTY_FOLLOWING,
  EMPTY_GLOBAL,
  NEXT_CURSOR,
  POINTS_MONTH_FOLLOWING,
  POINTS_MONTH_GLOBAL,
  POINTS_MONTH_PAGE_1,
  POINTS_MONTH_PAGE_2,
  VIEWER_NAME,
  leaderboardIs,
  testMe,
  testModelRow,
  type LeaderboardAnswer,
  type LeaderboardStub,
  type PredictionBoardOut,
} from "../../test/rankings";
import { bodyRows, columnHeaders, tableProblems } from "../../test/tables";
import styles from "./RankingsPage.module.css";

const PATH = "/rankings";
/** Noon Eastern, 18 November 2026: the current month is November. */
const NOV_18_NOON = "2026-11-18T17:00:00Z";

const LOADING = "Loading rankings…";
const FAILED = "We could not load the rankings just now.";
const NOVEMBER_GLOBAL = "Points · November 2026 · Global";
const OCTOBER_GLOBAL = "Points · October 2026 · Global";
const SEASON_GLOBAL = "Points · 2026–27 season · Global";
const BEAT_GLOBAL = "Beat the model · 2026–27 season · Global";
const NOVEMBER_FOLLOWING = "Points · November 2026 · Following";
const MINIMUM_MONTH =
  "Global rankings list players with at least 17 settled picks this month.";
const MINIMUM_SEASON =
  "Global rankings list players with at least 53 settled picks this season.";
const MINIMUM_BEAT =
  "Global rankings list players with at least 11 picks against our prediction this season.";
const NO_MINIMUM = "No minimum on Following.";
const VERIFY = "Verify your email to appear on the leaderboard";
const EMPTY_GLOBAL_TEXT = "No one has qualified for this board yet.";
const EMPTY_FOLLOWING_TEXT =
  "No settled picks from you or the people you follow yet.";
const GUEST_FOLLOWING = "Sign in to see your friends";

const POINTS_HEADERS = ["Rank", "Player", "Points", "W–L", "Accuracy"];
const BEAT_HEADERS = ["Rank", "Player", "Net", "W–L", "Accuracy"];

/** The guest's view of `POINTS_MONTH_GLOBAL`, each row's visible cells. */
const NOVEMBER_ROWS = [
  ["1", "courtvision", "214", "38–21", "64%"],
  ["T-2", "benchmob", "187", "33–19", "63%"],
  ["T-2", "zonepress", "187", "29–22", "57%"],
  ["4", "raptorsfan", "163", "30–23", "57%"],
  ["5", "fastbreak", "151", "27–26", "51%"],
];

/** `testModelRow()` as its visible cells. */
const GHOST = [
  "—",
  "Our prediction if it picked every game",
  "175",
  "34–19",
  "64%",
];

function clock(iso: string): void {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(iso));
}

beforeAll(async () => {
  // Transform the lazy page once, before any timed `findBy…`.
  await import("./RankingsPage");
}, 30_000);

beforeEach(() => {
  clock(NOV_18_NOON);
});

afterEach(() => {
  vi.useRealTimers();
  setTokenProvider(() => null);
});

// --- Reading the page ---------------------------------------------------------

function main(): HTMLElement {
  return screen.getByRole("main");
}

function collapse(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

/** The text nodes under `element` not inside a node `skip` matches, spaced. */
function textSkipping(element: Element, skip: string): string {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  const parts: string[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.parentElement?.closest(skip)) continue;
    parts.push(node.textContent ?? "");
  }
  return collapse(parts.join(" "));
}

/** What a sighted reader sees: hidden text left out. */
function visibleText(element: Element): string {
  return textSkipping(element, ".visually-hidden");
}

/** What a screen reader reads: `aria-hidden` text left out. */
function spokenText(element: Element): string {
  return textSkipping(element, '[aria-hidden="true"]');
}

function visibleRows(rows: HTMLTableRowElement[]): string[][] {
  return rows.map((row) => [...row.cells].map(visibleText));
}

function follows(first: Node, second: Node): boolean {
  return (
    (first.compareDocumentPosition(second) &
      Node.DOCUMENT_POSITION_FOLLOWING) !==
    0
  );
}

/** `element` or an ancestor up to `stop` carries `className`. */
function carries(element: Element, className: string, stop: Element): boolean {
  for (let at: Element | null = element; at; at = at.parentElement) {
    if (at.classList.contains(className)) return true;
    if (at === stop) return false;
  }
  return false;
}

/** The one text that reads `text` exactly is visually hidden and spoken. */
function expectHidden(root: Element, text: string): void {
  const element = elementWithText(root, text);
  expect(element.closest(".visually-hidden")).not.toBeNull();
  expect(element.closest('[aria-hidden="true"]')).toBeNull();
}

/** A rank cell reading "T-n" visibly (aria-hidden) and "Tied for …" aloud. */
function expectTied(cell: Element, visible: string, spoken: string): void {
  const shown = elementWithText(cell, visible);
  expect(shown.closest('[aria-hidden="true"]')).not.toBeNull();
  expectHidden(cell, spoken);
  expect(visibleText(cell)).toBe(visible);
  expect(spokenText(cell)).toBe(spoken);
}

function rowHeader(row: HTMLTableRowElement): HTMLElement {
  const header = row.querySelector<HTMLElement>('th[scope="row"]');
  if (header === null)
    throw new Error(`no row header in "${visibleText(row)}"`);
  return header;
}

function tablist(name: string): HTMLElement {
  return within(main()).getByRole("tablist", { name });
}

function selectedTab(name: string): string {
  return (
    within(tablist(name))
      .getAllByRole("tab")
      .find((tab) => tab.getAttribute("aria-selected") === "true")
      ?.textContent?.trim() ?? ""
  );
}

function periodSelect(): HTMLSelectElement {
  return within(main()).getByRole("combobox", {
    name: "Period",
  }) as HTMLSelectElement;
}

function params(app: AppRender): URLSearchParams {
  return new URLSearchParams(app.router.state.location.search);
}

async function table(caption: string): Promise<HTMLTableElement> {
  return (await screen.findByRole(
    "table",
    { name: caption },
    { timeout: 5000 },
  )) as HTMLTableElement;
}

/** Let what is in flight settle, so an assertion that nothing more happens is not just early. */
async function settled(app: AppRender, stub: LeaderboardStub, count: number) {
  await predictionsSettled(app.queryClient, () => stub.requests.length, count);
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

interface Opened {
  app: AppRender;
  stub: LeaderboardStub;
}

/** Open `path` as `as`, predictions on, the leaderboards answering `answer`. */
function render(
  path: string,
  as: "anonymous" | "member",
  answer?: LeaderboardAnswer,
): Opened {
  const stub = leaderboardIs(answer);
  // `renderAppAt` installs no token provider (only `App.tsx` does), so a
  // member's reads would go out unsigned and the board would answer no `me`.
  setTokenProvider(() => (as === "member" ? TEST_ID_TOKEN : null));
  const app = renderAppAt(path, as, [predictionsOn().handler, stub.handler]);
  return { app, stub };
}

/** `render`, then wait for the table captioned `caption`. */
async function openOn(
  path: string,
  as: "anonymous" | "member",
  caption: string,
  answer?: LeaderboardAnswer,
): Promise<Opened & { table: HTMLTableElement }> {
  const opened = render(path, as, answer);
  const found = await table(caption);
  return { ...opened, table: found };
}

/** Answer `board` (whatever the query), `me` null for a guest. */
function always(board: PredictionBoardOut): LeaderboardAnswer {
  return () => board;
}

// --- The route, the gate and the read -----------------------------------------

describe("the route and the gate", () => {
  it('is public: a guest reads the page, whose one h1 is "Rankings"', async () => {
    await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(
      within(main())
        .getAllByRole("heading", { level: 1 })
        .map((heading) => collapse(heading.textContent ?? "")),
    ).toEqual(["Rankings"]);
  });

  it("renders the app's Not found view on a 404 (predictions off), and requests nothing more", async () => {
    const stub = leaderboardIs();
    stub.refuse(404);
    const app = renderAppAt(PATH, "anonymous", [stub.handler]);

    expect(
      await screen.findByRole(
        "heading",
        { level: 1, name: "Not found" },
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
    await settled(app, stub, 1);

    expect(
      screen.queryByRole("heading", { level: 1, name: "Rankings" }),
    ).toBeNull();
    expect(screen.queryByRole("tablist", { name: "Board" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
    expect(stub.requests).toHaveLength(1);
  });
});

describe("the read and its query", () => {
  it("reads the default board: points, this Eastern month, global, and nothing else", async () => {
    const { stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(stub.queries()).toEqual([
      { board: "points", period: "month", key: "2026-11", scope: "global" },
    ]);
  });

  it.each([
    [
      "?period=2026-10",
      OCTOBER_GLOBAL,
      { board: "points", period: "month", key: "2026-10", scope: "global" },
    ],
    [
      "?period=2026-27",
      SEASON_GLOBAL,
      { board: "points", period: "season", key: "2026-27", scope: "global" },
    ],
    [
      "?board=beat_model",
      BEAT_GLOBAL,
      {
        board: "beat_model",
        period: "season",
        key: "2026-27",
        scope: "global",
      },
    ],
    [
      "?board=beat_model&period=2026-10",
      BEAT_GLOBAL,
      {
        board: "beat_model",
        period: "season",
        key: "2026-27",
        scope: "global",
      },
    ],
    [
      "?board=pointz&period=2026-13&scope=friends",
      NOVEMBER_GLOBAL,
      { board: "points", period: "month", key: "2026-11", scope: "global" },
    ],
    [
      "?period=november",
      NOVEMBER_GLOBAL,
      { board: "points", period: "month", key: "2026-11", scope: "global" },
    ],
  ])("reads %s as the board captioned %s", async (search, caption, query) => {
    const { stub } = await openOn(`${PATH}${search}`, "anonymous", caption);

    expect(stub.queries()).toEqual([query]);
  });

  it("reads a following board for a signed-in viewer", async () => {
    const { stub } = await openOn(
      `${PATH}?scope=following`,
      "member",
      NOVEMBER_FOLLOWING,
    );

    expect(stub.queries()).toEqual([
      { board: "points", period: "month", key: "2026-11", scope: "following" },
    ]);
    expect(stub.requests[0].authorization).not.toBeNull();
  });

  it("is still November at 23:30 Eastern on 30 November (December in UTC)", async () => {
    clock("2026-11-30T23:30:00-05:00");
    const { stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(stub.queries()[0]).toEqual({
      board: "points",
      period: "month",
      key: "2026-11",
      scope: "global",
    });
  });

  it("is December at 00:30 Eastern on 1 December", async () => {
    clock("2026-12-01T00:30:00-05:00");
    const { stub } = await openOn(
      PATH,
      "anonymous",
      "Points · December 2026 · Global",
    );

    expect(stub.queries()[0]).toEqual({
      board: "points",
      period: "month",
      key: "2026-12",
      scope: "global",
    });
    expect(
      within(periodSelect())
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "This month",
      "November 2026",
      "October 2026",
      "2026–27 season",
    ]);
  });
});

// --- The controls and the address ---------------------------------------------

describe("the controls", () => {
  it("are, in order, the Board bar, the Period select and the Scope bar, then the minimum line and the table", async () => {
    const { table: board } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    const boardBar = tablist("Board");
    const period = periodSelect();
    const scopeBar = tablist("Scope");
    const minimum = elementWithText(main(), MINIMUM_MONTH);
    expect(follows(boardBar, period)).toBe(true);
    expect(follows(period, scopeBar)).toBe(true);
    expect(follows(scopeBar, minimum)).toBe(true);
    expect(follows(minimum, board)).toBe(true);
  });

  it("label their tabs and options exactly, with the defaults selected", async () => {
    await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(
      within(tablist("Board"))
        .getAllByRole("tab")
        .map((tab) => tab.textContent?.trim()),
    ).toEqual(["Points", "Beat the model"]);
    expect(
      within(tablist("Scope"))
        .getAllByRole("tab")
        .map((tab) => tab.textContent?.trim()),
    ).toEqual(["Global", "Following"]);
    expect(selectedTab("Board")).toBe("Points");
    expect(selectedTab("Scope")).toBe("Global");

    const select = periodSelect();
    expect(select.tagName).toBe("SELECT");
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["This month", "October 2026", "2026–27 season"]);
    expect(select.selectedOptions[0].textContent).toBe("This month");
  });

  it("lists March back to October 2026 on 10 March 2027", async () => {
    clock("2027-03-10T17:00:00Z");
    render(PATH, "anonymous");
    await table("Points · March 2027 · Global");

    expect(
      within(periodSelect())
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "This month",
      "February 2027",
      "January 2027",
      "December 2026",
      "November 2026",
      "October 2026",
      "2026–27 season",
    ]);
  });

  it("selects the address's period in the select", async () => {
    await openOn(`${PATH}?period=2026-10`, "anonymous", OCTOBER_GLOBAL);

    expect(periodSelect().selectedOptions[0].textContent).toBe("October 2026");
  });

  it('shows "2026–27 season" as text on Beat the model, with no Period select', async () => {
    await openOn(`${PATH}?board=beat_model`, "anonymous", BEAT_GLOBAL);

    expect(
      within(main()).queryByRole("combobox", { name: "Period" }),
    ).toBeNull();
    const season = elementWithText(main(), "2026–27 season");
    expect(follows(tablist("Board"), season)).toBe(true);
    expect(follows(season, tablist("Scope"))).toBe(true);
    expect(selectedTab("Board")).toBe("Beat the model");
  });

  it("Beat the model: writes ?board=beat_model, replacing the entry, and reads that board", async () => {
    const user = userEvent.setup();
    const { app, stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    await user.click(
      within(tablist("Board")).getByRole("tab", { name: "Beat the model" }),
    );
    await table(BEAT_GLOBAL);

    expect(params(app).get("board")).toBe("beat_model");
    expect(app.router.state.historyAction).toBe("REPLACE");
    expect(stub.queries().at(-1)).toEqual({
      board: "beat_model",
      period: "season",
      key: "2026-27",
      scope: "global",
    });
  });

  it("Period: writes ?period=2026-10, replacing the entry, and reads October", async () => {
    const user = userEvent.setup();
    const { app, stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    await user.selectOptions(periodSelect(), "October 2026");
    await table(OCTOBER_GLOBAL);

    expect(params(app).get("period")).toBe("2026-10");
    expect(app.router.state.historyAction).toBe("REPLACE");
    expect(stub.queries().at(-1)).toEqual({
      board: "points",
      period: "month",
      key: "2026-10",
      scope: "global",
    });
  });

  it("Period: the season option writes ?period=2026-27 and reads the season board", async () => {
    const user = userEvent.setup();
    const { app, stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    await user.selectOptions(periodSelect(), "2026–27 season");
    await table(SEASON_GLOBAL);

    expect(params(app).get("period")).toBe("2026-27");
    expect(app.router.state.historyAction).toBe("REPLACE");
    expect(stub.queries().at(-1)).toEqual({
      board: "points",
      period: "season",
      key: "2026-27",
      scope: "global",
    });
  });

  it("Scope: writes ?scope=following, replacing the entry, and reads the following board", async () => {
    const user = userEvent.setup();
    const { app, stub } = await openOn(PATH, "member", NOVEMBER_GLOBAL);

    await user.click(
      within(tablist("Scope")).getByRole("tab", { name: "Following" }),
    );
    await table(NOVEMBER_FOLLOWING);

    expect(params(app).get("scope")).toBe("following");
    expect(app.router.state.historyAction).toBe("REPLACE");
    expect(selectedTab("Scope")).toBe("Following");
    expect(stub.queries().at(-1)).toEqual({
      board: "points",
      period: "month",
      key: "2026-11",
      scope: "following",
    });
  });
});

// --- The table ----------------------------------------------------------------

describe("the table", () => {
  it("keeps the table contract: caption, scoped headers, its own named scroll region", async () => {
    await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(tableProblems(main())).toEqual([]);
  });

  it("heads Points with Rank, Player, Points, W–L and Accuracy", async () => {
    const { table: board } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(columnHeaders(board)).toEqual(POINTS_HEADERS);
  });

  it("heads Beat the model with Rank, Player, Net, W–L and Accuracy", async () => {
    const { table: board } = await openOn(
      `${PATH}?board=beat_model`,
      "anonymous",
      BEAT_GLOBAL,
    );

    expect(columnHeaders(board)).toEqual(BEAT_HEADERS);
  });

  it("writes each row: rank, player, points, W–L with an en dash, whole-percent accuracy", async () => {
    const { table: board } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(visibleRows(bodyRows(board))).toEqual(NOVEMBER_ROWS);
  });

  it("makes the player cell the row header, a link to /profile/<id> named by the username", async () => {
    const { table: board } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    const links = bodyRows(board).map((row) => {
      const link = within(rowHeader(row)).getByRole("link");
      return [link.textContent?.trim(), link.getAttribute("href")];
    });
    expect(links).toEqual([
      ["courtvision", "/profile/31"],
      ["benchmob", "/profile/44"],
      ["zonepress", "/profile/52"],
      ["raptorsfan", "/profile/7"],
      ["fastbreak", "/profile/68"],
    ]);
    expect(
      within(rowHeader(bodyRows(board)[0])).getByRole("link", {
        name: "courtvision",
      }),
    ).toBeInTheDocument();
  });

  it("shows an em dash for a null accuracy", async () => {
    const { table: board } = await openOn(
      `${PATH}?scope=following`,
      "member",
      NOVEMBER_FOLLOWING,
    );

    const entries = board.tBodies[board.tBodies.length - 1];
    expect(visibleRows([...entries.rows]).at(-1)).toEqual([
      "3",
      "newfan",
      "0",
      "0–0",
      "—",
    ]);
  });

  it('reads a shared rank "T-2" (aria-hidden) with hidden "Tied for 2nd", and an unshared one as the number', async () => {
    const { table: board } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);
    const [first, second, third, fourth] = bodyRows(board);

    expectTied(second.cells[0], "T-2", "Tied for 2nd");
    expectTied(third.cells[0], "T-2", "Tied for 2nd");
    expect(visibleText(first.cells[0])).toBe("1");
    expect(spokenText(first.cells[0])).toBe("1");
    expect(spokenText(fourth.cells[0])).toBe("4");
    expect(elementsWithText(first.cells[0], /Tied/)).toEqual([]);
  });

  it("writes Net on Beat the model as won − lost: +3, 0 and −2 (U+2212), never the points", async () => {
    const { table: board } = await openOn(
      `${PATH}?board=beat_model`,
      "anonymous",
      BEAT_GLOBAL,
    );

    expect(visibleRows(bodyRows(board))).toEqual([
      ["T-1", "zonepress", "+3", "9–6", "60%"],
      ["T-1", "courtvision", "+3", "8–5", "62%"],
      ["3", "benchmob", "0", "5–5", "50%"],
      ["4", "fastbreak", "−2", "7–9", "44%"],
    ]);
    expectTied(bodyRows(board)[0].cells[0], "T-1", "Tied for 1st");
  });
});

// --- The minimum --------------------------------------------------------------

describe("the minimum line", () => {
  it.each([
    [PATH, NOVEMBER_GLOBAL, MINIMUM_MONTH],
    [`${PATH}?period=2026-27`, SEASON_GLOBAL, MINIMUM_SEASON],
    [`${PATH}?board=beat_model`, BEAT_GLOBAL, MINIMUM_BEAT],
  ])("states the response's minimum at %s", async (path, caption, line) => {
    const { table: board } = await openOn(path, "anonymous", caption);

    const minimum = elementWithText(main(), line);
    expect(follows(minimum, board)).toBe(true);
  });

  it('reads "No minimum on Following." on a following board', async () => {
    const { table: board } = await openOn(
      `${PATH}?scope=following`,
      "member",
      NOVEMBER_FOLLOWING,
    );

    expect(follows(elementWithText(main(), NO_MINIMUM), board)).toBe(true);
    expect(elementsWithText(main(), /Global rankings list/)).toEqual([]);
  });
});

// --- The viewer's row ---------------------------------------------------------

describe("the viewer's pinned row", () => {
  it('pins the viewer\'s row in the first tbody, with the hidden "(you)"', async () => {
    const { table: board } = await openOn(PATH, "member", NOVEMBER_GLOBAL);

    expect(board.tBodies).toHaveLength(2);
    const pinned = [...board.tBodies[0].rows];
    expect(pinned).toHaveLength(1);
    expect(visibleRows(pinned)).toEqual([
      ["4", VIEWER_NAME, "163", "30–23", "57%"],
    ]);
    const header = rowHeader(pinned[0]);
    expect(visibleText(header)).toBe(VIEWER_NAME);
    expectHidden(header, "(you)");
    expect(visibleRows([...board.tBodies[1].rows])).toEqual(NOVEMBER_ROWS);
  });

  it("marks the viewer's loaded row aria-current, with the current-row look", async () => {
    const { table: board } = await openOn(PATH, "member", NOVEMBER_GLOBAL);

    const entries = [...board.tBodies[1].rows];
    const current = entries.filter(
      (row) => row.getAttribute("aria-current") === "true",
    );
    expect(current).toEqual([entries[3]]);
    expect(current[0]).toHaveClass(styles.current);
    expect(entries[0]).not.toHaveClass(styles.current);
    expect(board.querySelectorAll('[aria-current="true"]')).toHaveLength(1);
  });

  it("marks no loaded row when the viewer is not among them", async () => {
    const { table: board } = await openOn(
      `${PATH}?period=2026-27`,
      "member",
      SEASON_GLOBAL,
    );

    expect(board.querySelectorAll('[aria-current="true"]')).toHaveLength(0);
  });

  it('reads an unranked viewer as "—" with hidden "Not ranked", and "23 more picks to qualify"', async () => {
    const { table: board } = await openOn(
      `${PATH}?period=2026-27`,
      "member",
      SEASON_GLOBAL,
    );

    const [pinned] = board.tBodies[0].rows;
    expect(visibleRows([pinned])).toEqual([
      ["—", `${VIEWER_NAME} 23 more picks to qualify`, "163", "30–23", "57%"],
    ]);
    expectHidden(pinned.cells[0], "Not ranked");
    const note = elementWithText(rowHeader(pinned), "23 more picks to qualify");
    expect(carries(note, styles.note, rowHeader(pinned))).toBe(true);
  });

  it('writes "1 more pick to qualify" at one', async () => {
    const board1 = {
      ...POINTS_MONTH_GLOBAL,
      me: testMe({ rank: null, picks_to_qualify: 1 }),
    };
    const { table: board } = await openOn(
      PATH,
      "member",
      NOVEMBER_GLOBAL,
      always(board1),
    );

    expect(visibleText(rowHeader(board.tBodies[0].rows[0]))).toBe(
      `${VIEWER_NAME} 1 more pick to qualify`,
    );
  });

  it("shows no qualifying line when nothing is left to qualify", async () => {
    const board0 = {
      ...POINTS_MONTH_GLOBAL,
      me: testMe({ rank: null, picks_to_qualify: 0 }),
    };
    const { table: board } = await openOn(
      PATH,
      "member",
      NOVEMBER_GLOBAL,
      always(board0),
    );

    expect(visibleText(rowHeader(board.tBodies[0].rows[0]))).toBe(VIEWER_NAME);
  });

  it("writes the pinned row's Net on Beat the model", async () => {
    const { table: board } = await openOn(
      `${PATH}?board=beat_model`,
      "member",
      BEAT_GLOBAL,
    );

    expect(visibleRows([board.tBodies[0].rows[0]])).toEqual([
      ["—", `${VIEWER_NAME} 5 more picks to qualify`, "+2", "4–2", "67%"],
    ]);
  });

  it("asks an unverified viewer to verify, linking to /settings, in place of the picks line", async () => {
    const unverified = {
      ...POINTS_MONTH_GLOBAL,
      me: testMe({
        rank: null,
        picks_to_qualify: 4,
        needs_verified_email: true,
      }),
    };
    const { table: board } = await openOn(
      PATH,
      "member",
      NOVEMBER_GLOBAL,
      always(unverified),
    );

    const header = rowHeader(board.tBodies[0].rows[0]);
    expect(visibleText(header)).toBe(`${VIEWER_NAME} ${VERIFY}`);
    const verify = elementWithText(header, VERIFY);
    expect(carries(verify, styles.note, header)).toBe(true);
    expect(
      within(header)
        .getAllByRole("link")
        .some((link) => link.getAttribute("href") === "/settings"),
    ).toBe(true);
    expect(elementsWithText(main(), /more picks? to qualify/)).toEqual([]);
  });

  it("never asks for a verified email on a following board", async () => {
    const following = {
      ...POINTS_MONTH_FOLLOWING,
      me: testMe({ rank: 2, needs_verified_email: true }),
    };
    const { table: board } = await openOn(
      `${PATH}?scope=following`,
      "member",
      NOVEMBER_FOLLOWING,
      always(following),
    );

    expect(elementsWithText(main(), VERIFY)).toEqual([]);
    expect(visibleText(rowHeader(board.tBodies[0].rows[0]))).toBe(VIEWER_NAME);
  });

  it("pins no row for a guest, who sees the board and the minimum line", async () => {
    const { table: board } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(visibleRows(bodyRows(board))).toEqual(NOVEMBER_ROWS);
    expect(elementsWithText(main(), "(you)")).toEqual([]);
    expect(elementsWithText(main(), MINIMUM_MONTH)).toHaveLength(1);
  });
});

// --- Our prediction's row -----------------------------------------------------

describe("the ghost row (our prediction)", () => {
  function withModel(points: number, next: string | null): PredictionBoardOut {
    return {
      ...POINTS_MONTH_GLOBAL,
      model_row: testModelRow({ points }),
      next_before_rank: next,
    };
  }

  function ghostOf(points: number): string[] {
    return [...GHOST.slice(0, 2), String(points), ...GHOST.slice(3)];
  }

  it("sits before the first entry with fewer points", async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      always(withModel(175, null)),
    );

    expect(visibleRows(bodyRows(board))).toEqual([
      ...NOVEMBER_ROWS.slice(0, 3),
      GHOST,
      ...NOVEMBER_ROWS.slice(3),
    ]);
  });

  it("sits after the entries it ties on points", async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      always(withModel(187, null)),
    );

    expect(visibleRows(bodyRows(board))).toEqual([
      ...NOVEMBER_ROWS.slice(0, 3),
      ghostOf(187),
      ...NOVEMBER_ROWS.slice(3),
    ]);
  });

  it("sits first above every entry", async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      always(withModel(230, null)),
    );

    expect(visibleRows(bodyRows(board))).toEqual([
      ghostOf(230),
      ...NOVEMBER_ROWS,
    ]);
  });

  it("sits last below every entry on the last page", async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      always(withModel(120, null)),
    );

    expect(visibleRows(bodyRows(board))).toEqual([
      ...NOVEMBER_ROWS,
      ghostOf(120),
    ]);
  });

  it("is absent below every entry while more pages remain", async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      always(withModel(120, NEXT_CURSOR)),
    );

    expect(visibleRows(bodyRows(board))).toEqual(NOVEMBER_ROWS);
    expect(elementsWithText(main(), "Our prediction")).toEqual([]);
  });

  it('is a row headed "Our prediction", not a link, ranked "—" with hidden "Not ranked", styled apart', async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      always(withModel(175, null)),
    );

    const ghost = bodyRows(board)[3];
    const header = rowHeader(ghost);
    expect(within(ghost).queryAllByRole("link")).toEqual([]);
    expect(elementWithText(header, "Our prediction")).toBeInTheDocument();
    const note = elementWithText(header, "if it picked every game");
    expect(carries(note, styles.note, header)).toBe(true);
    expect(visibleText(ghost.cells[0])).toBe("—");
    expectHidden(ghost.cells[0], "Not ranked");
    expect(ghost).toHaveClass(styles.ghost);
    expect(bodyRows(board)[2]).not.toHaveClass(styles.ghost);
  });

  it("never shows on Beat the model", async () => {
    const { table: board } = await openOn(
      `${PATH}?board=beat_model`,
      "anonymous",
      BEAT_GLOBAL,
    );

    expect(BEAT_MODEL_GLOBAL.model_row).not.toBeNull();
    expect(bodyRows(board)).toHaveLength(4);
    expect(elementsWithText(main(), "Our prediction")).toEqual([]);
  });

  it("shows nothing while model_row is null", async () => {
    await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(elementsWithText(main(), "Our prediction")).toEqual([]);
  });
});

// --- Empty, guest, loading, failure -------------------------------------------

describe("empty boards", () => {
  it("reads the global empty state", async () => {
    render(PATH, "anonymous", always(EMPTY_GLOBAL));

    expect(
      await screen.findByText(EMPTY_GLOBAL_TEXT, undefined, {
        timeout: 5000,
      }),
    ).toBeInTheDocument();
    expect(elementsWithText(main(), EMPTY_FOLLOWING_TEXT)).toEqual([]);
  });

  it("reads the following empty state", async () => {
    render(`${PATH}?scope=following`, "member", always(EMPTY_FOLLOWING));

    expect(
      await screen.findByText(EMPTY_FOLLOWING_TEXT, undefined, {
        timeout: 5000,
      }),
    ).toBeInTheDocument();
    expect(elementsWithText(main(), EMPTY_GLOBAL_TEXT)).toEqual([]);
  });
});

describe("a guest on Following", () => {
  function signInLink(): HTMLElement | undefined {
    return within(main())
      .queryAllByRole("link")
      .find((link) => link.getAttribute("href") === "/sign-in");
  }

  it('reads "Sign in to see your friends", links to /sign-in, and requests nothing', async () => {
    const { app, stub } = render(`${PATH}?scope=following`, "anonymous");

    expect(
      await screen.findByText(GUEST_FOLLOWING, undefined, {
        timeout: 5000,
      }),
    ).toBeInTheDocument();
    expect(signInLink()).toBeDefined();
    await settled(app, stub, 0);

    expect(stub.requests).toHaveLength(0);
  });

  it("never requests the following board after switching to it", async () => {
    const user = userEvent.setup();
    const { app, stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    await user.click(
      within(tablist("Scope")).getByRole("tab", { name: "Following" }),
    );
    expect(await screen.findByText(GUEST_FOLLOWING)).toBeInTheDocument();
    await settled(app, stub, 1);

    expect(params(app).get("scope")).toBe("following");
    expect(
      stub.queries().filter((query) => query.scope === "following"),
    ).toEqual([]);
    expect(signInLink()).toBeDefined();
  });
});

describe("loading and failure", () => {
  it('shows the StatusLine "Loading rankings…" in the table\'s place while the read is pending', async () => {
    const stub = leaderboardIs();
    const release = stub.hold();
    renderAppAt(PATH, "anonymous", [predictionsOn().handler, stub.handler]);

    const loading = await screen.findByText(LOADING, undefined, {
      timeout: 5000,
    });
    expect(loading.closest('[role="status"]')).not.toBeNull();
    await waitFor(() => expect(stub.requests).toHaveLength(1));
    expect(within(main()).queryByRole("table")).toBeNull();

    release();
    await table(NOVEMBER_GLOBAL);
    expect(within(main()).queryByText(LOADING)).toBeNull();
  });

  it("shows the alert on a 500, and Retry reads the board again", async () => {
    const user = userEvent.setup();
    const stub = leaderboardIs();
    stub.refuse(500);
    const app = renderAppAt(PATH, "anonymous", [
      predictionsOn().handler,
      stub.handler,
    ]);

    const alert = await screen.findByRole("alert", undefined, {
      timeout: 5000,
    });
    expect(collapse(alert.textContent ?? "")).toBe(FAILED);
    await settled(app, stub, 1);
    expect(within(main()).queryByRole("table")).toBeNull();

    stub.recover();
    await user.click(within(main()).getByRole("button", { name: "Retry" }));

    await table(NOVEMBER_GLOBAL);
    expect(stub.queries()).toEqual([
      { board: "points", period: "month", key: "2026-11", scope: "global" },
      { board: "points", period: "month", key: "2026-11", scope: "global" },
    ]);
    expect(within(main()).queryByRole("alert")).toBeNull();
  });
});

// --- Load more ----------------------------------------------------------------

describe("Load more", () => {
  const paged: LeaderboardAnswer = ({ query }) =>
    query.has("before_rank") ? POINTS_MONTH_PAGE_2 : POINTS_MONTH_PAGE_1;

  it("is a full-width secondary button after the table while next_before_rank is not null", async () => {
    const { table: board } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      paged,
    );

    const more = within(main()).getByRole("button", { name: "Load more" });
    expect(more).toHaveClass(buttonStyles.button);
    expect(more).toHaveClass(buttonStyles.secondary);
    expect(more).toHaveClass(styles.loadMore);
    expect(follows(board, more)).toBe(true);
  });

  it("is absent on the last page", async () => {
    await openOn(PATH, "anonymous", NOVEMBER_GLOBAL);

    expect(
      within(main()).queryByRole("button", { name: "Load more" }),
    ).toBeNull();
  });

  it("requests the same board with before_rank = next_before_rank, and appends the rows", async () => {
    const user = userEvent.setup();
    const { stub } = await openOn(PATH, "anonymous", NOVEMBER_GLOBAL, paged);

    await user.click(within(main()).getByRole("button", { name: "Load more" }));
    await waitFor(() =>
      expect(bodyRows(screen.getByRole("table"))).toHaveLength(7),
    );

    expect(stub.queries()).toEqual([
      { board: "points", period: "month", key: "2026-11", scope: "global" },
      {
        board: "points",
        period: "month",
        key: "2026-11",
        scope: "global",
        before_rank: NEXT_CURSOR,
      },
    ]);
    expect(stub.requests[1].query.toString()).toContain(
      `before_rank=${NEXT_CURSOR}`,
    );
    const board = screen.getByRole("table") as HTMLTableElement;
    expect(visibleRows(bodyRows(board))).toEqual([
      ...NOVEMBER_ROWS.slice(0, 4),
      ["T-5", "fastbreak", "151", "27–26", "51%"],
      ["T-5", "pickandroll", "151", "26–27", "49%"],
      ["7", "outletpass", "140", "25–28", "47%"],
    ]);
    expectTied(bodyRows(board)[4].cells[0], "T-5", "Tied for 5th");
    expect(
      within(main()).queryByRole("button", { name: "Load more" }),
    ).toBeNull();
  });

  it("places the ghost row last once the last page has loaded", async () => {
    const user = userEvent.setup();
    const model = testModelRow({ points: 120 });
    const answer: LeaderboardAnswer = ({ query }) => ({
      ...(query.has("before_rank") ? POINTS_MONTH_PAGE_2 : POINTS_MONTH_PAGE_1),
      model_row: model,
    });
    const { table: first } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      answer,
    );
    expect(elementsWithText(first, "Our prediction")).toEqual([]);

    await user.click(within(main()).getByRole("button", { name: "Load more" }));
    await waitFor(() =>
      expect(bodyRows(screen.getByRole("table"))).toHaveLength(8),
    );

    const rows = visibleRows(
      bodyRows(screen.getByRole("table") as HTMLTableElement),
    );
    expect(rows.at(-1)).toEqual([
      "—",
      "Our prediction if it picked every game",
      "120",
      "34–19",
      "64%",
    ]);
    expect(rows.at(-2)?.[1]).toBe("outletpass");
  });

  it("shows the failure alert when the cursor is refused (422 bad_cursor)", async () => {
    const user = userEvent.setup();
    const { stub } = await openOn(
      PATH,
      "anonymous",
      NOVEMBER_GLOBAL,
      ({ query }) =>
        query.has("before_rank") ? BAD_CURSOR : POINTS_MONTH_PAGE_1,
    );

    await user.click(within(main()).getByRole("button", { name: "Load more" }));

    const alert = await within(main()).findByRole("alert");
    expect(collapse(alert.textContent ?? "")).toBe(FAILED);
    expect(stub.queries()[1]?.before_rank).toBe(NEXT_CURSOR);
  });
});

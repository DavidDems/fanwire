/**
 * FRONTEND-068: the home rail's "Your picks this week" card (ADR 0040 item
 * 17), `features/predictions/PicksThisWeek.tsx`, through the real route table
 * at 1280 px, where `HomeView` mounts the rail (its order there is
 * `routes/home-rail-picks.test.tsx`'s).
 *
 * - **The card** is a `section` named by its `h2` "Your picks this week",
 *   inside the rail's `<aside>`. It mounts only for an active account, read
 *   from the shell's `ShellAccountStatus` context (`routes/AppLayout.tsx`),
 *   and only while predictions are available (`usePredictionsAvailable`,
 *   `available.ts`, as `YourPicks` does): the Director's decision, so a
 *   flag-off home page shows not even a skeleton. A guest and a deactivated
 *   account make neither of its reads.
 * - **The week**: `GET /predictions/games?season=<the ET season of
 *   today>&date_from=<today ET>&date_to=<the coming Sunday ET>`, exactly those
 *   three keys. "This week" ends on Sunday, so on a Sunday it is today alone.
 *   One season per read: a week crossing 1 August reads today's season. The
 *   days come from `periods.ts`, never `features/schedule/days.ts`; fixed
 *   Saturday, Sunday and Monday clocks pin them, and a late-Monday clock in a
 *   zone east of Greenwich pins the Eastern day.
 * - **The count**: the games whose `my_pick` is set and whose `state` is
 *   "open": "3 open picks this week", "1 open pick this week", or "No open
 *   picks this week." with a link "Pick a game" to `/schedule`.
 * - **The month rank**: `GET /predictions/leaderboards?board=points&period=
 *   month&key=<ET month>&scope=global`, exactly those four keys. "12th this
 *   month" (`ordinal()`, `rank.ts`), "Tied for 12th this month" when another
 *   loaded entry shares the rank, "5 more picks to qualify this month" when
 *   `me.rank` is null and `me.picks_to_qualify` is 5, "Verify your email to
 *   appear on the leaderboard" when `me.needs_verified_email` is true.
 * - **Two links** end it: "Rankings" to `/rankings` and "All your picks" to
 *   `/profile/<own id>#picks`.
 * - **States.** Either read answering 404 (predictions off) renders nothing
 *   at all. Loading holds the card's height with `Skeleton` lines. A failure
 *   is an `InlineAlert` "We could not load your picks just now." and a Retry
 *   button.
 *
 * Reads are signed (`setTokenProvider`): the leaderboard stub answers
 * `me: null` to an unsigned request, as the route does for a guest.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setTokenProvider } from "../../api/client";
import skeletonStyles from "../../components/ui/Skeleton.module.css";
import { deactivatedShown } from "../../test/account";
import {
  OWN_USER_ID,
  renderAppAt,
  type AppRender,
  type Visitor,
} from "../../test/app-route";
import { TEST_ID_TOKEN } from "../../test/auth";
import { recentGamesAre } from "../../test/games";
import { NOV_28_NOON, clockAt, processZone } from "../../test/my-picks";
import {
  elementsWithText,
  predictionsOn,
  predictionsSettled,
  predictionsStub,
  testPick,
  testPredictionGame,
  type PredictionGameOut,
  type PredictionsStub,
} from "../../test/predictions";
import {
  boardUser,
  leaderboardIs,
  testEntry,
  testMe,
  VIEWER,
  type LeaderboardStub,
  type PredictionBoardOut,
} from "../../test/rankings";
import { stubViewport, type ViewportStub } from "../../test/search";

const CARD = "Your picks this week";
const FAILURE = "We could not load your picks just now.";

/** Noon EST on Sunday 29 and Monday 30 November 2026. */
const NOV_29_NOON = "2026-11-29T17:00:00Z";
const NOV_30_NOON = "2026-11-30T17:00:00Z";
/** 11:30 PM EST on Monday 30 November: already 1 December in UTC and Berlin. */
const NOV_30_LATE = "2026-12-01T04:30:00Z";
/** Noon EDT on Saturday 31 July 2027: the week ends on Sunday 1 August. */
const JUL_31_NOON = "2027-07-31T16:00:00Z";

/** The whole app renders, and the card is a lazy chunk: more than the default 5 s. */
const WHOLE_APP_TIMEOUT = 20_000;

let viewport: ViewportStub | null = null;
let restoreZone: () => void = () => {};

beforeEach(() => {
  viewport = stubViewport(1280);
  setTokenProvider(() => TEST_ID_TOKEN);
});

afterEach(() => {
  viewport?.restore();
  viewport = null;
  setTokenProvider(() => null);
  vi.useRealTimers();
  restoreZone();
  restoreZone = () => {};
});

// --- Fixtures -----------------------------------------------------------------

let nextId = 22600900;

/** A game of the week: `state`, and the viewer's pick on it or none. */
function weekGame(
  state: PredictionGameOut["state"],
  picked: boolean,
): PredictionGameOut {
  nextId += 1;
  return testPredictionGame({
    nba_game_id: nextId,
    lock_at: "2026-11-29T00:30:00Z",
    state,
    my_pick: picked
      ? testPick({
          id: nextId - 22600000,
          nba_game_id: nextId,
          side: "away",
          picked_team_id: 2,
          status: state === "settled" ? "won" : "open",
        })
      : null,
  });
}

/**
 * Three open games picked, and the games that do not count: an open game not
 * picked, a locked game picked, a settled pick and a void game picked.
 */
function threeOpen(): PredictionGameOut[] {
  return [
    weekGame("open", true),
    weekGame("open", false),
    weekGame("locked", true),
    weekGame("open", true),
    weekGame("settled", true),
    weekGame("void", true),
    weekGame("open", true),
  ];
}

/** `GET /predictions/games`: `games` whatever the query, recorded. */
function weekIs(games: PredictionGameOut[] = threeOpen()): PredictionsStub {
  return predictionsStub("get", "*/predictions/games", () =>
    HttpResponse.json({ games }),
  );
}

/** A month board: the viewer at `rank`, alone or beside another at it. */
function boardAt(rank: number, tied: boolean): PredictionBoardOut {
  const figures = { points: 120, won: 20, lost: 14, accuracy: 0.5882 };
  return {
    entries: [
      ...(rank > 1
        ? [testEntry(rank - 1, boardUser(31, "courtvision"), figures)]
        : []),
      ...(tied ? [testEntry(rank, boardUser(44, "benchmob"), figures)] : []),
      testEntry(rank, VIEWER, figures),
      testEntry(rank + (tied ? 2 : 1), boardUser(68, "fastbreak"), figures),
    ],
    me: testMe({ rank }),
    minimum: 17,
    model_row: null,
    next_before_rank: null,
  };
}

function boardWithMe(me: Parameters<typeof testMe>[0]): PredictionBoardOut {
  return {
    entries: [
      testEntry(1, boardUser(31, "courtvision"), {
        points: 214,
        won: 38,
        lost: 21,
        accuracy: 0.6441,
      }),
    ],
    me: testMe(me),
    minimum: 17,
    model_row: null,
    next_before_rank: null,
  };
}

// --- Rendering -----------------------------------------------------------------

interface Home {
  app: AppRender;
  week: PredictionsStub;
  board: LeaderboardStub;
}

function openHome(
  options: {
    as?: Visitor;
    week?: PredictionsStub;
    board?: LeaderboardStub;
    available?: boolean;
  } = {},
): Home {
  const week = options.week ?? weekIs();
  const board = options.board ?? leaderboardIs(boardAt(12, false));
  const app = renderAppAt("/", options.as ?? "member", [
    recentGamesAre([]),
    ...(options.available === false ? [] : [predictionsOn().handler]),
    week.handler,
    board.handler,
  ]);
  return { app, week, board };
}

function rail(): Promise<HTMLElement> {
  return screen.findByRole("complementary", {}, { timeout: 5000 });
}

async function card(): Promise<HTMLElement> {
  return within(await rail()).findByRole(
    "region",
    { name: CARD },
    { timeout: 5000 },
  );
}

/** The card once both reads have answered: its count line is there. */
async function readyCard(): Promise<HTMLElement> {
  const found = await card();
  await waitFor(() =>
    expect(found.textContent ?? "").toMatch(/open picks? this week/),
  );
  return found;
}

function queryOf(request: { query: URLSearchParams }): Record<string, string> {
  return Object.fromEntries(request.query.entries());
}

/** One element of `root` saying exactly `text`. */
function expectLine(root: HTMLElement, text: string): void {
  expect(
    elementsWithText(root, text),
    `one element reads "${text}"`,
  ).toHaveLength(1);
}

/** The feed and the rail are on screen and every query has settled. */
async function homeSettled(app: AppRender): Promise<void> {
  await screen.findByRole("heading", { level: 1, name: "Feed" });
  await rail();
  await predictionsSettled(app.queryClient, () => 1);
}

// --- The card -------------------------------------------------------------------

describe("the card", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("is a section in the rail named by its h2 Your picks this week", async () => {
    clockAt(NOV_28_NOON);
    openHome();

    const found = await card();
    expect(found.tagName).toBe("SECTION");
    expect(
      within(found).getByRole("heading", { level: 2, name: CARD }),
    ).toBeInTheDocument();
  });

  it("ends with Rankings and All your picks", async () => {
    clockAt(NOV_28_NOON);
    openHome();

    const found = await readyCard();
    expect(
      within(found).getByRole("link", { name: "Rankings" }),
    ).toHaveAttribute("href", "/rankings");
    expect(
      within(found).getByRole("link", { name: "All your picks" }),
    ).toHaveAttribute("href", `/profile/${OWN_USER_ID}#picks`);
    const links = within(found).getAllByRole("link");
    expect(links.slice(-2).map((link) => link.textContent)).toEqual([
      "Rankings",
      "All your picks",
    ]);
  });
});

// --- The week -------------------------------------------------------------------

describe("the week's read", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it.each<[string, string, Record<string, string>]>([
    [
      "Saturday reads to Sunday",
      NOV_28_NOON,
      { season: "2026-27", date_from: "2026-11-28", date_to: "2026-11-29" },
    ],
    [
      "Sunday reads Sunday alone",
      NOV_29_NOON,
      { season: "2026-27", date_from: "2026-11-29", date_to: "2026-11-29" },
    ],
    [
      "Monday reads to the coming Sunday",
      NOV_30_NOON,
      { season: "2026-27", date_from: "2026-11-30", date_to: "2026-12-06" },
    ],
    [
      "a week that crosses 1 August reads today's season",
      JUL_31_NOON,
      { season: "2026-27", date_from: "2027-07-31", date_to: "2027-08-01" },
    ],
  ])("%s", async (_name, now, query) => {
    clockAt(now);
    const { week } = openHome();

    await readyCard();
    expect(week.requests.map(queryOf)).toEqual([query]);
    expect(week.requests[0].authorization).toBe(`Bearer ${TEST_ID_TOKEN}`);
  });

  it("takes the Eastern day, not the viewer's zone's", async () => {
    restoreZone = processZone("Europe/Berlin");
    clockAt(NOV_30_LATE);
    const { week, board } = openHome();

    await readyCard();
    expect(week.requests.map(queryOf)).toEqual([
      { season: "2026-27", date_from: "2026-11-30", date_to: "2026-12-06" },
    ]);
    expect(board.queries()).toEqual([
      { board: "points", period: "month", key: "2026-11", scope: "global" },
    ]);
  });
});

describe("the count", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("counts the open games picked: 3 open picks this week", async () => {
    clockAt(NOV_28_NOON);
    openHome();

    const found = await readyCard();
    expectLine(found, "3 open picks this week");
    expect(
      within(found).queryByRole("link", { name: "Pick a game" }),
    ).toBeNull();
  });

  it("is singular for one: 1 open pick this week", async () => {
    clockAt(NOV_28_NOON);
    openHome({
      week: weekIs([weekGame("open", true), weekGame("locked", true)]),
    });

    expectLine(await readyCard(), "1 open pick this week");
  });

  it("with none says so and links to the Schedule", async () => {
    clockAt(NOV_28_NOON);
    openHome({
      week: weekIs([
        weekGame("open", false),
        weekGame("locked", true),
        weekGame("settled", true),
      ]),
    });

    const found = await readyCard();
    expect(found.textContent ?? "").toContain("No open picks this week.");
    expect(found.textContent ?? "").not.toMatch(/\d open picks? this week/);
    expect(
      within(found).getByRole("link", { name: "Pick a game" }),
    ).toHaveAttribute("href", "/schedule");
  });

  it("with no games at all says there are none", async () => {
    clockAt(NOV_28_NOON);
    openHome({ week: weekIs([]) });

    const found = await readyCard();
    expect(found.textContent ?? "").toContain("No open picks this week.");
  });
});

// --- The month rank --------------------------------------------------------------

describe("the month rank", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("reads the month's global points board, exactly", async () => {
    clockAt(NOV_28_NOON);
    const { board } = openHome();

    await readyCard();
    expect(board.queries()).toEqual([
      { board: "points", period: "month", key: "2026-11", scope: "global" },
    ]);
    expect(board.requests[0].authorization).toBe(`Bearer ${TEST_ID_TOKEN}`);
  });

  it("reads the new month's key once the Eastern month turns", async () => {
    clockAt("2026-12-01T17:00:00Z");
    const { board } = openHome();

    await readyCard();
    expect(board.queries()[0].key).toBe("2026-12");
  });

  it("shows the viewer's rank as an ordinal: 12th this month", async () => {
    clockAt(NOV_28_NOON);
    openHome({ board: leaderboardIs(boardAt(12, false)) });

    const found = await readyCard();
    await waitFor(() => expectLine(found, "12th this month"));
    expect(found.textContent ?? "").not.toContain("Tied");
  });

  it.each([
    [1, "1st this month"],
    [2, "2nd this month"],
    [23, "23rd this month"],
  ])("rank %i reads %s", async (rank, text) => {
    clockAt(NOV_28_NOON);
    openHome({ board: leaderboardIs(boardAt(rank, false)) });

    const found = await readyCard();
    await waitFor(() => expectLine(found, text));
  });

  it("says Tied for 12th this month when another loaded entry shares it", async () => {
    clockAt(NOV_28_NOON);
    openHome({ board: leaderboardIs(boardAt(12, true)) });

    const found = await readyCard();
    await waitFor(() => expectLine(found, "Tied for 12th this month"));
  });

  it("counts the picks still to qualify when unranked", async () => {
    clockAt(NOV_28_NOON);
    openHome({
      board: leaderboardIs(boardWithMe({ rank: null, picks_to_qualify: 5 })),
    });

    const found = await readyCard();
    await waitFor(() =>
      expectLine(found, "5 more picks to qualify this month"),
    );
  });

  it("asks for a verified email when the board needs one", async () => {
    clockAt(NOV_28_NOON);
    openHome({
      board: leaderboardIs(
        boardWithMe({
          rank: null,
          picks_to_qualify: 0,
          needs_verified_email: true,
        }),
      ),
    });

    const found = await readyCard();
    await waitFor(() =>
      expectLine(found, "Verify your email to appear on the leaderboard"),
    );
  });
});

// --- States ---------------------------------------------------------------------

describe("while loading", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("holds the card's height with Skeleton lines, and no count yet", async () => {
    clockAt(NOV_28_NOON);
    const week = weekIs();
    const release = week.hold();
    openHome({ week });

    try {
      const found = await card();
      await waitFor(() => expect(week.requests).toHaveLength(1));
      expect(
        found.querySelectorAll(`.${skeletonStyles.bar}`).length,
      ).toBeGreaterThan(0);
      expect(found.textContent ?? "").not.toMatch(/open picks? this week/);
      expect(within(found).queryByRole("alert")).toBeNull();
    } finally {
      release();
    }
    await readyCard();
  });
});

describe("a failure", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("of the week's read shows the alert and a Retry that reads again", async () => {
    clockAt(NOV_28_NOON);
    const week = weekIs();
    week.refuse(500);
    openHome({ week });

    const found = await card();
    const alert = await within(found).findByRole("alert");
    expect(alert).toHaveTextContent(FAILURE);
    week.recover();

    await userEvent.click(within(found).getByRole("button", { name: "Retry" }));

    await waitFor(() => expectLine(found, "3 open picks this week"));
    expect(within(found).queryByRole("alert")).toBeNull();
  });

  it("of the board's read shows the same alert and Retry", async () => {
    clockAt(NOV_28_NOON);
    const board = leaderboardIs(boardAt(12, false));
    board.refuse(500);
    openHome({ board });

    const found = await card();
    expect(await within(found).findByRole("alert")).toHaveTextContent(FAILURE);
    board.recover();

    await userEvent.click(within(found).getByRole("button", { name: "Retry" }));

    await waitFor(() => expectLine(found, "12th this month"));
  });
});

describe("predictions off", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("a 404 from the week's read renders nothing", async () => {
    clockAt(NOV_28_NOON);
    const week = weekIs();
    week.refuse(404, "Not Found");
    const { app } = openHome({ week });

    await homeSettled(app);
    await predictionsSettled(app.queryClient, () => week.requests.length);

    expect(screen.queryByRole("region", { name: CARD })).toBeNull();
    expect(screen.queryByText(CARD)).toBeNull();
    expect(screen.queryByText(FAILURE)).toBeNull();
  });

  it("a 404 from the board's read renders nothing", async () => {
    clockAt(NOV_28_NOON);
    const board = leaderboardIs(boardAt(12, false));
    board.refuse(404);
    const { app } = openHome({ board });

    await homeSettled(app);
    await predictionsSettled(app.queryClient, () => board.requests.length);

    expect(screen.queryByRole("region", { name: CARD })).toBeNull();
    expect(screen.queryByText(CARD)).toBeNull();
    expect(screen.queryByText(FAILURE)).toBeNull();
  });

  it("with predictions unavailable there is no card, no skeleton and no read", async () => {
    clockAt(NOV_28_NOON);
    const { app, week, board } = openHome({ available: false });

    await homeSettled(app);

    expect(screen.queryByRole("region", { name: CARD })).toBeNull();
    expect(screen.queryByText(CARD)).toBeNull();
    expect(week.requests).toEqual([]);
    expect(board.requests).toEqual([]);
  });
});

describe("who sees it", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("a guest sees no card and makes neither read", async () => {
    setTokenProvider(() => null);
    clockAt(NOV_28_NOON);
    const { app, week, board } = openHome({ as: "anonymous" });

    await screen.findByRole("link", { name: /^sign in$/i });
    await homeSettled(app);

    expect(screen.queryByRole("region", { name: CARD })).toBeNull();
    expect(week.requests).toEqual([]);
    expect(board.requests).toEqual([]);
  });

  it("a deactivated account sees no card and makes neither read", async () => {
    clockAt(NOV_28_NOON);
    const { app, week, board } = openHome({ as: "deactivated" });

    await deactivatedShown();
    await homeSettled(app);

    expect(screen.queryByRole("region", { name: CARD })).toBeNull();
    expect(week.requests).toEqual([]);
    expect(board.requests).toEqual([]);
  });
});

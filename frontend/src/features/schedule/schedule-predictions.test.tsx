/**
 * FRONTEND-062: "Our prediction" on the Schedule page, through the real route
 * table (`renderAppAt("/schedule", "anonymous")`), with the clock and the
 * viewport set as `SchedulePage.test.tsx` sets them.
 *
 * The interface this file pins:
 *
 * - **An upcoming card** (a game not final, `our_prediction` not null, both
 *   teams decided) shows, inside the card and after its time line, the
 *   visible line "Our prediction BOS 64 %" (the favourite's abbreviation and
 *   share; `NOV_7_EVENING`, Raptors at Celtics, `home_win_prob` 0.6449) in
 *   a group named "Our prediction: Boston Celtics 64 percent, Toronto
 *   Raptors 36 percent". The card is still not a link, and has no bar.
 * - **A final card** (state `settled`, `our_prediction` not null) shows "We
 *   gave NYK 55 %" inside its one link, under the teams; the link's name
 *   carries it.
 * - The figure is text with a no-break space before the sign, in an element
 *   with `Forecast.module.css`'s `figure` class.
 * - **Nothing** for a card while the day's read is pending, on a 404, on a
 *   500 (and no alert), for `our_prediction` null, for state `void`, and for
 *   a card with an undecided team even when the API sent a forecast.
 * - **Flag off**: with every predictions read answering 404, the page's text
 *   and its link names are main's, exactly (recorded below from main).
 * - **One read for the visible days** (`date_from` the first, `date_to` the
 *   last): one of 5 days at 1248 px, one of 1 day at 360 px, one per season
 *   when the days straddle two; a move reads only the days that came into
 *   view, together.
 * - No forecast copy says tip, lock, odds or bet; no margin is shown.
 */
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http, type RequestHandler } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderAppAt, type AppRender } from "../../test/app-route";
import { textOf } from "../../test/compose-modal";
import {
  FORBIDDEN_FORECAST_WORDS,
  NOV_7_EVENING_LOCK,
  NOV_7_PREDICTIONS,
  PREDICTION_NO_FORECAST,
  PREDICTION_OPEN_NO_PICK,
  PREDICTION_SETTLED_WON,
  elementWithText,
  heldPredictions,
  predictionDayStub,
  predictionsSettled,
  testOurPrediction,
  testPredictionGame,
  type HeldPredictions,
  type PredictionGameOut,
  type PredictionsStub,
} from "../../test/predictions";
import {
  NOV_7_UNDECIDED,
  SCHEDULE_NOON,
  SCHEDULE_TODAY,
  scheduleStub,
  type ScheduleStub,
} from "../../test/schedule";
import { stubViewport, type ViewportStub } from "../../test/search";
import styles from "../predictions/Forecast.module.css";

/* ------------------------------------------------------------- the setup */

const PHONE = 360;
const WIDE = 1248;

const EVENING_NAME =
  "Our prediction: Boston Celtics 64 percent, Toronto Raptors 36 percent";

/**
 * Main's `/schedule` at 1248 px on 7 November (before FRONTEND-062), its
 * text collapsed as `textOf` does, and the names of its links in order.
 */
const MAIN_TEXT =
  "Schedule‹ Previous dayNext day ›Thu 5 NovNYK Knicks 98BOS Celtics 104, winnerYesterdayPHX Suns 109TOR Raptors 117, winnerTodayNYK Knicks PHX Suns Time TBDBOS Celtics 99NYK Knicks 101, winnerTOR Raptors BOS Celtics 7:30 PM ET TBD LAL Lakers 7:30 PM ETTomorrowNo gamesMon 9 NovPHX Suns NYK Knicks 10:00 PM ET";
const MAIN_LINK_NAMES = [
  "Knicks 98Celtics 104, winner",
  "Suns 109Raptors 117, winner",
  "Celtics 99Knicks 101, winner",
];

let viewport: ViewportStub | null = null;
let held: HeldPredictions | null = null;

function at(px: number): void {
  viewport?.restore();
  viewport = stubViewport(px);
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(SCHEDULE_NOON));
});

afterEach(() => {
  held?.release();
  held = null;
  viewport?.restore();
  viewport = null;
  vi.useRealTimers();
});

function main(): HTMLElement {
  return screen.getByRole("main");
}

function cells(): HTMLElement[] {
  return within(main())
    .queryAllByRole("region")
    .filter((cell) => cell.closest("dialog") === null);
}

function headingOf(cell: HTMLElement): HTMLElement {
  return within(cell).getAllByRole("heading")[0];
}

function cell(name: string): HTMLElement {
  const found = cells().find((each) => textOf(headingOf(each)) === name);
  if (found === undefined) throw new Error(`no cell headed ${name}`);
  return found;
}

function gamesIn(name: string): HTMLElement[] {
  return within(cell(name)).queryAllByRole("listitem");
}

/** 7 November's cards, in the route's order. */
function today() {
  const [timeTbd, final, evening, undecided] = gamesIn("Today");
  return { timeTbd, final, evening, undecided };
}

function follows(first: Node, second: Node): boolean {
  return (
    (first.compareDocumentPosition(second) &
      Node.DOCUMENT_POSITION_FOLLOWING) !==
    0
  );
}

/** Wait until the schedule has rendered every visible cell's games. */
async function loaded(stub: ScheduleStub): Promise<void> {
  await waitFor(() => expect(stub.requests.length).toBeGreaterThan(0));
  await waitFor(() =>
    expect(
      cells().every(
        (each) =>
          within(each).queryAllByRole("listitem").length > 0 ||
          within(each).queryByText("No games") !== null,
      ),
    ).toBe(true),
  );
}

interface Opened {
  app: AppRender;
  schedule: ScheduleStub;
}

async function open(
  path: string,
  predictions: RequestHandler[],
): Promise<Opened> {
  const schedule = scheduleStub();
  const app = renderAppAt(path, "anonymous", [
    schedule.handler,
    ...predictions,
  ]);
  await screen.findByRole("heading", { level: 1, name: "Schedule" });
  await loaded(schedule);
  return { app, schedule };
}

/** Open the page with `stub` answering the day reads, and wait for `count` of them to settle. */
async function openWith(
  path: string,
  stub: PredictionsStub,
  count = 1,
): Promise<Opened> {
  const opened = await open(path, [stub.handler]);
  await predictionsSettled(
    opened.app.queryClient,
    () => stub.requests.length,
    count,
  );
  return opened;
}

/** What each read asked for, in order: its season, first day and last day. */
function rangesRead(stub: PredictionsStub): (string | null)[][] {
  return stub.requests.map(({ query }) => [
    query.get("season"),
    query.get("date_from"),
    query.get("date_to"),
  ]);
}

/** No forecast line of either kind anywhere under `root`. */
function expectNoForecast(root: HTMLElement): void {
  expect(textOf(root)).not.toMatch(/Our prediction|We gave/);
  expect(within(root).queryAllByRole("group")).toEqual([]);
}

/** 7 November's games with `change` applied to the game `id`. */
function nov7With(
  id: number,
  change: Partial<PredictionGameOut>,
  games: PredictionGameOut[] = NOV_7_PREDICTIONS,
): PredictionGameOut[] {
  return games.map((game) =>
    game.nba_game_id === id ? { ...game, ...change } : game,
  );
}

/* ------------------------------------------------------ an upcoming game */

describe("an upcoming game's card", () => {
  it("shows Our prediction BOS 64 % in a group named by the full sentence", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());

    const { evening } = today();
    const group = await within(evening).findByRole("group", {
      name: EVENING_NAME,
    });
    const line = elementWithText(evening, "Our prediction BOS 64 %");
    expect(group.contains(line)).toBe(true);
    expect(line.closest(".visually-hidden")).toBeNull();
    expect(line.closest('[aria-hidden="true"]')).not.toBeNull();
    expect(line.textContent).toContain("64 %");
    expect(elementWithText(line, "64 %")).toHaveClass(styles.figure);
  });

  it("puts the line after the time line, and the card stays a block with no link and no bar", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());

    const { evening } = today();
    await within(evening).findByRole("group", { name: EVENING_NAME });
    const time = elementWithText(evening, "7:30 PM ET");
    const line = elementWithText(evening, "Our prediction BOS 64 %");
    expect(follows(time, line)).toBe(true);
    // The forecast line holds no link; the card's only link may be the pick
    // control's "Sign in to pick" for a guest (FRONTEND-064).
    expect(line.querySelectorAll("a")).toHaveLength(0);
    for (const link of within(evening).queryAllByRole("link")) {
      expect(link).toHaveAccessibleName("Sign in to pick");
    }
    expect(evening.querySelectorAll("[style]")).toHaveLength(0);
    expect(textOf(evening)).not.toMatch(/How accurate/);
  });

  it("names the favourite when it is the away side: Our prediction NYK 80 % on the locked Knicks at Suns", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());

    const { timeTbd } = today();
    await within(timeTbd).findByRole("group", {
      name: "Our prediction: New York Knicks 80 percent, Phoenix Suns 20 percent",
    });
    expect(elementWithText(timeTbd, "Our prediction NYK 80 %")).toBeDefined();
  });

  it("shows no margin and says no tip, lock, odds or bet", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());
    await within(today().evening).findByRole("group", { name: EVENING_NAME });

    for (const group of within(main()).getAllByRole("group")) {
      expect(textOf(group)).not.toMatch(FORBIDDEN_FORECAST_WORDS);
    }
    for (const card of Object.values(today())) {
      expect(textOf(card)).not.toMatch(FORBIDDEN_FORECAST_WORDS);
      expect(textOf(card)).not.toMatch(/4\.2|1\.6|7\.9|margin/i);
    }
  });
});

/* -------------------------------------------------------- a final game */

describe("a final game's card", () => {
  it("shows We gave NYK 55 % inside its one link, under the teams", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());

    const { final } = today();
    const links = within(final).getAllByRole("link");
    expect(links).toHaveLength(1);
    const [link] = links;
    expect(
      new URL(link.getAttribute("href") ?? "", "http://x.test").pathname,
    ).toBe("/games/9107");
    const line = await waitFor(() => elementWithText(link, "We gave NYK 55 %"));
    expect(line.textContent).toContain("55 %");
    expect(elementWithText(line, "55 %")).toHaveClass(styles.figure);
    expect(follows(elementWithText(link, "Knicks"), line)).toBe(true);
    expect(follows(elementWithText(link, "101, winner"), line)).toBe(true);
  });

  it("is part of the link's name, after the teams and the score", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());

    const [link] = within(today().final).getAllByRole("link");
    await waitFor(() =>
      expect(link).toHaveAccessibleName(
        /Celtics.*99.*Knicks.*101.*We gave NYK 55\s%/,
      ),
    );
  });

  it("shows no Our prediction line and no bar", async () => {
    at(PHONE);
    await openWith("/schedule", predictionDayStub());
    await waitFor(() => expect(textOf(today().final)).toMatch(/We gave/));

    expect(textOf(today().final)).not.toMatch(/Our prediction/);
    expect(today().final.querySelectorAll("[style]")).toHaveLength(0);
  });
});

/* --------------------------------------------- renders nothing (the switch) */

describe("renders nothing", () => {
  it("while the day's read is pending, and the games are shown meanwhile", async () => {
    at(PHONE);
    held = heldPredictions();
    const pending = held;
    await open("/schedule", [pending.handler]);
    await waitFor(() => expect(pending.requests.length).toBeGreaterThan(0));

    expect(gamesIn("Today")).toHaveLength(4);
    expectNoForecast(main());
    expect(within(main()).queryAllByRole("status")).toEqual([]);
  });

  it("on a 404 (the flag off)", async () => {
    at(PHONE);
    const stub = predictionDayStub();
    stub.refuse(404, "Not Found");
    await openWith("/schedule", stub);

    expectNoForecast(main());
  });

  it("on a 500, with no alert and the day's games shown", async () => {
    at(PHONE);
    const stub = predictionDayStub();
    stub.refuse(500);
    await openWith("/schedule", stub);

    expect(gamesIn("Today")).toHaveLength(4);
    expectNoForecast(main());
    expect(within(main()).queryAllByRole("alert")).toEqual([]);
  });

  it("on a 500 for every day at 1248 px, still no alert", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    stub.refuse(500);
    await openWith("/schedule", stub);

    expectNoForecast(main());
    expect(within(main()).queryAllByRole("alert")).toEqual([]);
    expect(textOf(main())).toBe(MAIN_TEXT);
  });

  it("for a game with no forecast (our_prediction null)", async () => {
    at(PHONE);
    await openWith(
      "/schedule",
      predictionDayStub({
        [SCHEDULE_TODAY]: nov7With(PREDICTION_OPEN_NO_PICK.nba_game_id, {
          our_prediction: null,
        }),
      }),
    );
    await waitFor(() => expect(textOf(today().final)).toMatch(/We gave/));

    expectNoForecast(today().evening);
  });

  it("for 9 November's late game, which the model has no forecast for", async () => {
    at(PHONE);
    await openWith(
      "/schedule?date=2026-11-09",
      predictionDayStub({ "2026-11-09": [PREDICTION_NO_FORECAST] }),
    );

    expectNoForecast(gamesIn("Mon 9 Nov")[0]);
  });

  it("for a void game, upcoming or final", async () => {
    at(PHONE);
    const voided = nov7With(
      PREDICTION_SETTLED_WON.nba_game_id,
      { state: "void" },
      nov7With(PREDICTION_OPEN_NO_PICK.nba_game_id, { state: "void" }),
    );
    await openWith(
      "/schedule",
      predictionDayStub({ [SCHEDULE_TODAY]: voided }),
    );
    await waitFor(() => expect(textOf(today().timeTbd)).toMatch(/NYK 80/));

    expectNoForecast(today().evening);
    expectNoForecast(today().final);
  });

  it("for a card with an undecided team, even when the API sent a forecast", async () => {
    at(PHONE);
    const undecided = testPredictionGame({
      nba_game_id: NOV_7_UNDECIDED.nba_game_id,
      lock_at: NOV_7_EVENING_LOCK,
      state: "open",
      our_prediction: testOurPrediction({ home_win_prob: 0.7123 }),
    });
    await openWith(
      "/schedule",
      predictionDayStub({
        [SCHEDULE_TODAY]: [...NOV_7_PREDICTIONS, undecided],
      }),
    );
    await within(today().evening).findByRole("group", { name: EVENING_NAME });

    expectNoForecast(today().undecided);
    expect(textOf(today().undecided)).not.toMatch(/71|29/);
  });
});

/* ------------------------------------------------------------ flag off */

describe("with the flag off (every predictions read 404)", () => {
  it("the page's text and link names are main's", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    stub.refuse(404, "Not Found");
    await openWith("/schedule", stub);

    expect(textOf(main())).toBe(MAIN_TEXT);
    const links = within(main()).getAllByRole("link");
    expect(links).toHaveLength(MAIN_LINK_NAMES.length);
    links.forEach((link, index) =>
      expect(link).toHaveAccessibleName(MAIN_LINK_NAMES[index]),
    );
  });

  it("while with data the same page differs (so the comparison is not vacuous)", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    await openWith("/schedule", stub);
    await waitFor(() => expect(textOf(main())).toMatch(/We gave NYK 55 %/));

    expect(textOf(main())).not.toBe(MAIN_TEXT);
    expect(textOf(main())).toMatch(/Our prediction BOS 64 %/);
    // The pick control's guest link (FRONTEND-064) is not one of the cards' links.
    const links = within(main())
      .getAllByRole("link")
      .filter((link) => textOf(link) !== "Sign in to pick");
    expect(links).toHaveLength(MAIN_LINK_NAMES.length);
    // 5 and 6 November have no forecasts: their links read as on main.
    expect(links[0]).toHaveAccessibleName(MAIN_LINK_NAMES[0]);
    expect(links[1]).toHaveAccessibleName(MAIN_LINK_NAMES[1]);
    expect(links[2]).not.toHaveAccessibleName(MAIN_LINK_NAMES[2]);
  });
});

/* -------------------------------------------- one read for the visible days */

describe("one predictions read for the visible days", () => {
  it("1 at 1248 px, from the first day to the last", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    await openWith("/schedule", stub);

    expect(rangesRead(stub)).toEqual([["2026-27", "2026-11-05", "2026-11-09"]]);
    expect(stub.requests[0].method).toBe("GET");
    expect(stub.requests[0].path).toMatch(/\/predictions\/games$/);
  });

  it("each day's cards show that day's forecasts from the one read", async () => {
    at(WIDE);
    const stub = predictionDayStub({
      [SCHEDULE_TODAY]: NOV_7_PREDICTIONS,
      "2026-11-09": [
        {
          ...PREDICTION_NO_FORECAST,
          our_prediction: testOurPrediction({ home_win_prob: 0.6449 }),
        },
      ],
    });
    await openWith("/schedule", stub);

    expect(textOf(cell("Today"))).toMatch(/We gave NYK 55 %/);
    expect(textOf(cell("Mon 9 Nov"))).toMatch(/Our prediction/);
    expectNoForecast(cell("Yesterday"));
    expect(stub.requests).toHaveLength(1);
  });

  it("1 at 360 px, for today", async () => {
    at(PHONE);
    const stub = predictionDayStub();
    await openWith("/schedule", stub);

    expect(rangesRead(stub)).toEqual([
      ["2026-27", SCHEDULE_TODAY, SCHEDULE_TODAY],
    ]);
  });

  it("one day that keeps failing leaves the other days' forecasts, which arrive on the retry", async () => {
    at(WIDE);
    const asked: string[] = [];
    const failing = http.get("*/predictions/games", ({ request }) => {
      const query = new URL(request.url).searchParams;
      const from = query.get("date_from") ?? "";
      const to = query.get("date_to") ?? "";
      asked.push(`${from}..${to}`);
      if (from <= "2026-11-06" && "2026-11-06" <= to)
        return HttpResponse.json({ detail: "boom" }, { status: 500 });
      return HttpResponse.json({
        games: from === SCHEDULE_TODAY ? NOV_7_PREDICTIONS : [],
      });
    });
    const schedule = scheduleStub();
    // The app's client retries a failed read and the test client does not, so
    // that is set on another page, before the schedule makes its queries.
    const app = renderAppAt("/unrelated", "anonymous", [
      schedule.handler,
      failing,
    ]);
    app.queryClient.setDefaultOptions({ queries: { retry: 1, retryDelay: 5 } });
    await act(() => app.router.navigate("/schedule"));
    await screen.findByRole("heading", { level: 1, name: "Schedule" });
    await loaded(schedule);

    await waitFor(() =>
      expect(textOf(cell("Today"))).toMatch(/We gave NYK 55 %/),
    );
    await predictionsSettled(app.queryClient, () => asked.length, 6);

    expect(textOf(cell("Today"))).toMatch(/Our prediction BOS 64 %/);
    expect(gamesIn("Yesterday")).toHaveLength(1);
    expectNoForecast(cell("Yesterday"));
    expect(within(main()).queryAllByRole("alert")).toEqual([]);
    expect(asked[0]).toBe("2026-11-05..2026-11-09");
    expect(asked.slice(1).sort()).toEqual(
      ["05", "06", "07", "08", "09"].map(
        (day) => `2026-11-${day}..2026-11-${day}`,
      ),
    );
  });

  it("one per season when the days straddle 1 August", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    await openWith("/schedule?date=2026-08-01", stub, 2);

    expect(rangesRead(stub).sort()).toEqual([
      ["2025-26", "2026-07-30", "2026-07-31"],
      ["2026-27", "2026-08-01", "2026-08-03"],
    ]);
  });

  it("Next day at 360 px reads the new day once, and nothing else", async () => {
    at(PHONE);
    const stub = predictionDayStub();
    const { app } = await openWith("/schedule", stub);
    const user = userEvent.setup();

    await user.click(within(main()).getByRole("button", { name: "Next day" }));
    await waitFor(() => expect(textOf(headingOf(cells()[0]))).toBe("Tomorrow"));
    await predictionsSettled(app.queryClient, () => stub.requests.length, 2);

    expect(rangesRead(stub).slice(1)).toEqual([
      ["2026-27", "2026-11-08", "2026-11-08"],
    ]);
  });

  it("Next day at 1248 px reads only the day that came into view", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    const { app } = await openWith("/schedule", stub);
    const user = userEvent.setup();

    await user.click(within(main()).getByRole("button", { name: "Next day" }));
    await waitFor(() =>
      expect(textOf(headingOf(cells()[4]))).toBe("Tue 10 Nov"),
    );
    await predictionsSettled(app.queryClient, () => stub.requests.length, 2);

    expect(rangesRead(stub).slice(1)).toEqual([
      ["2026-27", "2026-11-10", "2026-11-10"],
    ]);
  });

  it("choosing the last day at 1248 px reads the two days that came into view, together", async () => {
    at(WIDE);
    const stub = predictionDayStub();
    const { app } = await openWith("/schedule", stub);
    const user = userEvent.setup();

    await user.click(within(main()).getByRole("button", { name: "Mon 9 Nov" }));
    await waitFor(() =>
      expect(textOf(headingOf(cells()[4]))).toBe("Wed 11 Nov"),
    );
    await predictionsSettled(app.queryClient, () => stub.requests.length, 2);

    expect(rangesRead(stub).slice(1)).toEqual([
      ["2026-27", "2026-11-10", "2026-11-11"],
    ]);
  });
});

/**
 * FRONTEND-064: the pick control in the Schedule page's cards, through the
 * real route table (`renderAppAt("/schedule", visitor)`), with the clock and
 * the viewport set as `schedule-predictions.test.tsx` sets them. The server is
 * `pickServer` (`src/test/predictions.ts`): it keeps the viewer's picks, so the
 * refetch after a write reads the write.
 *
 * The interface this file pins (ADR 0040 items 13 and 14, ADR 0048):
 *
 * - **An upcoming card, signed in and active** (`useAccount()` "active"),
 *   state `open` or `locked`: under the "Our prediction" line, a
 *   `role="radiogroup"` named "Pick the winner" holding two `role="radio"`
 *   buttons, away then home, reading "TOR +13" and named "TOR +13: pick
 *   Toronto Raptors, 13 points if correct" (the name starts with the visible
 *   text, `accessibility.md` A14).
 * - **Open**: "Locks 7:30 PM ET" (`lock_at` in America/New_York, U+202F
 *   replaced by a space), and a `Button` ghost sm "Remove pick" when picked.
 * - **Locked**: both radios `disabled`, a `Badge` neutral "Locked"; the
 *   community line "64 % of 31 fans picked PHX", "4 fans split 2–2" or,
 *   under 10 picks, the count alone, "1 fan picked PHX" (FRONTEND-075).
 * - **Final card** (text inside its one link): "You picked NYK" with a
 *   `Badge` neutral "Locked" (pick still open), outline "Won +14" or neutral
 *   "Lost"; the community line.
 * - **Void**, picked: `Badge` neutral "Postponed, not counted", no radios.
 * - **Writes**: `PUT`/`DELETE /predictions/picks/{nba_game_id}`, optimistic,
 *   one game's writes in sequence, rolled back on a refusal with an
 *   `InlineAlert` ("This game has started" and a day refetch on a 409,
 *   `RATE_LIMITED_MESSAGE` on a 429, "Your pick could not be saved. Try
 *   again." otherwise), cleared by the next choice.
 * - **Keyboard**: the ARIA radio group (one tab stop, arrows move and choose,
 *   Space and Enter choose).
 * - **Guest**: the link "Sign in to pick" to /sign-in with `state.from`;
 *   loading, deactivated, no-profile and unavailable: the forecast only.
 * - **Flag off**: the page is main's.
 */
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http, type RequestHandler } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { testProfile } from "../../test/auth";
import {
  renderAppAt,
  type AppRender,
  type Visitor,
} from "../../test/app-route";
import { textOf } from "../../test/compose-modal";
import {
  NOV_7_PREDICTIONS,
  NOV_7_TIME_TBD_LOCK,
  OCT_24_VOID_LOCK,
  PREDICTION_LOCKED_NO_PICK,
  PREDICTION_LOCKED_WITH_COMMUNITY,
  PREDICTION_LOCKED_WITH_PICK,
  PREDICTION_OPEN_HOME_PICK,
  PREDICTION_OPEN_NO_PICK,
  PREDICTION_SETTLED_LOST,
  PREDICTION_SETTLED_PICK_OPEN,
  PREDICTION_SETTLED_WON,
  elementWithText,
  elementsWithText,
  pickFor,
  pickServer,
  predictionDayStub,
  predictionsSettled,
  type PickServer,
  type PredictionGameOut,
} from "../../test/predictions";
import {
  SCHEDULE_NOON,
  SCHEDULE_TODAY,
  scheduleStub,
  type ScheduleStub,
} from "../../test/schedule";
import { stubViewport, type ViewportStub } from "../../test/search";
import { buttonClass } from "../../components/ui/Button";
import badgeStyles from "../../components/ui/Badge.module.css";
import { RATE_LIMITED_MESSAGE } from "../../lib/messages";

/* ------------------------------------------------------------- the setup */

const PHONE = 360;
const WIDE = 1248;

const EVENING_ID = PREDICTION_OPEN_NO_PICK.nba_game_id;

const EVENING_FORECAST =
  "Our prediction: Boston Celtics 64 percent, Toronto Raptors 36 percent";

/** Raptors (away) at Celtics (home): away 13, home 10 in the fixture. */
const TOR_NAME = "TOR +13: pick Toronto Raptors, 13 points if correct";
const BOS_NAME = "BOS +10: pick Boston Celtics, 10 points if correct";

const STARTED = "This game has started";
const NOT_SAVED = "Your pick could not be saved. Try again.";

/** Any community line, old words or new: "of fans", "fan picked", "fans split". */
const COMMUNITY_LINE = /of fans|\bfans? picked\b|\bfans split\b/i;

/**
 * Main's `/schedule` at 1248 px on 7 November, recorded in
 * `schedule-predictions.test.tsx` (a test file, so not importable).
 */
const MAIN_TEXT =
  "Schedule‹ Previous dayNext day ›Thu 5 NovNYK Knicks 98BOS Celtics 104, winnerYesterdayPHX Suns 109TOR Raptors 117, winnerTodayNYK Knicks PHX Suns Time TBDBOS Celtics 99NYK Knicks 101, winnerTOR Raptors BOS Celtics 7:30 PM ET TBD LAL Lakers 7:30 PM ETTomorrowNo gamesMon 9 NovPHX Suns NYK Knicks 10:00 PM ET";
const MAIN_LINK_NAMES = [
  "Knicks 98Celtics 104, winner",
  "Suns 109Raptors 117, winner",
  "Celtics 99Knicks 101, winner",
];

let viewport: ViewportStub | null = null;
let tz: string | undefined;
const releases: (() => void)[] = [];

function at(px: number): void {
  viewport?.restore();
  viewport = stubViewport(px);
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(SCHEDULE_NOON));
  // Every test runs far from Eastern time: a lock shown in the viewer's
  // zone would read 9:30 AM.
  tz = process.env.TZ;
  process.env.TZ = "Asia/Tokyo";
});

afterEach(() => {
  for (const release of releases.splice(0)) release();
  viewport?.restore();
  viewport = null;
  if (tz === undefined) delete process.env.TZ;
  else process.env.TZ = tz;
  vi.useRealTimers();
});

/** Hold `stub`'s answers until the test ends (or `release()` sooner). */
function hold(stub: { hold(): () => void }): () => void {
  const release = stub.hold();
  releases.push(release);
  return release;
}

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

function gamesIn(name: string): HTMLElement[] {
  const found = cells().find((each) => textOf(headingOf(each)) === name);
  if (found === undefined) throw new Error(`no cell headed ${name}`);
  return within(found).queryAllByRole("listitem");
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
  server: PickServer;
}

/**
 * `/schedule` at 360 px (one cell, today) for `as`, on a pick server holding
 * `games` for 7 November, once its first day read has settled (with
 * `settle` false, once it has been answered: a profile read held open keeps
 * a query fetching).
 */
async function open(
  games: PredictionGameOut[],
  as: Visitor = "member",
  extra: RequestHandler[] = [],
  settle = true,
): Promise<Opened> {
  at(PHONE);
  const server = pickServer(games);
  const schedule = scheduleStub();
  const app = renderAppAt("/schedule", as, [
    schedule.handler,
    ...server.handlers,
    ...extra,
  ]);
  await screen.findByRole("heading", { level: 1, name: "Schedule" });
  await loaded(schedule);
  if (settle)
    await predictionsSettled(app.queryClient, () => server.day.requests.length);
  else
    await waitFor(() => expect(server.day.requests.length).toBeGreaterThan(0));
  return { app, server };
}

/** 7 November's games with `game` in place of the one with its id. */
function nov7With(...replacements: PredictionGameOut[]): PredictionGameOut[] {
  return NOV_7_PREDICTIONS.map(
    (game) =>
      replacements.find((each) => each.nba_game_id === game.nba_game_id) ??
      game,
  );
}

/** The evening card's radio group (it appears once the day read lands). */
function group(card: HTMLElement = today().evening): HTMLElement {
  return within(card).getByRole("radiogroup", { name: "Pick the winner" });
}

function radios(card: HTMLElement = today().evening): HTMLElement[] {
  return within(group(card)).getAllByRole("radio");
}

function tor(): HTMLElement {
  return within(group()).getByRole("radio", { name: TOR_NAME });
}

function bos(): HTMLElement {
  return within(group()).getByRole("radio", { name: BOS_NAME });
}

function checkedStates(card: HTMLElement = today().evening): (string | null)[] {
  return radios(card).map((radio) => radio.getAttribute("aria-checked"));
}

/** Wait for the evening card's control. */
async function control(): Promise<HTMLElement> {
  return within(today().evening).findByRole("radiogroup", {
    name: "Pick the winner",
  });
}

/** Let the queued work run, so "nothing was sent" is not just early. */
async function idle(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
}

async function settled(opened: Opened): Promise<void> {
  await waitFor(() => expect(opened.app.queryClient.isMutating()).toBe(0));
  await waitFor(() => expect(opened.app.queryClient.isFetching()).toBe(0));
  await idle();
}

/** The one element whose own raw text (not collapsed) is exactly `text`. */
function rawText(root: HTMLElement, text: string): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>("*")].filter(
    (element) => (element.textContent ?? "").trim() === text,
  );
}

function sides(server: PickServer): unknown[] {
  return server.put.requests.map((request) => request.body);
}

/** A badge reading `word` under `root`, with `Badge`'s class for `variant`. */
function expectBadge(
  root: HTMLElement,
  word: string,
  variant: "neutral" | "outline",
): void {
  const badge = elementWithText(root, word);
  expect(badge).toHaveClass(badgeStyles.badge);
  expect(badge).toHaveClass(badgeStyles[variant]);
}

/* ------------------------------------------- the radios, open, signed in */

describe("an open game's card, signed in", () => {
  it("holds a radio group named Pick the winner, under the Our prediction line", async () => {
    await open(NOV_7_PREDICTIONS);
    const radiogroup = await control();

    const forecast = within(today().evening).getByRole("group", {
      name: EVENING_FORECAST,
    });
    expect(follows(forecast, radiogroup)).toBe(true);
    expect(forecast.contains(radiogroup)).toBe(false);
    expect(radios()).toHaveLength(2);
  });

  it("puts away then home: TOR +13 and BOS +10, named from the visible text", async () => {
    await open(NOV_7_PREDICTIONS);
    await control();

    const [away, home] = radios();
    expect(textOf(away)).toBe("TOR +13");
    expect(textOf(home)).toBe("BOS +10");
    expect(away).toHaveAccessibleName(TOR_NAME);
    expect(home).toHaveAccessibleName(BOS_NAME);
    for (const radio of [away, home]) {
      expect(radio.tagName).toBe("BUTTON");
      expect(radio).toHaveAttribute("type", "button");
      expect(radio).toBeEnabled();
    }
  });

  it("reads each side's points_if_correct: TOR +16 named TOR +16: pick Toronto Raptors, 16 points if correct", async () => {
    await open(
      nov7With({
        ...PREDICTION_OPEN_NO_PICK,
        points_if_correct: { home: 10, away: 16 },
      }),
    );
    await control();

    const [away, home] = radios();
    expect(textOf(away)).toBe("TOR +16");
    expect(away).toHaveAccessibleName(
      "TOR +16: pick Toronto Raptors, 16 points if correct",
    );
    expect(home).toHaveAccessibleName(
      "BOS +10: pick Boston Celtics, 10 points if correct",
    );
  });

  it("checks neither with no pick", async () => {
    await open(NOV_7_PREDICTIONS);
    await control();

    expect(checkedStates()).toEqual(["false", "false"]);
  });

  it("checks the home radio for a home pick", async () => {
    await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();

    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("checks the away radio for an away pick", async () => {
    await open(
      nov7With({
        ...PREDICTION_OPEN_NO_PICK,
        my_pick: pickFor(EVENING_ID, "away"),
      }),
    );
    await control();

    expect(checkedStates()).toEqual(["true", "false"]);
  });

  it("keeps the forecast line whatever the pick", async () => {
    await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();

    expect(
      within(today().evening).getByRole("group", { name: EVENING_FORECAST }),
    ).toBeInTheDocument();
    expect(
      elementWithText(today().evening, "Our prediction BOS 64 %"),
    ).toBeDefined();
  });

  it("shows no community line while open, even when the API sent one", async () => {
    await open(
      nov7With({
        ...PREDICTION_OPEN_HOME_PICK,
        community: { home_share: 0.6449, away_share: 0.3551, picks: 31 },
      }),
    );
    await control();

    expect(textOf(today().evening)).not.toMatch(COMMUNITY_LINE);
  });

  it("shows no Remove pick without a pick", async () => {
    await open(NOV_7_PREDICTIONS);
    await control();

    expect(
      within(today().evening).queryByRole("button", { name: "Remove pick" }),
    ).toBeNull();
  });
});

/* ------------------------------------------------------------ the lock line */

describe("Locks <time> ET, in Eastern time whatever the process zone (Asia/Tokyo)", () => {
  it("an EST lock_at (00:30 UTC on 8 November) reads Locks 7:30 PM ET", async () => {
    await open(NOV_7_PREDICTIONS);
    await control();

    const card = today().evening;
    expect(rawText(card, "Locks 7:30 PM ET")).not.toEqual([]);
    expect(card.textContent).not.toContain(" ");
  });

  it("an EDT lock_at (23:30 UTC on 24 October) reads Locks 7:30 PM ET", async () => {
    await open(
      nov7With({ ...PREDICTION_OPEN_NO_PICK, lock_at: OCT_24_VOID_LOCK }),
    );
    await control();

    const card = today().evening;
    expect(rawText(card, "Locks 7:30 PM ET")).not.toEqual([]);
    expect(card.textContent).not.toContain(" ");
  });

  it("a time-TBD game's lock (00:00 Eastern) reads Locks 12:00 AM ET", async () => {
    await open(
      nov7With({
        ...PREDICTION_LOCKED_NO_PICK,
        state: "open",
        lock_at: NOV_7_TIME_TBD_LOCK,
      }),
    );
    await within(today().timeTbd).findByRole("radiogroup", {
      name: "Pick the winner",
    });

    const card = today().timeTbd;
    expect(rawText(card, "Locks 12:00 AM ET")).not.toEqual([]);
    expect(card.textContent).not.toContain(" ");
  });
});

/* ------------------------------------------------------------- choosing */

describe("choosing a side", () => {
  it("sends PUT /predictions/picks/{nba_game_id} with {side}, checked at once while the write is pending", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    const release = hold(opened.server.put);

    await user.click(bos());

    await waitFor(() => expect(opened.server.put.requests).toHaveLength(1));
    const [request] = opened.server.put.requests;
    expect(request.method).toBe("PUT");
    expect(request.path).toMatch(/\/predictions\/picks\/22600152$/);
    expect(request.body).toEqual({ side: "home" });
    // Still held: what the radio says now is the optimistic side.
    await waitFor(() => expect(checkedStates()).toEqual(["false", "true"]));
    expect(opened.server.put.requests).toHaveLength(1);
    release();
  });

  it("stays checked after the 200 and the refetch of the day", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    const readsBefore = opened.server.day.requests.length;

    await user.click(tor());
    await waitFor(() =>
      expect(opened.server.day.requests.length).toBeGreaterThan(readsBefore),
    );
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "away" }]);
    expect(checkedStates()).toEqual(["true", "false"]);
    expect(
      within(today().evening).getByRole("group", { name: EVENING_FORECAST }),
    ).toBeInTheDocument();
  });

  it("reads the five visible days again in one request at 1248 px", async () => {
    at(WIDE);
    const server = pickServer(NOV_7_PREDICTIONS);
    const schedule = scheduleStub();
    const app = renderAppAt("/schedule", "member", [
      schedule.handler,
      ...server.handlers,
    ]);
    await screen.findByRole("heading", { level: 1, name: "Schedule" });
    await loaded(schedule);
    await control();
    const readsBefore = server.day.requests.length;
    const user = userEvent.setup();

    await user.click(tor());
    await settled({ app, server });

    expect(checkedStates()).toEqual(["true", "false"]);
    const reads = server.day.requests.slice(readsBefore);
    expect(reads).toHaveLength(1);
    expect(reads[0].query.get("date_from")).toBe("2026-11-05");
    expect(reads[0].query.get("date_to")).toBe("2026-11-09");
  });

  it("changes the pick with a second PUT", async () => {
    const opened = await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();

    await user.click(tor());
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "away" }]);
    expect(checkedStates()).toEqual(["true", "false"]);

    await user.click(bos());
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "away" }, { side: "home" }]);
    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("sends nothing when the checked radio is chosen again", async () => {
    const opened = await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();

    await user.click(bos());
    await idle();

    expect(opened.server.put.requests).toEqual([]);
    expect(opened.server.remove.requests).toEqual([]);
    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("runs one game's writes one after another, and the last choice wins", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    const release = hold(opened.server.put);

    await user.click(tor());
    await waitFor(() => expect(opened.server.put.requests).toHaveLength(1));
    await user.click(bos());
    await waitFor(() => expect(checkedStates()).toEqual(["false", "true"]));
    await idle();

    // The second write waits for the first to settle.
    expect(opened.server.put.requests).toHaveLength(1);

    release();
    await waitFor(() => expect(opened.server.put.requests).toHaveLength(2));
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "away" }, { side: "home" }]);
    expect(opened.server.game(EVENING_ID).my_pick?.side).toBe("home");
    expect(checkedStates()).toEqual(["false", "true"]);
  });
});

/* ------------------------------------------------------------ Remove pick */

describe("Remove pick", () => {
  it("is a ghost sm Button with a pick", async () => {
    await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();

    const remove = within(today().evening).getByRole("button", {
      name: "Remove pick",
    });
    expect(remove).toHaveClass(buttonClass("ghost", "sm"));
    expect(group().contains(remove)).toBe(false);
  });

  it("sends DELETE, unchecks both at once, disappears, and moves focus to the first radio", async () => {
    const opened = await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();
    const release = hold(opened.server.remove);

    await user.click(
      within(today().evening).getByRole("button", { name: "Remove pick" }),
    );

    await waitFor(() => expect(opened.server.remove.requests).toHaveLength(1));
    const [request] = opened.server.remove.requests;
    expect(request.method).toBe("DELETE");
    expect(request.path).toMatch(/\/predictions\/picks\/22600152$/);
    await waitFor(() => expect(checkedStates()).toEqual(["false", "false"]));
    expect(
      within(today().evening).queryByRole("button", { name: "Remove pick" }),
    ).toBeNull();
    await waitFor(() => expect(document.activeElement).toBe(tor()));

    release();
    await settled(opened);

    expect(checkedStates()).toEqual(["false", "false"]);
    expect(opened.server.put.requests).toEqual([]);
    expect(
      within(today().evening).queryByRole("button", { name: "Remove pick" }),
    ).toBeNull();
  });
});

/* ---------------------------------------------------- refusals and rollback */

describe("a refused write", () => {
  it("409: shows This game has started, reads the day again, and the card turns locked", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    // Tip-off passed while the page was open: the server knows, the card does not.
    opened.server.change(EVENING_ID, { state: "locked" });
    opened.server.put.refuse(409);
    const readsBefore = opened.server.day.requests.length;

    await user.click(bos());

    const alert = await within(today().evening).findByRole("alert");
    expect(textOf(alert)).toBe(STARTED);
    await waitFor(() =>
      expect(opened.server.day.requests.length).toBeGreaterThan(readsBefore),
    );
    await waitFor(() =>
      expect(radios().every((radio) => radio.hasAttribute("disabled"))).toBe(
        true,
      ),
    );
    expect(checkedStates()).toEqual(["false", "false"]);
    expectBadge(today().evening, "Locked", "neutral");
  });

  it("429: shows the posting paths' rate-limit line, and the radios go back", async () => {
    const opened = await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();
    opened.server.put.refuse(429);

    await user.click(tor());

    const alert = await within(today().evening).findByRole("alert");
    expect(textOf(alert)).toBe(RATE_LIMITED_MESSAGE);
    await settled(opened);
    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("500: shows the could-not-be-saved line, and a first pick is taken back", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    opened.server.put.refuse(500);

    await user.click(bos());

    const alert = await within(today().evening).findByRole("alert");
    expect(textOf(alert)).toBe(NOT_SAVED);
    await settled(opened);
    expect(checkedStates()).toEqual(["false", "false"]);
  });

  it("a network failure: the same line, and the earlier pick comes back", async () => {
    const opened = await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();
    opened.server.put.disconnect();

    await user.click(tor());

    const alert = await within(today().evening).findByRole("alert");
    expect(textOf(alert)).toBe(NOT_SAVED);
    await settled(opened);
    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("404 (an unknown game): the same line", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    opened.server.put.refuse(404);

    await user.click(tor());

    const alert = await within(today().evening).findByRole("alert");
    expect(textOf(alert)).toBe(NOT_SAVED);
  });

  it("a refused Remove pick puts the pick back", async () => {
    const opened = await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();
    opened.server.remove.refuse(500);

    await user.click(
      within(today().evening).getByRole("button", { name: "Remove pick" }),
    );

    const alert = await within(today().evening).findByRole("alert");
    expect(textOf(alert)).toBe(NOT_SAVED);
    await settled(opened);
    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("the alert clears on the next choice", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    opened.server.put.refuse(500);

    await user.click(bos());
    await within(today().evening).findByRole("alert");
    await settled(opened);
    opened.server.put.recover();

    await user.click(tor());

    await waitFor(() =>
      expect(within(today().evening).queryByRole("alert")).toBeNull(),
    );
    await settled(opened);
    expect(checkedStates()).toEqual(["true", "false"]);
  });
});

/* -------------------------------------------------------------- keyboard */

describe("the keyboard (ARIA radio group)", () => {
  it("is one tab stop: the first radio without a pick", async () => {
    await open(NOV_7_PREDICTIONS);
    await control();

    expect(radios().map((radio) => radio.tabIndex)).toEqual([0, -1]);
  });

  it("is one tab stop: the checked radio with a pick, and Tab lands on it", async () => {
    await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();
    const user = userEvent.setup();

    expect(radios().map((radio) => radio.tabIndex)).toEqual([-1, 0]);
    // The final card's link is the focusable element just before the group.
    within(today().final).getByRole("link").focus();
    await user.tab();

    expect(document.activeElement).toBe(bos());
  });

  it("ArrowRight and ArrowDown move to the next radio and choose it, wrapping", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    tor().focus();

    await user.keyboard("{ArrowRight}");
    await waitFor(() => expect(document.activeElement).toBe(bos()));
    await settled(opened);
    expect(checkedStates()).toEqual(["false", "true"]);

    await user.keyboard("{ArrowDown}");
    await waitFor(() => expect(document.activeElement).toBe(tor()));
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "home" }, { side: "away" }]);
    expect(checkedStates()).toEqual(["true", "false"]);
    expect(radios().map((radio) => radio.tabIndex)).toEqual([0, -1]);
  });

  it("ArrowLeft and ArrowUp move to the previous radio and choose it, wrapping", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    tor().focus();

    await user.keyboard("{ArrowLeft}");
    await waitFor(() => expect(document.activeElement).toBe(bos()));
    await settled(opened);

    await user.keyboard("{ArrowUp}");
    await waitFor(() => expect(document.activeElement).toBe(tor()));
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "home" }, { side: "away" }]);
    expect(checkedStates()).toEqual(["true", "false"]);
  });

  it("Space chooses the focused radio", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    tor().focus();

    await user.keyboard(" ");
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "away" }]);
    expect(checkedStates()).toEqual(["true", "false"]);
  });

  it("Enter chooses the focused radio", async () => {
    const opened = await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    bos().focus();

    await user.keyboard("{Enter}");
    await settled(opened);

    expect(sides(opened.server)).toEqual([{ side: "home" }]);
    expect(checkedStates()).toEqual(["false", "true"]);
  });

  it("Tab leaves the group", async () => {
    await open(NOV_7_PREDICTIONS);
    await control();
    const user = userEvent.setup();
    tor().focus();

    await user.tab();

    expect(radios()).not.toContain(document.activeElement);
  });
});

/* ------------------------------------------------------------- locked */

describe("a locked game's card, signed in", () => {
  it("disables both radios, keeps the pick checked, and shows a neutral Locked badge", async () => {
    await open(nov7With(PREDICTION_LOCKED_WITH_PICK));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    const [away, home] = radios(card);
    expect(away).toHaveAccessibleName(
      "NYK +10: pick New York Knicks, 10 points if correct",
    );
    expect(home).toHaveAccessibleName(
      "PHX +16: pick Phoenix Suns, 16 points if correct",
    );
    expect(away).toBeDisabled();
    expect(home).toBeDisabled();
    expect(checkedStates(card)).toEqual(["false", "true"]);
    expectBadge(card, "Locked", "neutral");
  });

  it("shows no Locks line and no Remove pick", async () => {
    await open(nov7With(PREDICTION_LOCKED_WITH_PICK));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(textOf(card)).not.toMatch(/Locks/);
    expect(within(card).queryByRole("button", { name: "Remove pick" })).toBe(
      null,
    );
  });

  it("with no pick, still shows the disabled radios, unchecked, and Locked", async () => {
    await open(nov7With(PREDICTION_LOCKED_NO_PICK));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(radios(card).every((radio) => radio.hasAttribute("disabled"))).toBe(
      true,
    );
    expect(checkedStates(card)).toEqual(["false", "false"]);
    expectBadge(card, "Locked", "neutral");
  });

  it("choosing a disabled radio sends nothing", async () => {
    const opened = await open(nov7With(PREDICTION_LOCKED_WITH_PICK));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });
    const user = userEvent.setup({ pointerEventsCheck: 0 });

    await user.click(radios(card)[0]);
    await idle();

    expect(opened.server.put.requests).toEqual([]);
  });
});

/* ------------------------------------------------------ the community line */

describe("the community split", () => {
  it("locked: names the count and the side with the larger share, 64 % of 31 fans picked PHX", async () => {
    await open(nov7With(PREDICTION_LOCKED_WITH_COMMUNITY));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(elementWithText(card, "64 % of 31 fans picked PHX")).toBeDefined();
  });

  it("locked: the away side when its share is larger, 65 % of 31 fans picked NYK", async () => {
    await open(
      nov7With({
        ...PREDICTION_LOCKED_WITH_COMMUNITY,
        community: { home_share: 0.3549, away_share: 0.6451, picks: 31 },
      }),
    );
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(elementWithText(card, "65 % of 31 fans picked NYK")).toBeDefined();
  });

  it("locked: an exact tie under 10 picks, 4 fans split 2–2", async () => {
    await open(
      nov7With({
        ...PREDICTION_LOCKED_WITH_COMMUNITY,
        community: { home_share: 0.5, away_share: 0.5, picks: 4 },
      }),
    );
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(elementWithText(card, "4 fans split 2–2")).toBeDefined();
    expect(textOf(card)).not.toMatch(/fans? picked/);
  });

  it("locked: under 10 picks, the count alone, singular for one: 1 fan picked PHX", async () => {
    await open(nov7With(PREDICTION_LOCKED_WITH_PICK));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(elementWithText(card, "1 fan picked PHX")).toBeDefined();
    expect(textOf(card)).not.toMatch(/fans picked/);
  });

  it("locked: absent when community is null", async () => {
    await open(nov7With(PREDICTION_LOCKED_NO_PICK));
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(textOf(card)).not.toMatch(COMMUNITY_LINE);
  });

  it("locked: absent when community.picks is 0", async () => {
    await open(
      nov7With({
        ...PREDICTION_LOCKED_NO_PICK,
        community: { home_share: 0, away_share: 0, picks: 0 },
      }),
    );
    const card = today().timeTbd;
    await within(card).findByRole("radiogroup", { name: "Pick the winner" });

    expect(textOf(card)).not.toMatch(COMMUNITY_LINE);
  });

  it("settled: inside the final card's link, 58 % of 12 fans picked NYK", async () => {
    await open(nov7With(PREDICTION_SETTLED_WON));
    const [link] = within(today().final).getAllByRole("link");
    await waitFor(() => expect(textOf(link)).toMatch(/You picked/));

    expect(elementWithText(link, "58 % of 12 fans picked NYK")).toBeDefined();
  });

  it("void: absent", async () => {
    await open(
      nov7With({
        ...PREDICTION_OPEN_HOME_PICK,
        state: "void",
        community: { home_share: 0.4286, away_share: 0.5714, picks: 7 },
      }),
    );
    await waitFor(() =>
      expect(textOf(today().evening)).toMatch(/Postponed, not counted/),
    );

    expect(textOf(today().evening)).not.toMatch(COMMUNITY_LINE);
  });
});

/* ------------------------------------------------ settled and void cards */

describe("a final game's card (text inside its one link)", () => {
  function finalLink(): HTMLElement {
    const links = within(today().final).getAllByRole("link");
    expect(links).toHaveLength(1);
    return links[0];
  }

  it("settled, pick still open: You picked NYK and a neutral Locked badge", async () => {
    await open(nov7With(PREDICTION_SETTLED_PICK_OPEN));
    await waitFor(() => expect(textOf(finalLink())).toMatch(/You picked/));

    const link = finalLink();
    expect(elementWithText(link, "You picked NYK")).toBeDefined();
    expectBadge(link, "Locked", "neutral");
  });

  it("settled and won: You picked NYK and an outline Won +14, from my_pick.points_if_correct", async () => {
    const won = PREDICTION_SETTLED_WON.my_pick;
    if (won === null) throw new Error("the fixture has a pick");
    await open(
      nov7With({
        ...PREDICTION_SETTLED_WON,
        my_pick: { ...won, points_if_correct: 14 },
      }),
    );
    await waitFor(() => expect(textOf(finalLink())).toMatch(/You picked/));

    const link = finalLink();
    expect(elementWithText(link, "You picked NYK")).toBeDefined();
    expectBadge(link, "Won +14", "outline");
  });

  it("settled and lost: You picked BOS and a neutral Lost badge", async () => {
    await open(nov7With(PREDICTION_SETTLED_LOST));
    await waitFor(() => expect(textOf(finalLink())).toMatch(/You picked/));

    const link = finalLink();
    expect(elementWithText(link, "You picked BOS")).toBeDefined();
    expectBadge(link, "Lost", "neutral");
  });

  it("puts no control inside the link", async () => {
    await open(nov7With(PREDICTION_SETTLED_PICK_OPEN));
    await waitFor(() => expect(textOf(finalLink())).toMatch(/You picked/));

    const link = finalLink();
    expect(within(link).queryAllByRole("radio")).toEqual([]);
    expect(within(link).queryAllByRole("radiogroup")).toEqual([]);
    expect(within(link).queryAllByRole("button")).toEqual([]);
    expect(link.querySelectorAll("button, a[href] a, input")).toHaveLength(0);
    expect(link).toHaveAccessibleName(/You picked NYK/);
  });

  it("settled with no pick: nothing of the control", async () => {
    await open(nov7With({ ...PREDICTION_SETTLED_WON, my_pick: null }));
    await waitFor(() => expect(textOf(finalLink())).toMatch(/We gave/));

    expect(textOf(today().final)).not.toMatch(
      /You picked|Locked|Won|Lost|Postponed/,
    );
  });

  it("void with a pick: a neutral Postponed, not counted inside the link", async () => {
    await open(nov7With({ ...PREDICTION_SETTLED_PICK_OPEN, state: "void" }));
    await waitFor(() =>
      expect(textOf(finalLink())).toMatch(/Postponed, not counted/),
    );

    expectBadge(finalLink(), "Postponed, not counted", "neutral");
  });
});

describe("a void upcoming game's card", () => {
  it("with a pick: a neutral Postponed, not counted, and no radios, no Locks, no Remove pick", async () => {
    await open(nov7With({ ...PREDICTION_OPEN_HOME_PICK, state: "void" }));
    await waitFor(() =>
      expect(textOf(today().evening)).toMatch(/Postponed, not counted/),
    );

    const card = today().evening;
    expectBadge(card, "Postponed, not counted", "neutral");
    expect(within(card).queryAllByRole("radio")).toEqual([]);
    expect(within(card).queryAllByRole("radiogroup")).toEqual([]);
    expect(textOf(card)).not.toMatch(/Locks/);
    expect(within(card).queryByRole("button", { name: "Remove pick" })).toBe(
      null,
    );
  });

  it("with no pick: nothing of the control", async () => {
    await open(nov7With({ ...PREDICTION_OPEN_NO_PICK, state: "void" }));
    // The other cards' control shows the read has landed.
    await within(today().timeTbd).findByRole("radiogroup", {
      name: "Pick the winner",
    });

    const card = today().evening;
    expect(within(card).queryAllByRole("radio")).toEqual([]);
    expect(textOf(card)).not.toMatch(/Postponed|Locks|Locked|Sign in/);
  });
});

/* ------------------------------------------------------- who sees what */

describe("a guest", () => {
  it("sees the link Sign in to pick in place of the radios", async () => {
    await open(NOV_7_PREDICTIONS, "anonymous");
    const card = today().evening;
    const link = await within(card).findByRole("link", {
      name: "Sign in to pick",
    });

    expect(link).toHaveAttribute("href", "/sign-in");
    expect(within(card).queryAllByRole("radio")).toEqual([]);
    expect(within(card).queryAllByRole("radiogroup")).toEqual([]);
    expect(
      within(card).getByRole("group", { name: EVENING_FORECAST }),
    ).toBeInTheDocument();
  });

  it("follows it to /sign-in carrying the current location as state.from, and nothing is written", async () => {
    const opened = await open(NOV_7_PREDICTIONS, "anonymous");
    const link = await within(today().evening).findByRole("link", {
      name: "Sign in to pick",
    });
    const user = userEvent.setup();
    const before = opened.app.router.state.location;

    await user.click(link);

    await waitFor(() =>
      expect(opened.app.router.state.location.pathname).toBe("/sign-in"),
    );
    const state = opened.app.router.state.location.state as {
      from?: { pathname: string; search: string };
    } | null;
    expect(state?.from?.pathname).toBe(before.pathname);
    expect(state?.from?.search).toBe(before.search);
    expect(opened.server.put.requests).toEqual([]);
    expect(opened.server.remove.requests).toEqual([]);
  });
});

/**
 * `GET /users/me` held unanswered (the account `loading`) until the test
 * ends.
 */
function profilePending(): RequestHandler {
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  releases.push(() => release());
  return http.get("*/users/me", async () => {
    await gate;
    return HttpResponse.json(testProfile());
  });
}

describe.each([
  ["deactivated", "deactivated" as Visitor, () => [] as RequestHandler[], true],
  ["no-profile", "newcomer" as Visitor, () => [] as RequestHandler[], true],
  [
    "unavailable",
    "member" as Visitor,
    () => [
      http.get("*/users/me", () =>
        HttpResponse.json({ detail: "Internal Server Error" }, { status: 500 }),
      ),
    ],
    true,
  ],
  ["loading", "member" as Visitor, () => [profilePending()], false],
])("a %s account", (_label, visitor, extra, settle) => {
  it("sees the forecast and nothing of the control", async () => {
    await open(NOV_7_PREDICTIONS, visitor, extra(), settle);
    const card = today().evening;
    await within(card).findByRole("group", { name: EVENING_FORECAST });
    await idle();

    for (const each of Object.values(today())) {
      expect(within(each).queryAllByRole("radio")).toEqual([]);
      expect(textOf(each)).not.toMatch(
        /Sign in to pick|Locks|Locked|Remove pick|You picked/,
      );
    }
  });
});

/* ------------------------------------------------------------ flag off */

describe("with the flag off (every predictions read 404)", () => {
  async function openFlagOff(as: Visitor): Promise<AppRender> {
    at(WIDE);
    const day = predictionDayStub();
    day.refuse(404, "Not Found");
    const schedule = scheduleStub();
    const app = renderAppAt("/schedule", as, [schedule.handler, day.handler]);
    await screen.findByRole("heading", { level: 1, name: "Schedule" });
    await loaded(schedule);
    await predictionsSettled(app.queryClient, () => day.requests.length);
    return app;
  }

  it.each(["member", "anonymous"] as Visitor[])(
    "as %s: no radio, Sign in to pick, Locks or badge, and the page is main's",
    async (as) => {
      await openFlagOff(as);

      expect(within(main()).queryAllByRole("radio")).toEqual([]);
      expect(within(main()).queryAllByRole("radiogroup")).toEqual([]);
      expect(main().querySelectorAll(`.${badgeStyles.badge}`)).toHaveLength(0);
      expect(textOf(main())).not.toMatch(/Sign in to pick|Locks|Locked/);
      expect(textOf(main())).toBe(MAIN_TEXT);
      const links = within(main()).getAllByRole("link");
      expect(links).toHaveLength(MAIN_LINK_NAMES.length);
      links.forEach((link, index) =>
        expect(link).toHaveAccessibleName(MAIN_LINK_NAMES[index]),
      );
    },
  );

  it("while with data the member's page has the control (so the comparison is not vacuous)", async () => {
    at(WIDE);
    const server = pickServer(NOV_7_PREDICTIONS, SCHEDULE_TODAY);
    const schedule = scheduleStub();
    renderAppAt("/schedule", "member", [schedule.handler, ...server.handlers]);
    await screen.findByRole("heading", { level: 1, name: "Schedule" });
    await loaded(schedule);

    await waitFor(() =>
      expect(
        within(main()).getAllByRole("radiogroup", { name: "Pick the winner" })
          .length,
      ).toBeGreaterThan(0),
    );
    expect(textOf(main())).not.toBe(MAIN_TEXT);
    expect(elementsWithText(main(), /^Locks /).length).toBeGreaterThan(0);
  });
});

/* ------------------------------------------------- the cards keep their shape */

describe("the cards keep their shape", () => {
  it("the upcoming card stays a block that is not a link, signed in", async () => {
    await open(nov7With(PREDICTION_OPEN_HOME_PICK));
    await control();

    expect(today().evening.closest("a")).toBeNull();
    expect(group().closest("a")).toBeNull();
    expect(within(today().evening).queryAllByRole("link")).toEqual([]);
  });
});

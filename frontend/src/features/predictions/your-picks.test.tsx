/**
 * FRONTEND-067: "Your picks", the signed-in user's own picks on their own
 * profile (ADR 0040 item 16). `features/predictions/YourPicks.tsx` exports
 * `YourPicks()`, which takes no props: `GET /predictions/me/picks` is the
 * caller's own.
 *
 * - **The section**: `<section id="picks">` named by its `h2` "Your picks",
 *   which has `tabIndex={-1}`.
 * - **The tabs**: a `SegmentedTabs` labelled "Picks", "Open" selected first,
 *   then "Settled", reading `GET /predictions/me/picks?season=<season>&state=`
 *   with the contract's values (`0x09-predictions.md` "Reads": `open`, and
 *   `settled` for won, lost and void), the season the current Eastern day
 *   falls in. Newest first, as the API answers.
 * - **The rows**: one `Card` holding a `ul`, a `li.row` (`YourPicks.module.css`)
 *   per pick: the game "BOS at MIA" (away at home, from `side`, `picked_team`
 *   and `opponent`, a `TeamIcon sm` beside each abbreviation), its Eastern
 *   date "Sat 28 Nov", "Your pick: Boston Celtics", the value "+14" (in a
 *   `.points` element), and the state in `lib/pickState`'s words ("Locks
 *   7:30 PM ET", "Locked", "Won +14", "Lost", "Postponed, not counted"), the
 *   clock deciding "Locks…" against "Locked". Both refs null: "Game
 *   unavailable" for the game. No `GET /events/teams` at all.
 * - **Load more** (a secondary `Button` with the `.loadMore` class) while
 *   `next_before_id` is not null: the same tab with `before_id`, appended.
 * - **Empty, loading, failure**: "No open picks. Pick a game on the
 *   Schedule." with a link to `/schedule`; "No settled picks yet."; a
 *   `StatusLine` "Loading your picks…"; an `InlineAlert` "We could not load
 *   your picks just now." with Retry.
 * - **Predictions off** (404): nothing rendered at all.
 * - **`#picks`**: arriving with that hash focuses the heading once the
 *   section renders, once; without it focus is left alone.
 *
 * The process runs in America/Los_Angeles, so a `game_date` read as a UTC
 * midnight shows the day before, and a `lock_at` formatted in the process's
 * zone shows the wrong time. The CSS the classes above carry is
 * `your-picks-css.test.ts`'s.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setTokenProvider } from "../../api/client";
import buttonStyles from "../../components/ui/Button.module.css";
import cardStyles from "../../components/ui/Card.module.css";
import teamIconStyles from "../../components/ui/TeamIcon.module.css";
import { TEST_ID_TOKEN } from "../../test/auth";
import {
  GONE_GAME,
  LOCKED_NYK_AT_MIA,
  MY_PICKS_PAGES,
  MY_PICKS_SEASON,
  NOV_28_AFTER_LOCK,
  NOV_28_NOON,
  OPEN_BOS_AT_MIA,
  clockAt,
  elementsSaying,
  myPicksAre,
  picksPage,
  processZone,
  spokenText,
  teamsReads,
  type MyPicksPages,
} from "../../test/my-picks";
import {
  elementWithText,
  predictionsOn,
  predictionsSettled,
  type PredictionsStub,
} from "../../test/predictions";
import { createTestQueryClient, renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import styles from "./YourPicks.module.css";
import { YourPicks } from "./YourPicks";

let restoreZone: () => void = () => {};

beforeEach(() => {
  restoreZone = processZone("America/Los_Angeles");
  clockAt(NOV_28_NOON);
  // `renderWithProviders` installs no token provider (only `App.tsx` does):
  // without one the read goes out unsigned and the stub answers 401.
  setTokenProvider(() => TEST_ID_TOKEN);
});

afterEach(() => {
  setTokenProvider(() => null);
  vi.useRealTimers();
  restoreZone();
});

function renderPicks(
  pages: MyPicksPages = MY_PICKS_PAGES,
  route = "/profile/7",
  prepare: (stub: PredictionsStub) => void = () => {},
  available = true,
) {
  const stub = myPicksAre(pages);
  prepare(stub);
  const teams = teamsReads();
  // The section waits for the app-wide availability read (FRONTEND-065's
  // `usePredictionsAvailable`), so a profile with predictions off never shows
  // even a loading line. Without this handler that read meets the default 404.
  server.use(
    ...(available ? [predictionsOn().handler] : []),
    stub.handler,
    teams.handler,
  );
  const queryClient = createTestQueryClient();
  const view = renderWithProviders(<YourPicks />, { route, queryClient });
  return { stub, teams, queryClient, view };
}

function region(): Promise<HTMLElement> {
  return screen.findByRole("region", { name: "Your picks" });
}

async function rows(): Promise<HTMLElement[]> {
  const list = await within(await region()).findByRole("list");
  return within(list).getAllByRole("listitem");
}

/** Each row's game, as a reader hears it: "BOS at MIA" or "Game unavailable". */
async function games(): Promise<string[]> {
  return (await rows()).map(
    (row) =>
      [...row.querySelectorAll("*")]
        .map(spokenText)
        .find(
          (text) =>
            /^[A-Z]{3} at [A-Z]{3}$/.test(text) || text === "Game unavailable",
        ) ?? "",
  );
}

/** A request's query as an object, so the order of its keys does not matter. */
function queryOf(stub: PredictionsStub, index: number): Record<string, string> {
  return Object.fromEntries(stub.requests[index].query.entries());
}

async function selectSettled(): Promise<void> {
  await userEvent.click(screen.getByRole("tab", { name: "Settled" }));
}

// --- The section ---------------------------------------------------------------

describe("the section", () => {
  it("is section#picks, named by its h2 Your picks", async () => {
    renderPicks();

    const section = await region();
    expect(section.tagName).toBe("SECTION");
    expect(section.id).toBe("picks");
    const heading = within(section).getByRole("heading", {
      level: 2,
      name: "Your picks",
    });
    expect(heading.tagName).toBe("H2");
  });

  it("makes the heading focusable by script only (tabIndex -1)", async () => {
    renderPicks();

    const heading = await screen.findByRole("heading", { name: "Your picks" });
    expect(heading).toHaveAttribute("tabindex", "-1");
  });

  it("holds the tabs Picks: Open, selected first, then Settled", async () => {
    renderPicks();

    const tablist = within(await region()).getByRole("tablist", {
      name: "Picks",
    });
    const tabs = within(tablist).getAllByRole("tab");
    expect(tabs.map((tab) => tab.textContent)).toEqual(["Open", "Settled"]);
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(tabs[1]).toHaveAttribute("aria-selected", "false");
  });
});

// --- The reads -----------------------------------------------------------------

describe("the reads", () => {
  it("Open reads state=open in the current season, signed", async () => {
    const { stub } = renderPicks();
    await rows();

    expect(stub.requests).toHaveLength(1);
    expect(queryOf(stub, 0)).toEqual({
      season: MY_PICKS_SEASON,
      state: "open",
    });
    expect(stub.requests[0].authorization).toBe(`Bearer ${TEST_ID_TOKEN}`);
  });

  it("Settled reads state=settled, and shows the settled picks", async () => {
    const { stub } = renderPicks();
    await rows();
    await selectSettled();

    await waitFor(() => expect(stub.requests).toHaveLength(2));
    expect(queryOf(stub, 1)).toEqual({
      season: MY_PICKS_SEASON,
      state: "settled",
    });
    expect(screen.getByRole("tab", { name: "Settled" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await waitFor(async () =>
      expect(await games()).toEqual(["BOS at MIA", "PHX at NYK", "PHX at NYK"]),
    );
  });

  it("takes the season from the Eastern day (2027-28 from 1 August)", async () => {
    clockAt("2027-08-01T05:00:00Z");
    const { stub, queryClient } = renderPicks({});
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(queryOf(stub, 0)).toEqual({ season: "2027-28", state: "open" });
  });

  it("lists the picks newest first, as the API answers", async () => {
    renderPicks();

    await waitFor(async () =>
      expect(await games()).toEqual(["BOS at MIA", "PHX at NYK", "NYK at MIA"]),
    );
  });

  it("makes no GET /events/teams: the names come with the picks", async () => {
    const { stub, teams, queryClient } = renderPicks();
    await rows();
    await selectSettled();
    await predictionsSettled(queryClient, () => stub.requests.length, 2);

    expect(teams.requests).toEqual([]);
  });
});

// --- The rows ------------------------------------------------------------------

describe("a row", () => {
  it("is one Card list, a li.row per pick", async () => {
    renderPicks();
    const list = within(await region()).getByRole("list");
    const items = within(list).getAllByRole("listitem");

    expect(list.tagName).toBe("UL");
    expect(list.closest(`.${cardStyles.card}`)).not.toBeNull();
    expect(items).toHaveLength(3);
    for (const item of items) expect(item).toHaveClass(styles.row);
  });

  it("reads BOS at MIA, Sat 28 Nov, Your pick: Boston Celtics, +14, Locks 7:30 PM ET", async () => {
    renderPicks();
    const [row] = await rows();

    expect(elementsSaying(row, "BOS at MIA")).toHaveLength(1);
    elementWithText(row, "Sat 28 Nov");
    elementWithText(row, "Your pick: Boston Celtics");
    expect(elementWithText(row, "+14")).toHaveClass(styles.points);
    elementWithText(row, "Locks 7:30 PM ET");
    expect(row.textContent).not.toMatch(/ /);
  });

  it("sets a small TeamIcon beside each abbreviation, hidden from readers", async () => {
    renderPicks();
    const [row] = await rows();
    const icons = [...row.querySelectorAll(`.${teamIconStyles.icon}`)];

    expect(icons.map((icon) => icon.textContent)).toEqual(["BOS", "MIA"]);
    for (const icon of icons) {
      expect(icon).toHaveClass(teamIconStyles.sm);
      expect(icon).toHaveAttribute("aria-hidden", "true");
    }
  });

  it("puts a home pick's opponent first: PHX at NYK, Your pick: New York Knicks", async () => {
    renderPicks();
    const row = (await rows())[1];

    expect(elementsSaying(row, "PHX at NYK")).toHaveLength(1);
    elementWithText(row, "Mon 30 Nov");
    elementWithText(row, "Your pick: New York Knicks");
    elementWithText(row, "+11");
  });

  it("reads a time-TBD game's midnight lock as Locks 12:00 AM ET", async () => {
    renderPicks();
    const row = (await rows())[1];

    elementWithText(row, "Locks 12:00 AM ET");
  });

  it("reads an open pick past its lock as Locked", async () => {
    renderPicks();
    const row = (await rows())[2];

    expect(elementsSaying(row, "NYK at MIA")).toHaveLength(1);
    elementWithText(row, "Fri 27 Nov");
    elementWithText(row, "Your pick: Miami Heat");
    elementWithText(row, "+12");
    elementWithText(row, "Locked");
  });

  it("reads Locked once the clock passes lock_at (8:00 PM on 28 November)", async () => {
    clockAt(NOV_28_AFTER_LOCK);
    renderPicks();
    const [row] = await rows();

    elementWithText(row, "Locked");
    expect(row.textContent).not.toContain("Locks");
  });

  it("reads Won +14, Lost and Postponed, not counted on the Settled tab", async () => {
    renderPicks();
    await rows();
    await selectSettled();
    await waitFor(async () =>
      expect(await games()).toEqual(["BOS at MIA", "PHX at NYK", "PHX at NYK"]),
    );
    const [won, lost, voided] = await rows();

    elementWithText(won, "Sat 21 Nov");
    elementWithText(won, "Your pick: Boston Celtics");
    elementWithText(won, "+14");
    elementWithText(won, "Won +14");

    elementWithText(lost, "Fri 20 Nov");
    elementWithText(lost, "Your pick: New York Knicks");
    elementWithText(lost, "+9");
    elementWithText(lost, "Lost");

    elementWithText(voided, "Sat 24 Oct");
    elementWithText(voided, "Your pick: Phoenix Suns");
    elementWithText(voided, "+10");
    elementWithText(voided, "Postponed, not counted");
  });

  it("reads Game unavailable when both teams are gone, and reads no teams", async () => {
    const { stub, teams, queryClient } = renderPicks({
      open: picksPage([{ ...GONE_GAME, status: "open" }]),
    });
    const [row] = await rows();
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(elementsSaying(row, "Game unavailable")).toHaveLength(1);
    expect(spokenText(row)).not.toMatch(/\bat\b/);
    elementWithText(row, "Thu 22 Oct");
    expect(row.querySelector(`.${teamIconStyles.icon}`)).toBeNull();
    expect(teams.requests).toEqual([]);
  });
});

// --- Load more -----------------------------------------------------------------

describe("Load more", () => {
  it("is a full-width secondary button while next_before_id is not null", async () => {
    renderPicks();
    await rows();
    const button = within(await region()).getByRole("button", {
      name: "Load more",
    });

    expect(button).toHaveClass(buttonStyles.secondary);
    expect(button).toHaveClass(styles.loadMore);
  });

  it("asks for the same tab with before_id = next_before_id", async () => {
    const { stub } = renderPicks();
    await rows();
    await userEvent.click(screen.getByRole("button", { name: "Load more" }));

    await waitFor(() => expect(stub.requests).toHaveLength(2));
    expect(queryOf(stub, 1)).toEqual({
      season: MY_PICKS_SEASON,
      state: "open",
      before_id: String(LOCKED_NYK_AT_MIA.id),
    });
  });

  it("appends the next page, then goes on the last one", async () => {
    renderPicks();
    await rows();
    await userEvent.click(screen.getByRole("button", { name: "Load more" }));

    await waitFor(async () =>
      expect(await games()).toEqual([
        "BOS at MIA",
        "PHX at NYK",
        "NYK at MIA",
        "PHX at BOS",
      ]),
    );
    const last = (await rows())[3];
    elementWithText(last, "Thu 26 Nov");
    elementWithText(last, "+17");
    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  });

  it("is not shown on a last page (next_before_id null)", async () => {
    const { stub, queryClient } = renderPicks({
      open: picksPage([OPEN_BOS_AT_MIA]),
    });
    await rows();
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  });
});

// --- Empty, loading, failure, off --------------------------------------------------

describe("empty states", () => {
  it("Open: No open picks. Pick a game on the Schedule., linking to /schedule", async () => {
    const { stub, queryClient } = renderPicks({});
    await predictionsSettled(queryClient, () => stub.requests.length);
    const section = await region();

    elementWithText(section, "No open picks. Pick a game on the Schedule.");
    const links = within(section).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toContain(
      "/schedule",
    );
    expect(within(section).queryByRole("list")).toBeNull();
  });

  it("Settled: No settled picks yet.", async () => {
    const { stub, queryClient } = renderPicks({
      open: picksPage([OPEN_BOS_AT_MIA]),
    });
    await rows();
    await selectSettled();
    await predictionsSettled(queryClient, () => stub.requests.length, 2);
    const section = await region();

    elementWithText(section, "No settled picks yet.");
    expect(within(section).queryByRole("list")).toBeNull();
  });
});

describe("loading and failure", () => {
  it("shows the StatusLine Loading your picks… while the read is pending", async () => {
    let release: () => void = () => {};
    const { stub } = renderPicks(MY_PICKS_PAGES, "/profile/7", (held) => {
      release = held.hold();
    });
    try {
      await waitFor(() => expect(stub.requests).toHaveLength(1));
      const status = await screen.findByRole("status");

      expect(status.textContent?.trim()).toBe("Loading your picks…");
      expect(screen.queryByRole("list")).toBeNull();
    } finally {
      release();
    }
  });

  it("shows the InlineAlert We could not load your picks just now. in the section", async () => {
    const { stub, queryClient } = renderPicks(
      MY_PICKS_PAGES,
      "/profile/7",
      (s) => s.refuse(500),
    );
    await predictionsSettled(queryClient, () => stub.requests.length);
    const section = await region();

    const alert = within(section).getByRole("alert");
    expect(alert.textContent?.trim()).toBe(
      "We could not load your picks just now.",
    );
    expect(within(section).queryByRole("list")).toBeNull();
  });

  it("asks again on Retry, and shows the picks", async () => {
    const { stub, queryClient } = renderPicks(
      MY_PICKS_PAGES,
      "/profile/7",
      (s) => s.refuse(500),
    );
    await predictionsSettled(queryClient, () => stub.requests.length);
    stub.recover();
    await userEvent.click(
      within(await region()).getByRole("button", { name: "Retry" }),
    );

    await waitFor(() => expect(stub.requests).toHaveLength(2));
    expect(queryOf(stub, 1)).toEqual({
      season: MY_PICKS_SEASON,
      state: "open",
    });
    await waitFor(async () => expect(await rows()).toHaveLength(3));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("predictions off (404)", () => {
  it("never shows a loading line or reads the picks while predictions are unavailable", async () => {
    let release: () => void = () => {};
    const { stub, queryClient, view } = renderPicks(
      MY_PICKS_PAGES,
      "/profile/7",
      (s) => {
        release = s.hold();
      },
      false,
    );
    // The availability read (`GET /predictions/model`) answers the default 404.
    await predictionsSettled(queryClient, () => 1);

    expect(screen.queryByText("Loading your picks…")).toBeNull();
    expect(view.container.innerHTML).toBe("");
    expect(stub.requests).toHaveLength(0);
    release();
  });

  it("renders nothing at all", async () => {
    const { stub, queryClient, view } = renderPicks(
      MY_PICKS_PAGES,
      "/profile/7",
      (s) => s.refuse(404, "Not Found"),
    );
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(view.container.innerHTML).toBe("");
    expect(screen.queryByRole("heading", { name: "Your picks" })).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

// --- #picks ----------------------------------------------------------------------

describe("arriving at #picks", () => {
  it("focuses the Your picks heading once the section has rendered", async () => {
    renderPicks(MY_PICKS_PAGES, "/profile/7#picks");

    const heading = await screen.findByRole("heading", { name: "Your picks" });
    await waitFor(() => expect(document.activeElement).toBe(heading));
  });

  it("focuses it once: choosing a tab afterwards keeps focus on the tab", async () => {
    const { stub, queryClient } = renderPicks(
      MY_PICKS_PAGES,
      "/profile/7#picks",
    );
    const heading = await screen.findByRole("heading", { name: "Your picks" });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    await rows();

    await selectSettled();
    await predictionsSettled(queryClient, () => stub.requests.length, 2);
    await rows();

    expect(document.activeElement).toBe(
      screen.getByRole("tab", { name: "Settled" }),
    );
  });

  it("leaves focus alone without the hash", async () => {
    const { stub, queryClient } = renderPicks();
    await rows();
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(document.activeElement).toBe(document.body);
  });

  it("leaves focus alone on another hash", async () => {
    const { stub, queryClient } = renderPicks(
      MY_PICKS_PAGES,
      "/profile/7#settings",
    );
    await rows();
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(document.activeElement).toBe(document.body);
  });
});

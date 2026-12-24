/**
 * FRONTEND-018, Baseline (c): only what is viewed is loaded. Every request the
 * app sends is counted with msw's own `request:start` event, through the real
 * route table, as a guest, with the test kit's query client (staleTime 0), so
 * every zero below comes from the season reads' own `staleTime` (300,000 ms,
 * in `api/stats.ts`), not from the client.
 *
 * The counts, exactly:
 *
 * - a cold `/stats/seasons` makes **5**: seasons, teams, champion,
 *   standings and the season's Fanwire Ratings (FRONTEND-080 added the last; it
 *   made **4**). FRONTEND-019 changed it from **7**: the three leader boards
 *   moved to Records > Seasonal (its counts are `records-requests.test.tsx`'s).
 *   Before FRONTEND-018 it made **8**, with the season's games page
 *   (`GET /events/games`), which that unit dropped;
 * - switching to East, West and back to All makes 0;
 * - opening a team makes 1 (its season), and Back to the season makes 0;
 * - a cold `/stats/seasons?team=<id>` makes **4** (seasons, teams, its
 *   season, its season's ratings; FRONTEND-080 changed it from 3), and Back from it makes **2** (champion, standings; FRONTEND-019 changed
 *   it from 5, the three boards having left);
 * - `/stats/players` makes 1 (the ratings board) until a query is typed, and one debounced query
 *   makes 1.
 *
 * FRONTEND-065: none of these counts includes the shell's one
 * `GET /predictions/model` per app load (`isShellAvailabilityRead`).
 *
 * FRONTEND-080: the season's one `GET /ratings/teams?season=` (FRONTEND-083 repointed it from the predictions route)
 * (`api/ratings.ts`) is sent whether or not predictions are on: it does not
 * wait on the availability read. Off (the server's default 404, as in the
 * first block) it answers 404, and that answer is kept like a reading, so it
 * is not sent again for the team level, on a conference switch or on Back.
 * On (the second block) the counts are the same, and the ratings read never
 * sends a second `GET /predictions/model`.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import { predictionsOn } from "../../test/predictions";
import { server } from "../../test/server";
import {
  CELTICS,
  championStub,
  ratingsStub,
  leadersStub,
  playersStub,
  seasonGamesStub,
  seasonGames,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  testPlayerListItem,
} from "../../test/stats";

/** Every request msw saw, as `METHOD path?query`, in order. */
let sent: string[] = [];

/**
 * FRONTEND-065: the shell (`routes/AppLayout.tsx`) reads
 * `GET /predictions/model` once per app load, to know whether predictions are
 * available (`features/predictions/available.ts`). That read is the shell's,
 * not this page's, so it is left out of the count: exactly that request, and
 * only the first time it is seen. A second one is counted, and fails the test.
 */
const SHELL_AVAILABILITY_READ = "GET /api/predictions/model";
let shellAvailabilityReadSkipped = false;

function isShellAvailabilityRead(entry: string): boolean {
  if (shellAvailabilityReadSkipped || entry !== SHELL_AVAILABILITY_READ) {
    return false;
  }
  shellAvailabilityReadSkipped = true;
  return true;
}

function record({ request }: { request: Request }): void {
  const url = new URL(request.url);
  const entry = `${request.method} ${url.pathname}${url.search}`;
  if (isShellAvailabilityRead(entry)) return;
  sent.push(entry);
}

beforeEach(() => {
  sent = [];
  shellAvailabilityReadSkipped = false;
  server.events.on("request:start", record);
});

afterEach(() => {
  server.events.removeListener("request:start", record);
});

/** The requests sent from here on, once the screen has gone quiet. */
async function quietAfter(mark: number): Promise<string[]> {
  let last = -1;
  // Quiet: no new request over two settles in a row.
  while (last !== sent.length) {
    last = sent.length;
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
  return sent.slice(mark);
}

function open(path: string, predictions: "on" | "off" = "off") {
  return renderAppAt(path, "anonymous", [
    ...(predictions === "on"
      ? [predictionsOn().handler, ratingsStub().handler]
      : []),
    teamsAre(statsTeams()),
    seasonsStub().handler,
    championStub({ "2023-24": testChampion("2023-24") }).handler,
    standingsStub().handler,
    leadersStub().handler,
    seasonGamesStub({ "2024-25": seasonGames("2024-25", 3) }).handler,
    teamSeasonStub().handler,
    playersStub((q) => (q === "jam" ? [testPlayerListItem()] : [])).handler,
  ]);
}

// FRONTEND-019 changed this wait: it waited on the Leaders region too, which
// Seasons no longer renders. The season level is loaded once its standings
// tables are on screen and the champion has stopped loading.
// FRONTEND-070 (F4) changed it again: every season here (2024-25) has no
// champion, which is now the "Season in progress" line, not a region.
async function seasonLevelLoaded(): Promise<void> {
  const standings = await screen.findByRole("region", { name: "Standings" });
  await within(standings).findAllByRole("table");
  await screen.findByText("Season in progress");
  await waitFor(() =>
    expect(screen.queryByText(/loading the champion/i)).toBeNull(),
  );
}

function conferenceTab(name: string): HTMLElement {
  return within(screen.getByRole("tablist", { name: "Conference" })).getByRole(
    "tab",
    {
      name,
    },
  );
}

function backButton(): HTMLElement {
  return screen.getByRole("button", { name: /^back\b/i });
}

const RATINGS = /^GET \/api\/ratings\/teams\?season=[^&]+$/;
const MODEL = "GET /api/predictions/model";

describe("requests per screen (Baseline c)", () => {
  // FRONTEND-019 changed this count from 7: the leaders left Seasons.
  // FRONTEND-080 changed it from 4: the season's ratings read (a 404 here).
  it("a cold /stats/seasons as a guest makes 5 (before: 4, without the ratings read)", async () => {
    open("/stats/seasons");
    await seasonLevelLoaded();

    const requests = await quietAfter(0);
    expect(requests, requests.join("\n")).toHaveLength(5);
    expect(requests.filter((r) => RATINGS.test(r))).toEqual([
      "GET /api/ratings/teams?season=2024-25",
    ]);
    expect(requests.filter((r) => r.includes("/events/games"))).toEqual([]);
    expect(requests.filter((r) => r.includes("/leaders"))).toEqual([]);
    expect(requests.filter((r) => r.includes("/events/records"))).toEqual([]);
  });

  it("switching to East, West and back to All makes 0", async () => {
    open("/stats/seasons");
    const user = userEvent.setup();
    await seasonLevelLoaded();
    const mark = (await quietAfter(0)).length;

    await user.click(conferenceTab("East"));
    await user.click(conferenceTab("West"));
    await user.click(conferenceTab("All"));
    await seasonLevelLoaded();

    const requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toEqual([]);
  });

  it("opening a team makes 1 (its season), and Back to the season makes 0", async () => {
    open("/stats/seasons");
    const user = userEvent.setup();
    await seasonLevelLoaded();
    let mark = (await quietAfter(0)).length;

    const standings = screen.getByRole("region", { name: "Standings" });
    await user.click(
      within(standings).getByRole("link", { name: new RegExp(CELTICS.name) }),
    );
    await screen.findByRole("heading", { name: new RegExp(CELTICS.name) });

    let requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toHaveLength(1);
    expect(requests[0]).toMatch(
      new RegExp(`/events/teams/${CELTICS.id}/seasons/`),
    );
    mark = sent.length;

    await user.click(backButton());
    await seasonLevelLoaded();

    requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toEqual([]);
  });

  // FRONTEND-019 changed the Back count from 5: the three boards left.
  // FRONTEND-080 changed the cold count from 3: its season's ratings read.
  it("a cold /stats/seasons?team=<id> makes 4, and Back from it makes 2", async () => {
    open(`/stats/seasons?team=${CELTICS.id}`);
    const user = userEvent.setup();
    await screen.findByRole("heading", { name: new RegExp(CELTICS.name) });

    let requests = await quietAfter(0);
    expect(requests, requests.join("\n")).toHaveLength(4);
    expect(requests.filter((r) => RATINGS.test(r))).toHaveLength(1);
    expect(
      requests.filter((r) => /\/events\/teams\/\d+\/seasons\//.test(r)),
    ).toHaveLength(1);
    const mark = sent.length;

    await user.click(backButton());
    await seasonLevelLoaded();

    requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toHaveLength(2);
    expect(requests.filter((r) => /\/champion/.test(r))).toHaveLength(1);
    expect(requests.filter((r) => /\/standings/.test(r))).toHaveLength(1);
    expect(requests.filter((r) => /\/leaders/.test(r))).toEqual([]);
  });

  it("/stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more", async () => {
    open("/stats/players");
    const user = userEvent.setup();
    const box = await screen.findByRole("searchbox", {
      name: "Search players",
    });

    let requests = await quietAfter(0);
    expect(requests, requests.join("\n")).toHaveLength(1);
    expect(requests[0]).toMatch(/\/ratings\/players\?.*scope=current/);

    await user.type(box, "jam");
    await screen.findByRole("link", { name: /LeBron James/ });

    requests = await quietAfter(0);
    expect(requests, requests.join("\n")).toHaveLength(2);
    expect(requests[1]).toMatch(/\/events\/players\?.*q=jam/);
  });
});

describe("the same counts with predictions on (FRONTEND-080)", () => {
  it("a cold /stats/seasons makes 5: the four, and one ratings read for the season shown", async () => {
    open("/stats/seasons", "on");
    await seasonLevelLoaded();

    const requests = await quietAfter(0);
    expect(requests, requests.join("\n")).toHaveLength(5);
    expect(requests.filter((r) => RATINGS.test(r))).toEqual([
      "GET /api/ratings/teams?season=2024-25",
    ]);
    expect(requests.filter((r) => r === MODEL)).toEqual([]);
  });

  it("East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0", async () => {
    open("/stats/seasons", "on");
    const user = userEvent.setup();
    await seasonLevelLoaded();
    let mark = (await quietAfter(0)).length;

    await user.click(conferenceTab("East"));
    await user.click(conferenceTab("West"));
    await user.click(conferenceTab("All"));
    await seasonLevelLoaded();
    let requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toEqual([]);
    mark = sent.length;

    const standings = screen.getByRole("region", { name: "Standings" });
    await user.click(
      within(standings).getByRole("link", { name: new RegExp(CELTICS.name) }),
    );
    await screen.findByRole("heading", { name: new RegExp(CELTICS.name) });
    requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toHaveLength(1);
    expect(requests[0]).toMatch(
      new RegExp(`/events/teams/${CELTICS.id}/seasons/`),
    );
    mark = sent.length;

    await user.click(backButton());
    await seasonLevelLoaded();
    requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toEqual([]);
  });

  it("a cold /stats/seasons?team=<id> makes 4 (with its season's ratings), and Back from it makes 2", async () => {
    open(`/stats/seasons?team=${CELTICS.id}`, "on");
    const user = userEvent.setup();
    await screen.findByRole("heading", { name: new RegExp(CELTICS.name) });

    let requests = await quietAfter(0);
    expect(requests, requests.join("\n")).toHaveLength(4);
    expect(requests.filter((r) => RATINGS.test(r))).toHaveLength(1);
    const mark = sent.length;

    await user.click(backButton());
    await seasonLevelLoaded();

    requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toHaveLength(2);
    expect(requests.filter((r) => /\/champion/.test(r))).toHaveLength(1);
    expect(requests.filter((r) => /\/standings/.test(r))).toHaveLength(1);
    expect(requests.filter((r) => RATINGS.test(r))).toEqual([]);
  });
});

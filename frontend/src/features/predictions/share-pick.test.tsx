/**
 * FRONTEND-068: "Share" on a pick (ADR 0046 item 7). Each non-void row of
 * "Your picks" (`YourPicks.tsx`) gains a link whose visible text is "Share"
 * and whose accessible name is "Share your pick for BOS at MIA" (away at
 * home, as the row's game reads), to
 * `/compose?link=pick&ref=<pick id>&game=<nba_game_id>`, the address built by
 * `features/predictions/postLinks.ts` and parsed by compose's `dataLinkIn`
 * (`pick-link.test.tsx`). It carries `useComposeLinkState()`
 * (`routes/modal-flow.tsx`), as the game page's "Post about this" links do,
 * so compose opens as a dialog over the profile. A void row has no Share: the
 * server refuses a void pick (`pick_void`).
 *
 * Open (locked but unsettled included) and settled rows alike; the parameters
 * are compared as a set (`test/post-about.ts`), so a stray one fails.
 */
import { screen, waitFor, within } from "@testing-library/react";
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
import { OWN_USER_ID, renderAppAt } from "../../test/app-route";
import {
  TEST_ID_TOKEN,
  profileFound,
  teamsAre,
  testProfile,
} from "../../test/auth";
import {
  GONE_GAME,
  LOCKED_NYK_AT_MIA,
  LOST_PHX_AT_NYK,
  MY_PICKS_PAGES,
  NOV_28_NOON,
  OPEN_BOS_AT_MIA,
  OPEN_PHX_AT_NYK_TBD,
  WON_BOS_AT_MIA,
  clockAt,
  myPicksAre,
  picksPage,
  pickGameOf,
  pickTeams,
  recordIs,
  visibleText,
  type MyPickOut,
} from "../../test/my-picks";
import {
  composeAddress,
  composeTarget,
  type ComposeTarget,
} from "../../test/post-about";
import { predictionGameStub, predictionsOn } from "../../test/predictions";
import { createTestQueryClient, renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { YourPicks } from "./YourPicks";

beforeEach(() => {
  clockAt(NOV_28_NOON);
  setTokenProvider(() => TEST_ID_TOKEN);
});

afterEach(() => {
  setTokenProvider(() => null);
  vi.useRealTimers();
});

function addressOf(pick: MyPickOut): ComposeTarget {
  return composeAddress({
    link: "pick",
    ref: pick.id,
    game: pick.nba_game_id,
  });
}

function renderPicks() {
  server.use(predictionsOn().handler, myPicksAre(MY_PICKS_PAGES).handler);
  renderWithProviders(<YourPicks />, {
    route: `/profile/${OWN_USER_ID}`,
    queryClient: createTestQueryClient(),
  });
}

async function region(): Promise<HTMLElement> {
  return screen.findByRole("region", { name: "Your picks" });
}

async function rows(): Promise<HTMLElement[]> {
  const list = await within(await region()).findByRole("list");
  return within(list).getAllByRole("listitem");
}

function shareLinks(root: HTMLElement): HTMLElement[] {
  return within(root).queryAllByRole("link", { name: /^Share\b/ });
}

async function selectSettled(): Promise<void> {
  await userEvent.click(screen.getByRole("tab", { name: "Settled" }));
}

describe("Share on an open row", () => {
  it.each<[string, MyPickOut]>([
    ["BOS at MIA", OPEN_BOS_AT_MIA],
    ["PHX at NYK", OPEN_PHX_AT_NYK_TBD],
    ["NYK at MIA", LOCKED_NYK_AT_MIA],
  ])(
    "is named Share your pick for %s and opens compose with the pick",
    async (game, pick) => {
      renderPicks();
      await rows();

      const link = screen.getByRole("link", {
        name: `Share your pick for ${game}`,
      });
      expect(visibleText(link)).toBe("Share");
      expect(composeTarget(link.getAttribute("href"))).toEqual(addressOf(pick));
    },
  );

  it("is on every open row, one each", async () => {
    renderPicks();

    for (const row of await rows()) expect(shareLinks(row)).toHaveLength(1);
  });
});

describe("Share on a settled row", () => {
  it.each<[string, MyPickOut]>([
    ["BOS at MIA", WON_BOS_AT_MIA],
    ["PHX at NYK", LOST_PHX_AT_NYK],
  ])(
    "is named Share your pick for %s on a won or lost pick",
    async (game, pick) => {
      renderPicks();
      await rows();
      await selectSettled();

      const link = await screen.findByRole("link", {
        name: `Share your pick for ${game}`,
      });
      expect(visibleText(link)).toBe("Share");
      expect(composeTarget(link.getAttribute("href"))).toEqual(addressOf(pick));
    },
  );

  it("is not on a void row", async () => {
    renderPicks();
    await rows();
    await selectSettled();
    await screen.findByText("Lost");

    const all = await rows();
    const voidRow = all.find((row) =>
      (row.textContent ?? "").includes("Postponed, not counted"),
    );
    expect(voidRow, "the void row").toBeDefined();
    expect(shareLinks(voidRow as HTMLElement)).toEqual([]);
    expect(
      all
        .flatMap(shareLinks)
        .map((link) => composeTarget(link.getAttribute("href"))),
    ).toEqual([addressOf(WON_BOS_AT_MIA), addressOf(LOST_PHX_AT_NYK)]);
  });

  it("is not on a void row whose game is gone", async () => {
    server.use(
      predictionsOn().handler,
      myPicksAre({ open: picksPage([]), settled: picksPage([GONE_GAME]) })
        .handler,
    );
    renderWithProviders(<YourPicks />, {
      route: `/profile/${OWN_USER_ID}`,
      queryClient: createTestQueryClient(),
    });
    await region();
    await selectSettled();
    await screen.findByText("Game unavailable");

    expect(shareLinks(await region())).toEqual([]);
  });
});

// The whole app renders, with two lazy pages: more than the default 5 s.
describe("Share opens compose over the profile", { timeout: 20_000 }, () => {
  beforeAll(async () => {
    // Transform the lazy pages once, before any timed `findBy…`.
    await import("../profile/ProfilePage");
    await import("../compose/ComposePage");
  }, 30_000);

  it("as the Compose dialog with the pick attached, the profile underneath", async () => {
    const game = predictionGameStub({
      [OPEN_BOS_AT_MIA.nba_game_id]: pickGameOf(OPEN_BOS_AT_MIA),
    });
    const app = renderAppAt(`/profile/${OWN_USER_ID}`, "member", [
      // The kit's teams give id 1 to no team: the profile's team is Miami.
      profileFound(testProfile({ preferred_team_id: 16 })),
      predictionsOn().handler,
      recordIs().handler,
      myPicksAre().handler,
      game.handler,
      teamsAre(pickTeams()),
    ]);
    const heading = await screen.findByRole(
      "heading",
      { level: 1, name: testProfile().username },
      { timeout: 5000 },
    );
    const link = await screen.findByRole("link", {
      name: "Share your pick for BOS at MIA",
    });

    await userEvent.click(link);

    const dialog = await screen.findByRole(
      "dialog",
      { name: "Compose" },
      { timeout: 5000 },
    );
    const { location } = app.router.state;
    expect(composeTarget(`${location.pathname}${location.search}`)).toEqual(
      addressOf(OPEN_BOS_AT_MIA),
    );
    const state = location.state as {
      composeOpenedInApp?: unknown;
      background?: { pathname?: unknown };
    } | null;
    expect(state?.composeOpenedInApp).toBe(true);
    expect(state?.background?.pathname).toBe(`/profile/${OWN_USER_ID}`);
    expect(
      screen.getByRole("heading", { level: 1, name: testProfile().username }),
    ).toBe(heading);
    const attached = await within(dialog).findByRole(
      "region",
      { name: "Attached pick" },
      { timeout: 5000 },
    );
    await waitFor(() =>
      expect(attached.textContent).toContain("Your pick: Boston Celtics · +14"),
    );
    expect(game.requests.map((request) => request.nbaGameId)).toEqual([
      OPEN_BOS_AT_MIA.nba_game_id,
    ]);
  });
});

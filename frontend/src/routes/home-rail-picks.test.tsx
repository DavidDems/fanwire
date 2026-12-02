/**
 * FRONTEND-068: the home rail's order with "Your picks this week"
 * (`features/predictions/PicksThisWeek.tsx`). `HomeView` lazy-loads the card
 * in its own `Suspense` inside the `<aside>`, after `SearchRail` and before
 * Recent games, so from 76.0625em the rail is the search box, then the card,
 * then Recent games, in the DOM and in Tab order.
 *
 * - FRONTEND-056's order holds with the card in place: "Skip to search" is
 *   still the first Tab stop in `main` and moves focus to the rail's search
 *   box, which precedes the card (`home-rail-skip.test.tsx`, unchanged, pins
 *   the rest with predictions off).
 * - The card mounts only while the rail is: at 1216 px there is no card and
 *   neither of its reads is made.
 *
 * jsdom has no `matchMedia`: `stubViewport` (`test/search.ts`) stands in for
 * it, one per test, restored after. Predictions are on (`predictionsOn`) and
 * the reads signed, so the card renders its links.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setTokenProvider } from "../api/client";
import { renderAppAt } from "../test/app-route";
import { TEST_ID_TOKEN } from "../test/auth";
import { recentGamesAre, testRecentGame } from "../test/games";
import { NOV_28_NOON, clockAt } from "../test/my-picks";
import {
  predictionsOn,
  predictionsSettled,
  predictionsStub,
  testPick,
  testPredictionGame,
  type PredictionsStub,
} from "../test/predictions";
import { leaderboardIs, type LeaderboardStub } from "../test/rankings";
import { stubViewport, type ViewportStub } from "../test/search";

const CARD = "Your picks this week";
const BOX_NAME = "Search accounts and posts";
const WIDE = 1280;
const NARROW = 1216;

/** The whole app renders, and the card is a lazy chunk: more than the default 5 s. */
const WHOLE_APP_TIMEOUT = 20_000;

let viewport: ViewportStub | null = null;

beforeEach(() => {
  clockAt(NOV_28_NOON);
  setTokenProvider(() => TEST_ID_TOKEN);
});

afterEach(() => {
  viewport?.restore();
  viewport = null;
  setTokenProvider(() => null);
  vi.useRealTimers();
});

function weekIs(): PredictionsStub {
  return predictionsStub("get", "*/predictions/games", () =>
    HttpResponse.json({
      games: [
        testPredictionGame({
          nba_game_id: 22600301,
          lock_at: "2026-11-29T00:30:00Z",
          state: "open",
          my_pick: testPick({
            id: 9105,
            nba_game_id: 22600301,
            side: "away",
            picked_team_id: 2,
          }),
        }),
      ],
    }),
  );
}

interface Home {
  week: PredictionsStub;
  board: LeaderboardStub;
  queryClient: ReturnType<typeof renderAppAt>["queryClient"];
}

function openHome(width: number): Home {
  viewport = stubViewport(width);
  const week = weekIs();
  const board = leaderboardIs();
  const app = renderAppAt("/", "member", [
    recentGamesAre([testRecentGame()]),
    predictionsOn().handler,
    week.handler,
    board.handler,
  ]);
  return { week, board, queryClient: app.queryClient };
}

function precedes(a: Node, b: Node): boolean {
  return Boolean(
    a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

async function rail(): Promise<HTMLElement> {
  return screen.findByRole("complementary", {}, { timeout: 5000 });
}

/** The rail with all three parts on screen: box, card (answered), Recent games. */
async function fullRail() {
  const aside = await rail();
  const box = await within(aside).findByRole("searchbox", { name: BOX_NAME });
  const card = await within(aside).findByRole(
    "region",
    { name: CARD },
    { timeout: 5000 },
  );
  await within(card).findByRole("link", { name: "All your picks" });
  const recentHeading = await within(aside).findByRole(
    "heading",
    { level: 2, name: "Recent games" },
    { timeout: 5000 },
  );
  const recent = recentHeading.closest("section") ?? recentHeading;
  await waitFor(() =>
    expect(
      within(recent as HTMLElement).queryAllByRole("link").length,
    ).toBeGreaterThan(0),
  );
  return { aside, box, card, recent: recent as HTMLElement };
}

describe(
  "the rail with the card, from 76.0625em",
  { timeout: WHOLE_APP_TIMEOUT },
  () => {
    it("holds the search box, then the card, then Recent games, in the DOM", async () => {
      openHome(WIDE);

      const { aside, box, card, recent } = await fullRail();

      expect(aside).toContainElement(card);
      expect(precedes(box, card), "the box precedes the card").toBe(true);
      expect(precedes(card, recent), "the card precedes Recent games").toBe(
        true,
      );
      expect(card.contains(recent)).toBe(false);
      expect(recent.contains(card)).toBe(false);
    });

    it("is in that order for Tab too: the box, the card's links, then Recent games", async () => {
      const user = userEvent.setup();
      openHome(WIDE);
      const { aside, box, card, recent } = await fullRail();

      box.focus();
      const stops: HTMLElement[] = [];
      for (let index = 0; index < 30; index += 1) {
        await user.tab();
        const focused = document.activeElement as HTMLElement;
        if (!aside.contains(focused)) break;
        stops.push(focused);
      }

      const firstInCard = stops.findIndex((stop) => card.contains(stop));
      const firstInRecent = stops.findIndex((stop) => recent.contains(stop));
      const lastInCard =
        stops.length -
        1 -
        [...stops].reverse().findIndex((stop) => card.contains(stop));
      expect(firstInCard, "Tab reaches the card").toBeGreaterThanOrEqual(0);
      expect(firstInRecent, "Tab reaches Recent games").toBeGreaterThanOrEqual(
        0,
      );
      expect(lastInCard).toBeLessThan(firstInRecent);
    });

    it("keeps Skip to search the first Tab stop in main, landing on the box before the card", async () => {
      const user = userEvent.setup();
      openHome(WIDE);
      const { box, card } = await fullRail();

      screen.getByRole("link", { name: "Skip to content" }).focus();
      await user.keyboard("{Enter}");
      expect(document.activeElement).toBe(screen.getByRole("main"));
      await user.tab();
      const skip = screen.getByRole("link", { name: "Skip to search" });
      expect(document.activeElement).toBe(skip);
      expect(precedes(skip, card)).toBe(true);

      await user.keyboard("{Enter}");

      expect(document.activeElement).toBe(box);
    });
  },
);

describe("below 76.0625em", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("at 1216 px there is no card and neither of its reads is made", async () => {
    const { week, board, queryClient } = openHome(NARROW);

    await screen.findByRole("heading", { level: 1, name: "Feed" });
    await predictionsSettled(queryClient, () => 1);

    expect(screen.queryByRole("complementary")).toBeNull();
    expect(screen.queryByRole("region", { name: CARD })).toBeNull();
    expect(week.requests).toEqual([]);
    expect(board.requests).toEqual([]);
  });
});

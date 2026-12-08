/**
 * FRONTEND-069 (UI review F1): the standalone text links that end with a
 * `LinkChevron`.
 *
 * `base.css` no longer underlines a link (`styles/links.test.ts`), so these
 * text actions, each leading to another view and standing alone, carry the
 * shared chevron after their text to make the link evident:
 *
 * - a record card's "View all" (`RecordsLevel.tsx`, through `LevelLink`);
 * - a leader card's "View all" button (`Leaders.tsx`);
 * - "How accurate is this?" (`GameForecast.tsx`), its " →" text gone;
 * - "Sign in to pick" (`PickControl.tsx`'s `SignInToPick`);
 * - "Sign in to reply" (`ThreadModal.tsx`);
 * - the rail card's "Rankings" and "All your picks" (`PicksThisWeek.tsx`);
 * - the search rail's "Show all" (`SearchRail.tsx`);
 * - "Back to the feed" (`GamePage.tsx`'s not-found page);
 * - "Search for a player" (`PlayerPage.tsx`'s not-found page).
 *
 * For each: its accessible name is what it was (the chevron is
 * `aria-hidden`, so it adds nothing), and it holds exactly one
 * `svg[aria-hidden="true"]`, after its text. How the chevron looks is
 * `LinkChevron.test.tsx`'s; that the link has no underline is
 * `styles/links.test.ts`'s and the Director's browser pass.
 */
import { screen, within } from "@testing-library/react";
import { HttpResponse } from "msw";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { setTokenProvider } from "../../api/client";
import { SignInToPick } from "../../features/predictions/PickControl";
import { GameForecast } from "../../features/predictions/GameForecast";
import { OWN_USER_ID, renderAppAt } from "../../test/app-route";
import { TEST_ID_TOKEN } from "../../test/auth";
import { gamesAre } from "../../test/compose";
import {
  feedPage,
  feedStub,
  testAuthor,
  testPostView,
  threadView,
} from "../../test/feed";
import {
  TEST_AWAY_TEAM,
  TEST_HOME_TEAM,
  recentGamesAre,
} from "../../test/games";
import { COMPLETE_SEASON } from "../../test/leader-boards";
import { NOV_28_NOON, clockAt } from "../../test/my-picks";
import {
  GAME_PAGE_GAME_ID,
  predictionGameStub,
  predictionsOn,
  predictionsStub,
} from "../../test/predictions";
import { leaderboardIs } from "../../test/rankings";
import { findCards, openRecords, viewAll } from "../../test/records-screen";
import { renderWithProviders } from "../../test/render";
import {
  accountsPage,
  accountsStub,
  postsPage,
  postsStub,
  stubViewport,
  testAccount,
  type ViewportStub,
} from "../../test/search";
import { server } from "../../test/server";
import { threadServer } from "../../test/thread";

/** The whole app renders, and most of these are lazy chunks. */
const WHOLE_APP_TIMEOUT = 20_000;
const FIND = { timeout: 5000 };

// Warm the lazy Records chunk outside any test, as the records files do.
beforeAll(async () => {
  await import("../../features/stats/RecordsTab");
}, 30_000);

let viewport: ViewportStub | null = null;

afterEach(() => {
  viewport?.restore();
  viewport = null;
  setTokenProvider(() => null);
  vi.useRealTimers();
});

/** Whitespace collapsed. */
function norm(value: string | null | undefined): string {
  return (value ?? "").replace(/\s+/g, " ").trim();
}

/**
 * The link (or button) is named `name`, as before, and ends with exactly one
 * hidden svg: the chevron, after every piece of its text.
 */
function expectChevronLink(control: HTMLElement, name: string | RegExp): void {
  expect(control).toHaveAccessibleName(name);
  const hidden = control.querySelectorAll('svg[aria-hidden="true"]');
  expect(hidden, `${norm(control.textContent)}: one hidden svg`).toHaveLength(
    1,
  );
  expect(control.querySelectorAll("svg")).toHaveLength(1);

  const svg = hidden[0];
  const walker = document.createTreeWalker(control, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    if (norm(node.textContent) === "") continue;
    expect(
      Boolean(
        node.compareDocumentPosition(svg) & Node.DOCUMENT_POSITION_FOLLOWING,
      ),
      `the chevron follows "${norm(node.textContent)}"`,
    ).toBe(true);
  }
}

describe("stats", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("a record card's View all ends with the chevron, named View all: <title>", async () => {
    openRecords();

    const cards = await findCards("top");
    expect(cards.length).toBeGreaterThan(0);
    for (const card of cards) {
      const title = norm(
        within(card).getByRole("heading", { level: 3 }).textContent,
      );
      const link = viewAll(card);
      expect(norm(link.textContent)).toBe("View all");
      expectChevronLink(link, `View all: ${title}`);
    }
  });

  it("a leader card's View all button ends with the chevron, named View all <board> leaders", async () => {
    openRecords(`/stats/records?view=seasonal&season=${COMPLETE_SEASON}`);

    const buttons = await screen.findAllByRole(
      "button",
      { name: /^View all .+ leaders$/ },
      FIND,
    );
    expect(buttons.length).toBeGreaterThan(0);
    for (const button of buttons) {
      expect(norm(button.textContent)).toBe("View all");
      expectChevronLink(button, /^View all .+ leaders$/);
    }
  });
});

describe("predictions", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("How accurate is this? ends with the chevron, not a text arrow", async () => {
    const stub = predictionGameStub();
    server.use(stub.handler);
    renderWithProviders(
      <GameForecast
        nbaGameId={GAME_PAGE_GAME_ID}
        home={TEST_HOME_TEAM}
        away={TEST_AWAY_TEAM}
      />,
    );

    const link = await screen.findByRole(
      "link",
      { name: "How accurate is this?" },
      FIND,
    );
    expect(link).toHaveAttribute("href", "/predictions/model");
    expect(link.textContent ?? "").not.toMatch(/→/);
    expect(norm(link.textContent)).toBe("How accurate is this?");
    expectChevronLink(link, "How accurate is this?");
  });

  it("Sign in to pick ends with the chevron", () => {
    renderWithProviders(<SignInToPick />, { route: "/schedule" });

    const link = screen.getByRole("link", { name: "Sign in to pick" });
    expect(link).toHaveAttribute("href", "/sign-in");
    expectChevronLink(link, "Sign in to pick");
  });

  it("the rail card's Rankings and All your picks end with the chevron", async () => {
    viewport = stubViewport(1280);
    setTokenProvider(() => TEST_ID_TOKEN);
    clockAt(NOV_28_NOON);
    renderAppAt("/", "member", [
      recentGamesAre([]),
      predictionsOn().handler,
      predictionsStub("get", "*/predictions/games", () =>
        HttpResponse.json({ games: [] }),
      ).handler,
      leaderboardIs().handler,
    ]);

    const rail = await screen.findByRole("complementary", {}, FIND);
    const card = await within(rail).findByRole(
      "region",
      { name: "Your picks this week" },
      FIND,
    );
    const rankings = await within(card).findByRole(
      "link",
      { name: "Rankings" },
      FIND,
    );
    expect(rankings).toHaveAttribute("href", "/rankings");
    expectChevronLink(rankings, "Rankings");

    const all = within(card).getByRole("link", { name: "All your picks" });
    expect(all).toHaveAttribute("href", `/profile/${OWN_USER_ID}#picks`);
    expectChevronLink(all, "All your picks");
  });
});

describe("thread and search", { timeout: WHOLE_APP_TIMEOUT }, () => {
  it("Sign in to reply ends with the chevron", async () => {
    const root = testPostView({
      id: 101,
      text: "Raptors in six",
      author: testAuthor({ id: 11, username: "courtside11" }),
    });
    renderAppAt("/posts/101", "anonymous", [
      feedStub([feedPage([root], null)]).handler,
      threadServer([threadView(root, [])]).handler,
      gamesAre(),
    ]);

    const dialog = await screen.findByRole("dialog", { name: "Thread" }, FIND);
    const link = await within(dialog).findByRole(
      "link",
      { name: "Sign in to reply" },
      FIND,
    );
    expectChevronLink(link, "Sign in to reply");
  });

  it("the search rail's Show all ends with the chevron, named for its section", async () => {
    viewport = stubViewport(1280);
    renderAppAt("/?q=raptors", "anonymous", [
      feedStub([feedPage([], null)]).handler,
      accountsStub({
        0: accountsPage([testAccount({ id: 40, username: "fan40" })]),
      }).handler,
      postsStub({
        0: postsPage([testPostView({ id: 300, text: "Result post" })]),
      }).handler,
      recentGamesAre([]),
    ]);

    for (const noun of ["accounts", "posts"]) {
      const link = await screen.findByRole(
        "link",
        { name: `Show all ${noun}` },
        FIND,
      );
      expect(link).toHaveAttribute("href", "/search?q=raptors");
      expect(norm(link.textContent)).toBe("Show all");
      expectChevronLink(link, `Show all ${noun}`);
    }
  });
});

describe(
  "the not-found pages' way back",
  { timeout: WHOLE_APP_TIMEOUT },
  () => {
    it("Back to the feed (an unknown game) ends with the chevron", async () => {
      renderAppAt("/games/not-a-number", "anonymous");

      await screen.findByRole(
        "heading",
        { level: 1, name: /game not found/i },
        FIND,
      );
      const link = screen.getByRole("link", { name: "Back to the feed" });
      expect(link).toHaveAttribute("href", "/");
      expectChevronLink(link, "Back to the feed");
    });

    it("Search for a player (an unknown player) ends with the chevron", async () => {
      renderAppAt("/players/not-a-number", "anonymous");

      await screen.findByRole(
        "heading",
        { level: 1, name: /player not found/i },
        FIND,
      );
      const link = screen.getByRole("link", { name: "Search for a player" });
      expect(link).toHaveAttribute("href", "/stats/players");
      expectChevronLink(link, "Search for a player");
    });
  },
);

/**
 * FRONTEND-072 (UI review F12): Records > Seasonal shows six leader boards by
 * default, and "More leaders (5)" shows the rest in place. Through the real
 * route table, as a guest; the data is `test/leader-boards.ts`'s.
 *
 * The interface this file pins:
 *
 * - **By default** six cards, titled, in order: Points per game, Rebounds
 *   per game, Assists per game, Steals per game, Blocks per game,
 *   Three-point % (`DEFAULT_BOARDS`), for a complete season and for one in
 *   progress alike.
 * - **Under them** one `button` (FRONTEND-070's `ExpandToggle`) reading
 *   "More leaders (<n>)", n the other boards present in the answer (5 for
 *   the full answer), with `aria-expanded` false and `aria-controls` naming
 *   an element that holds the cards.
 * - **Pressed**, it reads "Fewer leaders", `aria-expanded` true, keeps focus,
 *   and the page shows all eleven cards: the six, then Field goals made per
 *   game, Threes made per game, Field goal %, Field goals attempted per game
 *   and Threes attempted per game (`MORE_BOARDS`, EVENTS-017's order).
 *   Pressed again, the six.
 * - **No request**: the season's one `GET .../leader-boards?limit=10` is the
 *   only leaders read, whatever the toggle does.
 */
import { waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";

import nav from "../../components/stats-nav/StatsNav.module.css";
import {
  COMPLETE_SEASON,
  DEFAULT_BOARDS,
  IN_PROGRESS_SEASON,
  MORE_BOARDS,
  testLeaderBoards,
  type BoardStat,
} from "../../test/leader-boards";
import { norm, openRecords, panelOf, viewBar } from "../../test/records-screen";
import { server } from "../../test/server";

// As the other records files: warm the lazy Records chunk outside any test.
beforeAll(async () => {
  await import("./RecordsTab");
}, 30_000);

/** Every request msw saw, as `METHOD path?query`, in order. */
let sent: string[] = [];

function record({ request }: { request: Request }): void {
  const url = new URL(request.url);
  sent.push(`${request.method} ${url.pathname}${url.search}`);
}

beforeEach(() => {
  sent = [];
  server.events.on("request:start", record);
});

afterEach(() => {
  server.events.removeListener("request:start", record);
});

/** The requests sent from `mark` on, once the screen has gone quiet. */
async function quietAfter(mark: number): Promise<string[]> {
  let last = -1;
  while (last !== sent.length) {
    last = sent.length;
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
  return sent.slice(mark);
}

const seasonalAt = (season: string) =>
  `/stats/records?view=seasonal&season=${season}`;

const DEFAULT_TITLES = DEFAULT_BOARDS.map((board) => board.title);
const ALL_TITLES = [...DEFAULT_BOARDS, ...MORE_BOARDS].map(
  (board) => board.title,
);

/** The Seasonal panel's leader cards, outside any dialog, in page order. */
function shownCards(): HTMLElement[] {
  return [
    ...panelOf(viewBar()).querySelectorAll<HTMLElement>(`.${nav.cards} > li`),
  ].filter((card) => card.closest("dialog") === null);
}

function shownTitles(): string[] {
  return shownCards().map((card) =>
    norm(within(card).queryByRole("heading", { level: 3 })?.textContent),
  );
}

async function titlesAre(titles: string[]): Promise<void> {
  await waitFor(() => expect(shownTitles()).toEqual(titles), {
    timeout: 3000,
  });
}

function moreLeaders(): HTMLElement {
  return within(panelOf(viewBar())).getByRole("button", {
    name: /^(More leaders \(\d+\)|Fewer leaders)$/,
  });
}

function expectControlsCards(toggle: HTMLElement): void {
  const id = toggle.getAttribute("aria-controls") ?? "";
  expect(id, "aria-controls").not.toBe("");
  const target = document.getElementById(id);
  expect(target, `#${id} exists`).not.toBeNull();
  for (const card of shownCards())
    expect(
      target?.contains(card),
      `#${id} holds the card ${norm(card.textContent).slice(0, 40)}`,
    ).toBe(true);
}

// --------------------------------------------------------- the default six

describe("the default leader boards", () => {
  it("a complete season shows six boards in F12's order, then More leaders (5)", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    await titlesAre(DEFAULT_TITLES);
    const toggle = moreLeaders();
    expect(toggle.tagName).toBe("BUTTON");
    expect(norm(toggle.textContent)).toBe("More leaders (5)");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expectControlsCards(toggle);
    const cards = shownCards();
    expect(
      cards[cards.length - 1].compareDocumentPosition(toggle) &
        Node.DOCUMENT_POSITION_FOLLOWING,
      "the toggle is under the cards",
    ).toBeTruthy();
  });

  it("a season in progress shows the same six by default", async () => {
    openRecords(seasonalAt(IN_PROGRESS_SEASON));

    await titlesAre(DEFAULT_TITLES);
    expect(norm(moreLeaders().textContent)).toBe("More leaders (5)");
  });

  it("counts the other boards present in the answer, not a constant", async () => {
    const missing: BoardStat[] = ["threes", "field_goals_attempted"];
    openRecords(seasonalAt(COMPLETE_SEASON), {
      leaderBoards: (season) => {
        const answer = testLeaderBoards(season);
        return {
          ...answer,
          boards: answer.boards.filter(
            (board) => !missing.includes(board.stat),
          ),
        };
      },
    });

    await titlesAre(DEFAULT_TITLES);
    expect(norm(moreLeaders().textContent)).toBe("More leaders (3)");
  });
});

// ------------------------------------------------------------- expanded

describe("More leaders", () => {
  it("shows the other five in place, in EVENTS-017's order, and reads Fewer leaders", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));
    const user = userEvent.setup();
    await titlesAre(DEFAULT_TITLES);
    const toggle = moreLeaders();

    await user.click(toggle);

    await titlesAre(ALL_TITLES);
    expect(moreLeaders()).toBe(toggle);
    expect(norm(toggle.textContent)).toBe("Fewer leaders");
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveFocus();
    expectControlsCards(toggle);
  });

  it("pressed again, the six", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));
    const user = userEvent.setup();
    await titlesAre(DEFAULT_TITLES);

    await user.click(moreLeaders());
    await titlesAre(ALL_TITLES);
    await user.click(moreLeaders());

    await titlesAre(DEFAULT_TITLES);
    expect(norm(moreLeaders().textContent)).toBe("More leaders (5)");
    expect(moreLeaders()).toHaveAttribute("aria-expanded", "false");
  });

  it("makes no request: the season's single leader-boards read is all", async () => {
    const { stubs } = openRecords(seasonalAt(COMPLETE_SEASON));
    const user = userEvent.setup();
    await titlesAre(DEFAULT_TITLES);
    await quietAfter(0);
    const mark = sent.length;

    await user.click(moreLeaders());
    await titlesAre(ALL_TITLES);
    await user.click(moreLeaders());
    await titlesAre(DEFAULT_TITLES);

    const requests = await quietAfter(mark);
    expect(requests, requests.join("\n")).toEqual([]);
    expect(stubs.leaderBoards.requests.map((r) => r.path.season)).toEqual([
      COMPLETE_SEASON,
    ]);
    expect(stubs.leaderBoards.requests[0].query.get("limit")).toBe("10");
    expect(stubs.leaders.requests).toEqual([]);
  });
});

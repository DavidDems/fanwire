/**
 * FRONTEND-017 criteria 3, 4 and 5 (the player page's half): "Post about
 * this" on the player's career, `/players/<id>`.
 *
 * Through the real route table (`renderAppAt`), as `PlayerPage.test.tsx`
 * does; the end-to-end test follows the link into the real `/compose` route
 * and `FRONTEND-013`'s parser. Nothing here imports the page or the composer.
 *
 * FRONTEND-073 (the human's item 7) changed this: the Career and Seasons
 * tables are gone. The link's place is the Stats table's "Career" row (the
 * `section` headed "Stats"), scope `regular`; the playoffs scope goes with
 * the playoffs row, to FRONTEND-081's "See all".
 *
 * The interface this file pins:
 *
 * - **One, on the Career row.** In the Stats table, the row headed "Career"
 *   holds exactly one /post about/i link, to
 *   `/compose?link=player_career&ref=<player id>&scope=regular`, and the
 *   table holds no other. Its accessible name names the player and their
 *   career.
 * - **Only with games.** A player with no regular-season games has no Stats
 *   table ("No regular-season games") and no link.
 * - **Signed out**, there is none.
 * - **Deactivated** (`FRONTEND-012`): a signed-in account its owner
 *   deactivated browses as a guest, so there is none either.
 * - Addresses are compared as a path and a set of parameters
 *   (`src/test/post-about.ts`).
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { deactivatedShown } from "../../test/account";
import { renderAppAt, type Visitor } from "../../test/app-route";
import { attachServer, summaryShown, textOf } from "../../test/attach";
import {
  expectSpaceOutsideHiddenText,
  composeLinks,
  composeTarget,
  playerCareerAddress,
  postAboutLinks,
  signedInShown,
  signedOutShown,
} from "../../test/post-about";
import {
  testPlayerDetail,
  testStatLine,
  type PlayerDetailOut,
} from "../../test/stats";
import { bodyRows } from "../../test/tables";

const LEBRON = testPlayerDetail();

function main(): HTMLElement {
  return screen.getByRole("main");
}

async function openPlayer(as: Visitor, player: PlayerDetailOut = LEBRON) {
  const { handlers } = attachServer({ career: player });
  const rendered = renderAppAt(`/players/${player.id}`, as, handlers);
  await screen.findByRole("heading", { level: 1, name: "LeBron James" });
  if (as === "anonymous") await signedOutShown();
  else if (as === "deactivated") await deactivatedShown();
  else await signedInShown();
  return { router: rendered.router, user: userEvent.setup() };
}

async function statsSection(): Promise<HTMLElement> {
  const heading = await within(main()).findByRole("heading", {
    level: 2,
    name: "Stats",
  });
  const found = heading.closest("section");
  if (found === null) throw new Error("the Stats heading heads no section");
  return found;
}

async function statsTable(): Promise<HTMLTableElement> {
  const table = (await statsSection()).querySelector("table");
  if (table === null) throw new Error("no table in Stats");
  return table;
}

async function careerRow(): Promise<HTMLElement> {
  const row = bodyRows(await statsTable()).find(
    (candidate) =>
      (candidate.querySelector('th[scope="row"]')?.textContent ?? "").trim() ===
      "Career",
  );
  if (row === undefined) throw new Error("no Career row");
  return row;
}

describe("the Career row: a 'Post about this' link, signed in", () => {
  it("links to scope=regular", async () => {
    await openPlayer("member");
    const career = await careerRow();

    const links = postAboutLinks(career);
    expect(links).toHaveLength(1);
    expect(composeTarget(links[0].getAttribute("href"))).toEqual(
      playerCareerAddress(LEBRON.id, "regular"),
    );
    expect(composeLinks(career)).toHaveLength(1);
  });

  it("names whose career it is", async () => {
    await openPlayer("member");
    const [link] = postAboutLinks(await careerRow());

    expect(link).toHaveAccessibleName(/LeBron James/);
    expect(link).toHaveAccessibleName(/career/i);
    expectSpaceOutsideHiddenText(link);
  });

  it("is the only compose link on the page, and none is about the playoffs", async () => {
    await openPlayer("member");
    await careerRow();

    expect(composeLinks(await statsTable())).toHaveLength(1);
    expect(composeLinks(main())).toHaveLength(1);
    const scopes = composeLinks(main()).flatMap((link) =>
      composeTarget(link.getAttribute("href"))
        .params.filter(([key]) => key === "scope")
        .map(([, value]) => value),
    );
    expect(scopes).toEqual(["regular"]);
  });
});

describe("no regular-season games, no link", () => {
  it("shows no Stats table and no compose link", async () => {
    await openPlayer(
      "member",
      testPlayerDetail({ career_regular: testStatLine({ games_played: 0 }) }),
    );
    const stats = await statsSection();

    expect(stats.textContent).toContain("No regular-season games");
    expect(composeLinks(main())).toEqual([]);
    expect(postAboutLinks(main())).toEqual([]);
  });
});

describe("signed out, the player page offers none of these links", () => {
  it("shows no link to compose", async () => {
    await openPlayer("anonymous");

    // The page is otherwise there.
    expect(await careerRow()).toBeInTheDocument();
    expect(composeLinks(main())).toEqual([]);
    expect(postAboutLinks(main())).toEqual([]);
  });
});

describe("a deactivated account, the player page offers none of these links (FRONTEND-012)", () => {
  it("shows no link to compose, as for a guest", async () => {
    await openPlayer("deactivated");

    expect(await careerRow()).toBeInTheDocument();
    expect(composeLinks(main())).toEqual([]);
    expect(postAboutLinks(main())).toEqual([]);
  });
});

describe("following the link lands on /compose with that career attached", () => {
  it("opens compose with the regular season's summary", async () => {
    const { router, user } = await openPlayer("member");
    const [link] = postAboutLinks(await careerRow());
    expect(link).toBeDefined();

    await user.click(link);

    await waitFor(() =>
      expect(router.state.location.pathname).toBe("/compose"),
    );
    expect(
      composeTarget(
        `${router.state.location.pathname}${router.state.location.search}`,
      ),
    ).toEqual(playerCareerAddress(LEBRON.id, "regular"));
    await screen.findByRole("heading", { name: /^compose$/i });
    const summary = textOf(await summaryShown());
    expect(summary).toMatch(/LeBron James/);
    expect(summary).toMatch(/regular/i);
    expect(summary).toMatch(/1,?492/);
  });
});

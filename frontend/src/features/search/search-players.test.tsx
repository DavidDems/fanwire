/**
 * FRONTEND-079 (UI review F26): players on Search.
 *
 * `/search?q=` gains a "Players" section above Accounts, read from the same
 * player search the Stats tab calls (`GET /events/players?q=`, through
 * `playerSearchKey(q)` and `fetchPlayersPage` from `api/stats.ts`), so the two
 * share one cache entry.
 *
 * The interface this file pins, through the real route table:
 *
 * - For a non-empty `q`: the bar, then a region named by an h2 "Players",
 *   then "Accounts", then "Posts".
 * - The first three players of the answer, in the API's order, each a
 *   `StatRow` list item (`StatRow.module.css`'s `.item`) whose one control is
 *   a link named by the player's full name to `/players/<id>`, with the muted
 *   line (position · team · seasons) in the row, outside the link.
 * - Under the rows, when anything matches, a link named "All players matching
 *   “<q>”" to `/stats/players?q=<q>` (URL-encoded), ending in the shared
 *   chevron (an `aria-hidden` svg after its text). Following it lands on
 *   Stats › Players with the box holding the query and the results shown,
 *   with no second request: one `GET /events/players` per query, shared.
 * - "Searching players…" while pending; the alert "We could not search
 *   players just now. Please try again." on failure; "No players match
 *   “<q>”." when nothing matches, with no "All players" link.
 * - An empty `q`: no Players section and no request.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http } from "msw";
import { describe, expect, it } from "vitest";

import rowStyles from "../../components/ui/StatRow.module.css";
import { renderAppAt } from "../../test/app-route";
import {
  accountsPage,
  accountsStub,
  postsPage,
  postsStub,
  testAccount,
} from "../../test/search";
import {
  playersStub,
  testPlayerListItem,
  type PlayerListItemOut,
} from "../../test/stats";

const Q = "curry";

const STEPHEN = testPlayerListItem({
  id: 201939,
  first_name: "Stephen",
  last_name: "Curry",
  position: "G",
  jersey: "30",
  first_season: "2009-10",
  last_season: "2024-25",
  latest_team_abbreviation: "GSW",
});
const SETH = testPlayerListItem({
  id: 203552,
  first_name: "Seth",
  last_name: "Curry",
  position: "G",
  jersey: "30",
  first_season: "2013-14",
  last_season: "2024-25",
  latest_team_abbreviation: "CHA",
});
const DELL = testPlayerListItem({
  id: 209,
  first_name: "Dell",
  last_name: "Curry",
  position: "G",
  jersey: "30",
  first_season: "1986-87",
  last_season: "2001-02",
  latest_team_abbreviation: "TOR",
});
const EDDY = testPlayerListItem({
  id: 2031,
  first_name: "Eddy",
  last_name: "Curry",
  position: "C",
  jersey: "2",
  first_season: "2001-02",
  last_season: "2012-13",
  latest_team_abbreviation: "DAL",
});
const JR = testPlayerListItem({
  id: 1907,
  first_name: "JR",
  last_name: "Curry",
  position: "F",
  jersey: "5",
  first_season: "2003-04",
  last_season: "2003-04",
  latest_team_abbreviation: "LAC",
});

const CURRYS: PlayerListItemOut[] = [STEPHEN, SETH, DELL, EDDY, JR];

/** A query that needs encoding in an address: a space and an ampersand. */
const ODD_Q = "curry & co";

function answer(q: string | null): PlayerListItemOut[] {
  if (q === Q) return CURRYS;
  if (q === ODD_Q) return [STEPHEN];
  return [];
}

function openSearch(path: string, players = playersStub(answer)) {
  const app = renderAppAt(path, "anonymous", [
    players.handler,
    accountsStub({
      0: accountsPage([testAccount({ id: 41, username: "curryfan41" })]),
    }).handler,
    postsStub({ 0: postsPage([], null) }).handler,
  ]);
  return { ...app, players };
}

function playersRegion(): Promise<HTMLElement> {
  return screen.findByRole("region", { name: "Players" });
}

function requestsFor(
  players: ReturnType<typeof playersStub>,
  q: string,
): number {
  return players.requests.filter((r) => r.query.get("q") === q).length;
}

function precedes(first: Node, second: Node): boolean {
  return Boolean(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

/** Rows of the Players region, once the first player shows. */
async function rows(): Promise<HTMLElement[]> {
  const region = await playersRegion();
  await within(region).findByRole("link", { name: "Stephen Curry" });
  return within(region)
    .getAllByRole("listitem")
    .filter((item) => item.classList.contains(rowStyles.item));
}

describe("the Players section on /search", () => {
  it("comes after the bar and before Accounts and Posts, named by an h2", async () => {
    openSearch(`/search?q=${Q}`);

    const players = await playersRegion();
    const accounts = await screen.findByRole("region", { name: "Accounts" });
    const posts = await screen.findByRole("region", { name: "Posts" });
    const bar = screen.getByRole("searchbox", {
      name: "Search accounts and posts",
    });

    expect(
      within(players).getByRole("heading", { level: 2, name: "Players" }),
    ).toBeInTheDocument();
    expect(precedes(bar, players)).toBe(true);
    expect(precedes(players, accounts)).toBe(true);
    expect(precedes(accounts, posts)).toBe(true);
  });

  it("shows the first three players of a five-player answer, in order", async () => {
    openSearch(`/search?q=${Q}`);

    const items = await rows();

    expect(items).toHaveLength(3);
    const region = await playersRegion();
    expect(
      within(region).queryByRole("link", { name: "Eddy Curry" }),
    ).not.toBeInTheDocument();
    expect(
      within(region).queryByRole("link", { name: "JR Curry" }),
    ).not.toBeInTheDocument();
  });

  it("makes each row one link, named by the player, to the player's page", async () => {
    openSearch(`/search?q=${Q}`);

    const items = await rows();

    const links = items.map((item) => within(item).getAllByRole("link"));
    expect(links.map((found) => found.length)).toEqual([1, 1, 1]);
    expect(links.map(([link]) => link.getAttribute("href"))).toEqual([
      `/players/${STEPHEN.id}`,
      `/players/${SETH.id}`,
      `/players/${DELL.id}`,
    ]);
    expect(links[0][0]).toHaveAccessibleName("Stephen Curry");
    expect(links[1][0]).toHaveAccessibleName("Seth Curry");
    expect(links[2][0]).toHaveAccessibleName("Dell Curry");
    for (const item of items)
      expect(within(item).queryAllByRole("button")).toHaveLength(0);
  });

  it("keeps the muted line in the row, outside the link", async () => {
    openSearch(`/search?q=${Q}`);

    const [stephen] = await rows();
    const [link] = within(stephen).getAllByRole("link");

    const detail = stephen.querySelector(`.${rowStyles.detail}`);
    expect(detail).not.toBeNull();
    expect((detail?.textContent ?? "").trim()).toBe(
      "G · GSW · 2009-10 to 2024-25",
    );
    expect(link.contains(detail)).toBe(false);
    expect(detail?.contains(link)).toBe(false);
  });

  it("ends with a link to all players matching the query, on Stats › Players", async () => {
    openSearch(`/search?q=${Q}`);
    await rows();
    const region = await playersRegion();

    const all = within(region).getByRole("link", {
      name: "All players matching “curry”",
    });
    expect(all.getAttribute("href")).toBe("/stats/players?q=curry");
    // The shared chevron, after the text.
    const chevron = all.querySelector('svg[aria-hidden="true"]');
    expect(chevron).not.toBeNull();
    expect(all.lastElementChild).toBe(chevron);
    // Under the rows.
    const [first] = await rows();
    expect(precedes(first, all)).toBe(true);
  });

  it("encodes the query in that link's address", async () => {
    openSearch(`/search?q=${encodeURIComponent(ODD_Q)}`);
    const region = await playersRegion();

    const all = await within(region).findByRole("link", {
      name: `All players matching “${ODD_Q}”`,
    });
    const href = all.getAttribute("href") ?? "";
    expect(href.startsWith("/stats/players?")).toBe(true);
    // Encoded, not pasted: the raw `&` and space would split or break it.
    expect(href).not.toContain(ODD_Q);
    const url = new URL(href, "https://fanwire.test");
    expect(url.pathname).toBe("/stats/players");
    expect(url.searchParams.get("q")).toBe(ODD_Q);
    expect([...url.searchParams.keys()]).toEqual(["q"]);
  });

  it("lands on Stats › Players with the box filled and the results shown, from one request", async () => {
    const { players, router } = openSearch(`/search?q=${Q}`);
    await rows();
    expect(requestsFor(players, Q)).toBe(1);
    const region = await playersRegion();

    await userEvent.click(
      within(region).getByRole("link", {
        name: "All players matching “curry”",
      }),
    );

    await waitFor(() =>
      expect(router.state.location.pathname).toBe("/stats/players"),
    );
    expect(new URLSearchParams(router.state.location.search).get("q")).toBe(Q);
    const box = await screen.findByRole("searchbox", {
      name: "Search players",
    });
    expect(box).toHaveValue(Q);
    const results = await screen.findByRole("region", { name: "Results" });
    for (const name of [
      "Stephen Curry",
      "Seth Curry",
      "Dell Curry",
      "Eddy Curry",
      "JR Curry",
    ])
      expect(
        await within(results).findByRole("link", { name }),
      ).toBeInTheDocument();
    // The Stats tab read Search's cache entry: no second request.
    expect(requestsFor(players, Q)).toBe(1);
  });

  it("says it is searching while the players are pending", async () => {
    let release = (): void => {};
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const held = http.get("*/events/players", async () => {
      await gate;
      return HttpResponse.json(CURRYS);
    });
    renderAppAt(`/search?q=${Q}`, "anonymous", [
      held,
      accountsStub().handler,
      postsStub().handler,
    ]);

    try {
      const region = await playersRegion();
      expect(
        await within(region).findByText("Searching players…"),
      ).toBeInTheDocument();
    } finally {
      release();
    }
    const region = await playersRegion();
    expect(
      await within(region).findByRole("link", { name: "Stephen Curry" }),
    ).toBeInTheDocument();
    expect(within(region).queryByText("Searching players…")).toBeNull();
  });

  it("says the search failed, with no rows and no All players link", async () => {
    const players = playersStub(answer);
    players.fail();
    openSearch(`/search?q=${Q}`, players);

    const region = await playersRegion();
    const alert = await within(region).findByRole("alert");
    expect(alert).toHaveTextContent(
      "We could not search players just now. Please try again.",
    );
    expect(within(region).queryAllByRole("link")).toHaveLength(0);
    // Accounts is untouched by the Players failure.
    const accounts = await screen.findByRole("region", { name: "Accounts" });
    expect(
      await within(accounts).findByRole("link", { name: "curryfan41" }),
    ).toBeInTheDocument();
  });

  it("names the query when nothing matches, with no All players link", async () => {
    const { players } = openSearch("/search?q=zzz");

    const region = await playersRegion();
    // The app quotes a query with “ ”, as ResultSection's other empty states do.
    expect(
      await within(region).findByText(/^No players match “zzz”\.$/),
    ).toBeInTheDocument();
    expect(within(region).queryAllByRole("link")).toHaveLength(0);
    expect(
      screen.queryByRole("link", { name: /^All players matching/ }),
    ).not.toBeInTheDocument();
    expect(requestsFor(players, "zzz")).toBe(1);
  });

  it.each(["/search", "/search?q=", "/search?q=%20%20"])(
    "is absent, and asks nothing, at %s",
    async (path) => {
      const { players } = openSearch(path);

      expect(
        await screen.findByRole("heading", { level: 1, name: "Search" }),
      ).toBeInTheDocument();
      // Settle: let any request the page would make go out.
      await new Promise((resolve) => setTimeout(resolve, 50));
      expect(
        screen.queryByRole("region", { name: "Players" }),
      ).not.toBeInTheDocument();
      expect(players.requests).toHaveLength(0);
    },
  );
});

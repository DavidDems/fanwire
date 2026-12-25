/**
 * FRONTEND-083: the Fanwire Rating's leaderboards (ADR 0058), on the Players
 * tab at `/stats/players` (ADR 0059), under the search box.
 *
 * The interface this file pins:
 *
 * - An `h2` "Fanwire Rating" and a tablist named "Leaderboard" with Current,
 *   Season and All-time. The address holds the state: `?tab=season|all-time`
 *   (Current is the default and is not written), `?season=` (Season tab only),
 *   `?page=N` (1-based, 1 not written) and `?provisional=1`; every control
 *   replaces the history entry.
 * - Each tab is one table, captioned with the tab's name, from
 *   `GET /ratings/players?scope=&season=&include_provisional=&limit=50&offset=`:
 *   columns Rank, Player, Team, Rating (All-time adds Peak season, between
 *   Team and Rating, on a wide screen only: its cells carry the navigator's
 *   `wideOnly` class, so a phone shows the rating without scrolling). A row is a `StatRow`: the
 *   player's name is its one link, to `/players/<id>`, stretched over the whole
 *   row (the ui-dev rules). The rating is the whole number sent.
 * - 50 rows a page: "Next" and "Previous" buttons, `offset = 50 × (page − 1)`,
 *   Next only while `page × 50 < total`.
 * - Provisional players are hidden by default (`include_provisional=false`); a
 *   "Show provisional ratings" checkbox asks for them, and such a row says
 *   "Provisional". On All-time it is checked and disabled: that list always
 *   includes them. The other tabs keep the choice made there.
 * - The Season tab shows the season picker (`GET /events/seasons`, newest
 *   first, only 1981-82 on) and asks for the address's season, or the newest.
 * - Beside the heading, an "i" icon link "How the Fanwire Rating works" to
 *   `/predictions/model`. Hovering or focusing it shows a tooltip, which also
 *   describes it; Escape, leaving and blurring hide it.
 * - While a search is in the address (`?q=`) the board is not shown and asks
 *   for nothing.
 * - No rows: "No ratings yet." A failed read: an alert, nothing else changes.
 */
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "../../test/render";
import {
  playerRatingsStub,
  ratingRow,
  ratingRows,
  type PlayerRatingsOut,
} from "../../test/ratings";
import { server } from "../../test/server";
import { seasonsStub } from "../../test/stats";
import navStyles from "../../components/stats-nav/StatsNav.module.css";
import { PlayersTab } from "./PlayersTab";

// TeamIcon is replaced by a stand-in that keeps its interface and renders no
// text (as `team-icons.test.tsx` does).
vi.mock("../../components/ui/TeamIcon", async () => {
  const { createElement } = await import("react");
  return {
    TeamIcon: ({ abbreviation }: { abbreviation: string | null | undefined }) =>
      createElement("span", {
        "data-team-icon": abbreviation ?? "",
        "aria-hidden": "true",
      }),
  };
});

function Where() {
  const location = useLocation();
  return (
    <output aria-label="address">{location.pathname + location.search}</output>
  );
}

function open(route = "/stats/players") {
  return renderWithProviders(
    <>
      <Routes>
        <Route path="/stats/players" element={<PlayersTab />} />
        <Route path="/predictions/model" element={<p>model page</p>} />
        <Route path="/players/:id" element={<p>player page</p>} />
      </Routes>
      <Where />
    </>,
    { route },
  );
}

function page(
  scope: PlayerRatingsOut["scope"],
  items: PlayerRatingsOut["items"],
  total = items.length,
  season: string | null = scope === "all-time" ? null : "2025-26",
): PlayerRatingsOut {
  return { scope, season, total, items };
}

function address(): string {
  return screen.getByLabelText("address").textContent ?? "";
}

describe("the Current tab", () => {
  it("is the default: one ranked table of whole-number ratings, each row a link to the player", async () => {
    const players = playerRatingsStub(() =>
      page("current", [
        ratingRow(1, {
          name: "Nikola Jokic",
          rating: 1842,
          team_abbreviation: "DEN",
          player_id: 7,
        }),
        ratingRow(2, {
          name: "Shai Gilgeous-Alexander",
          rating: 1811,
          team_abbreviation: "OKC",
          player_id: 9,
        }),
      ]),
    );
    server.use(players.handler, seasonsStub().handler);
    open();

    expect(
      screen.getByRole("heading", { level: 2, name: "Fanwire Rating" }),
    ).toBeInTheDocument();
    const table = await screen.findByRole("table", { name: "Current" });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent(/1\s*Nikola Jokic\s*DEN\s*1842/);
    expect(
      within(rows[0]).getByRole("link", { name: "Nikola Jokic" }),
    ).toHaveAttribute("href", "/players/7");
    expect(rows[1]).toHaveTextContent(
      /2\s*Shai Gilgeous-Alexander\s*OKC\s*1811/,
    );
    expect(within(rows[1]).getByRole("link")).toHaveAttribute(
      "href",
      "/players/9",
    );
    expect(players.requests).toHaveLength(1);
    const query = players.requests[0].query;
    expect(query.get("scope")).toBe("current");
    expect(query.get("include_provisional")).toBe("false");
    expect(query.get("limit")).toBe("50");
    expect(query.get("offset")).toBe("0");
    expect(query.has("season")).toBe(false);
  });

  it("hides provisional players until asked, and marks them when shown", async () => {
    const user = userEvent.setup();
    const players = playerRatingsStub((query) =>
      page(
        "current",
        query.get("include_provisional") === "true"
          ? [
              ratingRow(1),
              ratingRow(2, { name: "Rookie Two", provisional: true }),
            ]
          : [ratingRow(1)],
      ),
    );
    server.use(players.handler, seasonsStub().handler);
    open();
    await screen.findByRole("table", { name: "Current" });
    expect(screen.queryByText("Provisional")).not.toBeInTheDocument();

    await user.click(
      screen.getByRole("checkbox", { name: "Show provisional ratings" }),
    );

    expect(await screen.findByText("Provisional")).toBeInTheDocument();
    expect(players.requests.at(-1)!.query.get("include_provisional")).toBe(
      "true",
    );
    expect(address()).toBe("/stats/players?provisional=1");
  });

  it("pages fifty at a time, Next only while there is more, and the page is in the address", async () => {
    const user = userEvent.setup();
    const players = playerRatingsStub((query) => {
      const offset = Number(query.get("offset"));
      return page(
        "current",
        ratingRows(offset + 1, offset === 0 ? 50 : 20),
        70,
      );
    });
    server.use(players.handler, seasonsStub().handler);
    open();
    await screen.findByRole("table", { name: "Current" });
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() =>
      expect(players.requests.at(-1)!.query.get("offset")).toBe("50"),
    );
    expect(await screen.findByText("Player 51")).toBeInTheDocument();
    expect(address()).toBe("/stats/players?page=2");
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Previous" }));
    await waitFor(() => expect(address()).toBe("/stats/players"));
  });

  it("starts at the address's page", async () => {
    const players = playerRatingsStub(() =>
      page("current", ratingRows(101, 50), 150),
    );
    server.use(players.handler, seasonsStub().handler);
    open("/stats/players?page=3");

    await screen.findByRole("table", { name: "Current" });
    expect(players.requests[0].query.get("offset")).toBe("100");
  });

  it("says so when nothing is rated, and shows an alert when the read fails", async () => {
    const empty = playerRatingsStub(() => page("current", [], 0, null));
    server.use(empty.handler, seasonsStub().handler);
    const view = open();
    expect(await screen.findByText("No ratings yet.")).toBeInTheDocument();
    view.unmount();

    const failing = playerRatingsStub(() => page("current", []));
    failing.fail();
    server.use(failing.handler, seasonsStub().handler);
    open();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /could not load/i,
    );
  });
});

describe("the Season tab", () => {
  it("asks for the newest season by default and lists seasons from 1981-82", async () => {
    const user = userEvent.setup();
    const players = playerRatingsStub((query) =>
      page(
        "season",
        [ratingRow(1, { season: query.get("season")! })],
        1,
        query.get("season"),
      ),
    );
    server.use(
      players.handler,
      seasonsStub([
        "2025-26",
        "2024-25",
        "1981-82",
        "1980-81",
        "1979-80",
        "1960-61",
      ]).handler,
    );
    open();
    await user.click(await screen.findByRole("tab", { name: "Season" }));

    const picker = await screen.findByRole("combobox", { name: "Season" });
    await waitFor(() =>
      expect(players.requests.at(-1)!.query.get("scope")).toBe("season"),
    );
    expect(players.requests.at(-1)!.query.get("season")).toBe("2025-26");
    expect(
      within(picker)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["2025-26", "2024-25", "1981-82"]);
    expect(address()).toBe("/stats/players?tab=season");

    await user.selectOptions(picker, "2024-25");

    await waitFor(() =>
      expect(players.requests.at(-1)!.query.get("season")).toBe("2024-25"),
    );
    expect(address()).toBe("/stats/players?tab=season&season=2024-25");
  });
});

describe("the All-time tab", () => {
  it("ranks peaks and names the peak season", async () => {
    const players = playerRatingsStub(() =>
      page("all-time", [
        ratingRow(1, {
          name: "Michael Jordan",
          rating: 1920,
          season: "1990-91",
          team_abbreviation: "CHI",
        }),
      ]),
    );
    server.use(players.handler, seasonsStub().handler);
    open("/stats/players?tab=all-time");

    const table = await screen.findByRole("table", { name: "All-time" });
    expect(
      within(table).getByRole("columnheader", { name: "Peak season" }),
    ).toBeInTheDocument();
    expect(within(table).getAllByRole("row")[1]).toHaveTextContent(
      /Michael Jordan\s*CHI\s*1990-91\s*1920/,
    );
    expect(players.requests[0].query.get("scope")).toBe("all-time");
    expect(players.requests[0].query.has("season")).toBe(false);
    // The peak season, and nothing else, is left out on a phone.
    expect(
      [...table.querySelectorAll(`.${navStyles.wideOnly}`)].map(
        (cell) => cell.textContent,
      ),
    ).toEqual(["Peak season", "1990-91"]);
  });

  it("always includes provisional ratings: the checkbox is checked and disabled", async () => {
    const user = userEvent.setup();
    const players = playerRatingsStub((query) =>
      page(query.get("scope") as PlayerRatingsOut["scope"], [ratingRow(1)]),
    );
    server.use(players.handler, seasonsStub().handler);
    open();
    await screen.findByRole("table", { name: "Current" });
    const box = () =>
      screen.getByRole("checkbox", { name: "Show provisional ratings" });
    expect(box()).toBeEnabled();
    expect(box()).not.toBeChecked();

    await user.click(screen.getByRole("tab", { name: "All-time" }));

    await screen.findByRole("table", { name: "All-time" });
    expect(box()).toBeChecked();
    expect(box()).toBeDisabled();
    await waitFor(() =>
      expect(players.requests.at(-1)!.query.get("scope")).toBe("all-time"),
    );
    expect(players.requests.at(-1)!.query.get("include_provisional")).toBe(
      "true",
    );
    const asked = players.requests.length;
    await user.click(box());
    expect(box()).toBeChecked();
    expect(address()).toBe("/stats/players?tab=all-time");
    expect(players.requests).toHaveLength(asked);

    await user.click(screen.getByRole("tab", { name: "Current" }));

    await screen.findByRole("table", { name: "Current" });
    expect(box()).toBeEnabled();
    expect(box()).not.toBeChecked();
  });

  it("an unknown tab in the address is Current", async () => {
    const players = playerRatingsStub(() => page("current", [ratingRow(1)]));
    server.use(players.handler, seasonsStub().handler);
    open("/stats/players?tab=nonsense");

    await screen.findByRole("table", { name: "Current" });
    expect(players.requests[0].query.get("scope")).toBe("current");
  });
});

describe("the info icon", () => {
  const TEXT =
    "Every player rated from how his team does while he is on the floor. Click on 'i' to read more about the Fanwire Rating.";

  async function icon() {
    const players = playerRatingsStub(() => page("current", [ratingRow(1)]));
    server.use(players.handler, seasonsStub().handler);
    open();
    return screen.findByRole("link", { name: "How the Fanwire Rating works" });
  }

  it("shows the explanation on hover only, and it is not on the page otherwise", async () => {
    const user = userEvent.setup();
    const link = await icon();
    expect(screen.queryByText(/Every player rated/)).not.toBeInTheDocument();

    await user.hover(link);
    const tip = screen.getByRole("tooltip");
    expect(tip).toHaveTextContent(TEXT);
    expect(link).toHaveAccessibleDescription(TEXT);

    await user.unhover(link);
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
  });

  it("shows it on keyboard focus, and Escape hides it", async () => {
    const user = userEvent.setup();
    const link = await icon();
    act(() => link.focus());
    expect(screen.getByRole("tooltip")).toHaveTextContent(TEXT);

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
    expect(link).toHaveFocus();
  });

  it("opens the model page on a click", async () => {
    const user = userEvent.setup();
    await user.click(await icon());
    expect(address()).toBe("/predictions/model");
  });
});

describe("with a search in the address", () => {
  it("the results replace the board, which asks for nothing", async () => {
    const players = playerRatingsStub(() => page("current", [ratingRow(1)]));
    server.use(players.handler, seasonsStub().handler);
    open("/stats/players?q=zzz");

    expect(await screen.findByText(/no players/i)).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Fanwire Rating" }),
    ).not.toBeInTheDocument();
    expect(players.requests).toHaveLength(0);
  });
});

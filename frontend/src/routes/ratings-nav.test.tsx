/**
 * The Fanwire Rating's leaderboards live on the Players tab (ADR 0059), so
 * `/ratings`, the page FRONTEND-083 gave them, only redirects there, keeping
 * the query (`?tab=`, `?season=`, `?page=`, `?provisional=`), and nothing in
 * the app links to it.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderAppAt } from "../test/app-route";
import { playerRatingsStub } from "../test/ratings";
import { seasonsStub } from "../test/stats";

describe("/ratings", () => {
  it("redirects to the Players tab, inside Stats, keeping the query", async () => {
    const players = playerRatingsStub(() => ({
      scope: "all-time",
      season: null,
      total: 0,
      items: [],
    }));
    const { router } = renderAppAt("/ratings?tab=all-time", "anonymous", [
      players.handler,
      seasonsStub().handler,
    ]);

    expect(
      await screen.findByRole("heading", { level: 2, name: "Fanwire Rating" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 1, name: "Stats" }),
    ).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/stats/players");
    expect(router.state.location.search).toBe("?tab=all-time");
    await waitFor(() =>
      expect(players.requests.at(-1)?.query.get("scope")).toBe("all-time"),
    );
  });

  it("the Stats tabs have no Ratings link", async () => {
    renderAppAt("/stats/seasons", "anonymous");

    const tabs = await screen.findByRole("navigation", { name: "Stats" });
    expect(
      within(tabs)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual(["Seasons", "Players", "Records"]);
  });
});

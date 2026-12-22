/**
 * FRONTEND-083: how the Fanwire Rating's page is reached, through the real
 * route table.
 *
 * - `/ratings` is a public, lazily loaded route (its own chunk).
 * - The Stats page's tab bar ends with a "Ratings" link to `/ratings`, for a
 *   guest and a member alike, on a phone too. It is a sibling route, so it is
 *   never the current tab; the primary nav is unchanged (the Director's
 *   decision: the human's sketch was not available overnight).
 */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderAppAt } from "../test/app-route";
import { playerRatingsStub } from "../test/ratings";
import { seasonsStub } from "../test/stats";

describe("reaching /ratings", () => {
  it("renders the page for a guest", async () => {
    renderAppAt("/ratings", "anonymous", [
      playerRatingsStub(() => ({
        scope: "current",
        season: null,
        total: 0,
        items: [],
      })).handler,
      seasonsStub().handler,
    ]);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Fanwire Rating" }),
    ).toBeInTheDocument();
  });

  it.each(["anonymous", "member"] as const)(
    "the Stats tabs end with a Ratings link to it for a %s visitor",
    async (as) => {
      renderAppAt("/stats/seasons", as);

      const tabs = await screen.findByRole("navigation", { name: "Stats" });
      const links = within(tabs).getAllByRole("link");
      expect(links.at(-1)).toHaveTextContent("Ratings");
      expect(links.at(-1)).toHaveAttribute("href", "/ratings");
      expect(links.at(-1)).not.toHaveAttribute("aria-current");
      const primary = screen.getByRole("navigation", { name: "Primary" });
      expect(
        within(primary).queryByRole("link", { name: "Ratings" }),
      ).toBeNull();
    },
  );
});

/**
 * FRONTEND-083: the player page's "Fanwire Rating" block (ADR 0058), from
 * `GET /ratings/players/{id}`.
 *
 * The interface this file pins:
 *
 * - A `section` labelled by an `h2` "Fanwire Rating", after the Stats table
 *   and before Recent Games (the Director's placement: the human's order of
 *   FRONTEND-073 is otherwise untouched). Its heading row ends with an "All ratings" link to `/stats/players` (the pattern of Stats' "See all").
 * - It holds the rating (whole number), "Rank N" when the read has a rank
 *   (current, non-provisional players), "Provisional" when flagged, the peak
 *   and its season ("Peak 1868 · 2022-23", none for a null peak), and one row
 *   per season in the order sent: season, team abbreviation, end rating. The
 *   last row is "Career": the all-time rating (the peak) and its season, none
 *   for a null peak.
 * - A player with no rating (a null `rating`), a 404, a failed read and a read
 *   still pending show no block, and nothing else on the page changes.
 */
import { screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderAppAt } from "../../test/app-route";
import {
  playerRatingStub,
  testPlayerRating,
  type PlayerRatingDetailOut,
} from "../../test/ratings";
import { scheduleStub, testSchedule } from "../../test/schedule";
import {
  PLAYER_NOON,
  activePlayerDetail,
  activePlayerGames,
  playerDetailStub,
  playerGamesStub,
  playerRanksStub,
  testPlayerRanks,
} from "../../test/stats";

const ACTIVE = activePlayerDetail();

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(PLAYER_NOON));
});

afterEach(() => {
  vi.useRealTimers();
});

function openPlayer(rating: () => PlayerRatingDetailOut | null, fail = false) {
  const read = playerRatingStub(() => rating());
  if (fail) read.fail();
  renderAppAt(`/players/${ACTIVE.id}`, "anonymous", [
    playerDetailStub([ACTIVE]).handler,
    playerGamesStub({ [ACTIVE.id]: activePlayerGames() }).handler,
    playerRanksStub(() => testPlayerRanks()).handler,
    scheduleStub((season) => testSchedule(season, [])).handler,
    read.handler,
  ]);
  return read;
}

function block(): HTMLElement | null {
  const heading = screen.queryByRole("heading", {
    level: 2,
    name: "Fanwire Rating",
  });
  return heading?.closest("section") ?? null;
}

describe("the Fanwire Rating block", () => {
  it("shows the rating, rank, peak and the seasons, between Stats and Recent Games", async () => {
    const read = openPlayer(() => testPlayerRating());

    const section = await screen.findByRole("heading", {
      level: 2,
      name: "Fanwire Rating",
    });
    const root = section.closest("section")!;
    expect(read.requests[0].path).toEqual({ playerId: String(ACTIVE.id) });
    expect(root).toHaveTextContent("1842");
    expect(root).toHaveTextContent("Rank 1");
    expect(root).toHaveTextContent("Peak 1868 · 2022-23");
    expect(within(root).queryByText("Provisional")).not.toBeInTheDocument();
    const seasons = within(root).getAllByRole("listitem");
    expect(seasons.map((item) => item.textContent)).toEqual([
      expect.stringMatching(/2025-26\s*DEN\s*1842/),
      expect.stringMatching(/2024-25\s*DEN\s*1830/),
      expect.stringMatching(/^Career\s*Peak, 2022-23\s*1868$/),
    ]);
    expect(
      within(root).getByRole("link", { name: "All ratings" }),
    ).toHaveAttribute("href", "/stats/players");
    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent);
    expect(headings.indexOf("Fanwire Rating")).toBe(
      headings.indexOf("Stats") + 1,
    );
    expect(headings.indexOf("Recent Games")).toBe(
      headings.indexOf("Fanwire Rating") + 1,
    );
  });

  it("says Provisional and shows no rank for a provisional player, no peak when none", async () => {
    openPlayer(() =>
      testPlayerRating({
        provisional: true,
        rank: null,
        peak: null,
        peak_season: null,
      }),
    );

    const heading = await screen.findByRole("heading", {
      level: 2,
      name: "Fanwire Rating",
    });
    const root = heading.closest("section")!;
    expect(root).toHaveTextContent("Provisional");
    expect(root).not.toHaveTextContent("Rank");
    expect(root).not.toHaveTextContent("Peak");
    expect(root).not.toHaveTextContent("Career");
  });

  it.each([
    [
      "no rating",
      () =>
        testPlayerRating({
          rating: null,
          seasons: [],
          rank: null,
          peak: null,
          peak_season: null,
        }),
      false,
    ],
    ["a 404", () => null, false],
    ["a failed read", () => testPlayerRating(), true],
  ])(
    "shows no block for %s, and the rest of the page is there",
    async (_name, answer, fail) => {
      const read = openPlayer(answer, fail);

      await screen.findByRole("heading", { level: 2, name: "Stats" });
      await new Promise((resolve) => setTimeout(resolve, 60));
      expect(read.requests).toHaveLength(1);
      expect(block()).toBeNull();
    },
  );
});

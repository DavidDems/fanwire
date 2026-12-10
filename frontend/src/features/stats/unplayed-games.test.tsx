/**
 * FRONTEND-037 (Director decision): unplayed games on Stats > Seasons > a
 * team. The team-season API returns every stored game with `won` = own score
 * > theirs, so a scheduled game arrives as 0-0 with `won: false`. A game is
 * unplayed when `team_score === 0 && opponent_score === 0`.
 *
 * The interface this file pins:
 *
 * - An unplayed game's card shows no standalone "W" or "L"; its link's
 *   accessible name holds neither "Won" nor "Lost" but "Not played yet" and
 *   "0–0" (en dash); it is still exactly one link, to
 *   `/games/<id>?season=<season>`.
 * - The cumulative chart counts played games only: [W, L, unplayed, W] in
 *   chronological order gives three games' bars, 1-0, 1-1, 2-1. (FRONTEND-080
 *   removed its "Record after each game" table, which this read before.)
 * - A season whose games are all unplayed has no chart and no record table,
 *   and still lists its cards.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import {
  CELTICS,
  NETS,
  championStub,
  ref,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  testTeamSeason,
  type TeamSeasonGameOut,
} from "../../test/stats";
import { tablesCaptioned } from "../../test/tables";

const SEASON = "2023-24";
const EN_DASH = String.fromCodePoint(0x2013);
const UNPLAYED_ID = 9104;

/** A scheduled game, as the API sends it: 0-0, `won: false`. */
const UNPLAYED: TeamSeasonGameOut = {
  game_id: UNPLAYED_ID,
  date: "2024-04-10T19:30:00",
  game_type: "regular",
  label: null,
  sub_label: null,
  opponent: ref(NETS),
  is_home: true,
  team_score: 0,
  opponent_score: 0,
  won: false,
};

/**
 * Newest first, as the API sends them: June W, April unplayed, March L,
 * January W. Chronologically: W, L, unplayed, W.
 */
function withUnplayed(): TeamSeasonGameOut[] {
  const [june, march, january] = testTeamSeason(CELTICS, SEASON).games;
  return [june, UNPLAYED, march, january];
}

function openTeam(games: TeamSeasonGameOut[]) {
  return renderAppAt(
    `/stats/seasons?season=${SEASON}&team=${CELTICS.id}`,
    "anonymous",
    [
      teamsAre(statsTeams()),
      seasonsStub().handler,
      championStub({ [SEASON]: testChampion(SEASON) }).handler,
      standingsStub().handler,
      teamSeasonStub((_teamId, season) => ({
        ...testTeamSeason(CELTICS, season),
        games,
      })).handler,
    ],
  );
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function hrefOf(link: Element): URL {
  return new URL(link.getAttribute("href") ?? "", "http://x.test");
}

/** The list whose items link to games, once it is on screen. */
async function resultItems(): Promise<HTMLElement[]> {
  let found: HTMLElement[] = [];
  await waitFor(() => {
    const list = within(main())
      .queryAllByRole("list")
      .find((candidate) =>
        within(candidate)
          .queryAllByRole("listitem")
          .some((item) =>
            within(item)
              .queryAllByRole("link")
              .some((link) => /^\/games\/\d+$/.test(hrefOf(link).pathname)),
          ),
      );
    expect(list, "a list of the team's games").toBeDefined();
    found = within(list as HTMLElement).getAllByRole("listitem");
  });
  return found;
}

/**
 * The chart's record after each game it draws, oldest first, as
 * "wins-losses": each game's win and loss bar heights in counts (the first
 * game's bar is one count, so the shortest drawn bar is the unit).
 */
function chartRecords(chart: HTMLElement): string[] {
  const bars = [...chart.querySelectorAll("g")].map((group) =>
    [...group.querySelectorAll("rect")].map((rect) =>
      Number(rect.getAttribute("height")),
    ),
  );
  const unit = Math.min(...bars.flat().filter((height) => height > 0));
  return bars.map(
    ([wins, losses]) =>
      `${Math.round(wins / unit)}-${Math.round(losses / unit)}`,
  );
}

describe("an unplayed game's card", () => {
  it("shows no W or L, is named 'Not played yet' and 0–0, and is still one link with the season", async () => {
    openTeam(withUnplayed());
    const items = await resultItems();
    expect(items).toHaveLength(4);

    const item = items[1];
    const controls = [
      ...within(item).queryAllByRole("link"),
      ...within(item).queryAllByRole("button"),
    ];
    expect(controls, "one interactive element per card").toHaveLength(1);
    const link = controls[0];
    expect(link.tagName).toBe("A");
    expect(hrefOf(link).pathname).toBe(`/games/${UNPLAYED_ID}`);
    expect(hrefOf(link).searchParams.get("season")).toBe(SEASON);

    expect(link).toHaveAccessibleName(
      expect.stringContaining("Not played yet"),
    );
    expect(link).toHaveAccessibleName(expect.stringContaining(`0${EN_DASH}0`));
    expect(link).not.toHaveAccessibleName(/\bWon\b/);
    expect(link).not.toHaveAccessibleName(/\bLost\b/);
    expect(within(item).queryByText("W", { exact: true })).toBeNull();
    expect(within(item).queryByText("L", { exact: true })).toBeNull();
  });

  it("leaves the played games' cards marked W or L", async () => {
    openTeam(withUnplayed());
    const items = await resultItems();

    expect(within(items[0]).getByText("W", { exact: true })).toBeVisible();
    expect(within(items[2]).getByText("L", { exact: true })).toBeVisible();
    expect(within(items[3]).getByText("W", { exact: true })).toBeVisible();
  });
});

describe("the cumulative record counts played games only", () => {
  // FRONTEND-080 changed this test: it opened the "Record after each game"
  // table, which is gone; the chart's bars carry the same record.
  it("gives [W, L, unplayed, W] three games' bars: 1-0, 1-1, 2-1", async () => {
    openTeam(withUnplayed());

    const chart = await screen.findByRole("img", { name: /wins and losses/i });
    expect(chart).toBeVisible();
    expect(chartRecords(chart)).toEqual(["1-0", "1-1", "2-1"]);
    expect(screen.queryByText("Record after each game")).toBeNull();
  });

  it("draws no chart and no record table when every game is unplayed, and still lists the cards", async () => {
    const games: TeamSeasonGameOut[] = [
      { ...UNPLAYED, game_id: 9105, date: "2024-04-12T19:30:00" },
      UNPLAYED,
    ];
    openTeam(games);

    const items = await resultItems();
    expect(items).toHaveLength(2);
    for (const item of items)
      expect(within(item).getByRole("link")).toHaveAccessibleName(
        expect.stringContaining("Not played yet"),
      );
    expect(screen.queryByRole("img", { name: /wins and losses/i })).toBeNull();
    expect(screen.queryByText("Record after each game")).toBeNull();
    expect(tablesCaptioned(main(), /record after each game/i)).toEqual([]);
  });
});

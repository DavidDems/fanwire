/**
 * Brief 52, deliverable 1: the Standings "All" view is one table of every team
 * ranked together, not the two conference tables one after another. Every
 * standings table (All, East, West) leads with a `#` rank column.
 *
 * The fixture (`test/stats.ts`) has six teams. By win percentage, then wins:
 * Boston 64-18, Denver 57-25, Dallas 50-32, Phoenix 49-33, Brooklyn 32-50,
 * Toronto 25-57. The conference views rank within the conference.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import {
  CELTICS,
  MAVERICKS,
  NETS,
  NUGGETS,
  RAPTORS,
  SUNS,
  championStub,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  type TeamOut,
} from "../../test/stats";
import { bodyRows, columnHeaders, rowText } from "../../test/tables";

const SEASON = "2023-24";

const ALL_RANKED: TeamOut[] = [
  CELTICS,
  NUGGETS,
  MAVERICKS,
  SUNS,
  NETS,
  RAPTORS,
];

function openSeasons(path = `/stats/seasons?season=${SEASON}`) {
  renderAppAt(path, "anonymous", [
    teamsAre(statsTeams()),
    seasonsStub().handler,
    championStub({ [SEASON]: testChampion(SEASON) }).handler,
    standingsStub().handler,
    teamSeasonStub().handler,
  ]);
  return userEvent.setup();
}

async function standingsTables(): Promise<HTMLTableElement[]> {
  const standings = await screen.findByRole("region", { name: "Standings" });
  return (await within(standings).findAllByRole("table")) as HTMLTableElement[];
}

/** The rank cell (first cell of the row's header cell run) and the team's name. */
function ranked(table: HTMLTableElement): [string, string][] {
  return bodyRows(table).map((row) => {
    const text = rowText(row);
    const [rank] = text.split(" ");
    const team = [...statsTeams()].find((t) => text.includes(t.name));
    return [rank, team?.name ?? text];
  });
}

describe("Standings, All view (brief 52, deliverable 1)", () => {
  it("is one table of every team, ranked together by win percentage", async () => {
    openSeasons();

    const tables = await standingsTables();

    expect(tables).toHaveLength(1);
    expect(ranked(tables[0])).toEqual(
      ALL_RANKED.map((team, index) => [String(index + 1), team.name]),
    );
  });

  it("leads every table with a # rank column, then Team", async () => {
    openSeasons();

    const [table] = await standingsTables();

    expect(columnHeaders(table).slice(0, 2)).toEqual(["#", "Team"]);
  });

  it("ranks East and West within each conference, one table each", async () => {
    const user = openSeasons();
    await standingsTables();

    await user.click(
      within(screen.getByRole("tablist", { name: "Conference" })).getByRole(
        "tab",
        { name: "East" },
      ),
    );
    await waitFor(async () => {
      const tables = await standingsTables();
      expect(tables).toHaveLength(1);
      expect(ranked(tables[0])).toEqual([
        ["1", CELTICS.name],
        ["2", NETS.name],
        ["3", RAPTORS.name],
      ]);
    });

    await user.click(
      within(screen.getByRole("tablist", { name: "Conference" })).getByRole(
        "tab",
        { name: "West" },
      ),
    );
    await waitFor(async () => {
      const tables = await standingsTables();
      expect(tables).toHaveLength(1);
      expect(columnHeaders(tables[0])[0]).toBe("#");
      expect(ranked(tables[0])).toEqual([
        ["1", NUGGETS.name],
        ["2", MAVERICKS.name],
        ["3", SUNS.name],
      ]);
    });
  });
});

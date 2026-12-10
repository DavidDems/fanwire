/**
 * FRONTEND-009 criterion 8 and the player half of 13: the player page at
 * `/players/:playerId`, through the real route table.
 *
 * The interface this file pins:
 *
 * - Public. `GET /events/players/{id}` and `GET /events/players/{id}/games`
 *   for the id in the path, never a fixed one.
 * - **The level-one heading is the player's name** ("LeBron James").
 * - **The attributes**: position, jersey, height in feet and inches from
 *   `height_inches` (81 → `6'9"`, ASCII apostrophe and quote), weight,
 *   birth date, country, school and draft. A null attribute is left out (or
 *   shown as a dash), never printed as "null".
 * - **The games read**: `GET /events/players/{id}/games` from offset 0, a
 *   page of 50 (`limit` 50 or absent), for the id in the path.
 * - **An unknown player** (a 404, or an id that is not a number) renders a
 *   level-one "Player not found" heading.
 * - Every table has a caption, scoped headers and its own scroll region.
 *
 * FRONTEND-073 (the human's item 7) replaced the career lines, the
 * per-season table, the game log, its points chart and "Load more games":
 * the page's sections, their order and their requests are
 * `player-page-order.test.tsx`'s.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderAppAt, type Visitor } from "../../test/app-route";
import {
  limitOf,
  offsetOf,
  playerDetailStub,
  playerGames,
  playerGamesStub,
  sparsePlayerDetail,
  testPlayerDetail,
  type PlayerDetailOut,
  type PlayerGameOut,
} from "../../test/stats";
import { figure, rowText, tableProblems } from "../../test/tables";

const LEBRON = testPlayerDetail();
const SPARSE = sparsePlayerDetail();

function openPlayer(
  id: number | string = LEBRON.id,
  log: Record<number, PlayerGameOut[]> = {
    [LEBRON.id]: playerGames(3),
    [SPARSE.id]: [],
  },
  players: PlayerDetailOut[] = [LEBRON, SPARSE],
  as: Visitor = "anonymous",
) {
  const detail = playerDetailStub(players);
  const games = playerGamesStub(log);
  const rendered = renderAppAt(`/players/${id}`, as, [
    detail.handler,
    games.handler,
  ]);
  return { detail, games, router: rendered.router };
}

async function heading(name: string): Promise<HTMLElement> {
  return screen.findByRole("heading", { level: 1, name });
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

describe("the route", () => {
  it.each<Visitor>(["anonymous", "member"])(
    "is public: a %s visitor sees the player's name as the level-one heading",
    async (as) => {
      openPlayer(LEBRON.id, undefined, undefined, as);

      expect(await heading("LeBron James")).toBeVisible();
      expect(
        screen.queryByRole("heading", { name: /^sign\s*-?\s*in$/i }),
      ).toBeNull();
    },
  );

  it("reads the id in the path, not a fixed one", async () => {
    const { detail, games } = openPlayer(SPARSE.id);

    expect(await heading("Test Rookie")).toBeVisible();
    await waitFor(() => expect(games.requests.length).toBeGreaterThan(0));
    expect(detail.requests.map((r) => r.path.player_id)).toEqual([
      String(SPARSE.id),
    ]);
    expect(games.requests.map((r) => r.path.player_id)).toContain(
      String(SPARSE.id),
    );
  });
});

describe("the attributes", () => {
  it("shows the height in feet and inches", async () => {
    openPlayer();
    await heading("LeBron James");

    expect(within(main()).getByText(`6'9"`)).toBeVisible();
  });

  it("shows 72 inches as 6'0\"", async () => {
    openPlayer(SPARSE.id);
    await heading("Test Rookie");

    expect(within(main()).getByText(`6'0"`)).toBeVisible();
  });

  it("shows position, jersey, weight, birth date, country, school and draft", async () => {
    openPlayer();
    await heading("LeBron James");
    const text = rowText(main());

    expect(text).toMatch(/\bF\b/);
    expect(text).toMatch(figure(23));
    expect(text).toMatch(figure(250));
    expect(text).toMatch(/1984/);
    expect(text).toContain("USA");
    expect(text).toContain("St. Vincent-St. Mary HS");
    expect(text).toMatch(figure(2003));
    for (const label of [
      /position/i,
      /jersey/i,
      /height/i,
      /weight/i,
      /born|birth/i,
      /country/i,
      /school|college/i,
      /draft/i,
    ]) {
      expect(text, `no ${label} label`).toMatch(label);
    }
  });

  it("never prints null, undefined or NaN for a player with no attributes", async () => {
    openPlayer(SPARSE.id);
    await heading("Test Rookie");

    expect(main().textContent).not.toMatch(/\bnull\b|\bundefined\b|\bNaN\b/);
  });
});

describe("the games read", () => {
  it("asks for the player's games from offset 0, 50 at a time", async () => {
    const { games } = openPlayer();
    await heading("LeBron James");

    await waitFor(() => expect(games.requests).toHaveLength(1));
    expect(games.requests[0].path.player_id).toBe(String(LEBRON.id));
    expect(offsetOf(games.requests[0].query)).toBe(0);
    expect(limitOf(games.requests[0].query, 50)).toBe(50);
  });

  it("uses the duration token that the global reduced-motion rule zeros", () => {
    const css = readFileSync(
      resolve(process.cwd(), "src/components/stats-nav/StatsNav.module.css"),
      "utf8",
    );
    expect(css).toMatch(/var\(--duration-fast\)/);
  });
});

describe("the page's tables (criterion 13)", () => {
  it("each has a caption, scoped headers and its own scroll region", async () => {
    const { games } = openPlayer();
    await heading("LeBron James");
    await waitFor(() => expect(games.requests).toHaveLength(1));
    await screen.findByRole("heading", { level: 2, name: "Stats" });

    expect(main().querySelectorAll("table").length).toBeGreaterThanOrEqual(1);
    expect(tableProblems(main())).toEqual([]);
  });
});

describe("an unknown player", () => {
  it("renders a not-found message on a 404", async () => {
    openPlayer(999);

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /player not found/i,
      }),
    ).toBeVisible();
    expect(screen.queryByText(/unexpected application error/i)).toBeNull();
  });

  it("renders the not-found message for an id that is not a number, asking nothing", async () => {
    const { detail } = openPlayer("not-a-number");

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /player not found/i,
      }),
    ).toBeVisible();
    expect(detail.requests).toHaveLength(0);
  });

  it("renders an alert, not a crash, when the request fails", async () => {
    const detail = playerDetailStub([LEBRON]);
    detail.fail();
    renderAppAt(`/players/${LEBRON.id}`, "anonymous", [
      detail.handler,
      playerGamesStub().handler,
    ]);

    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByText(/unexpected application error/i)).toBeNull();
  });
});

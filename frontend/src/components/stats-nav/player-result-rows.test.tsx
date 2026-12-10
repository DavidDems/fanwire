/**
 * FRONTEND-073 (UI review F2, Stats › Players results): each player result
 * is one whole-row control, in `StatRow`'s list form.
 *
 * `PlayerResults` is rendered on its own with a stand-in adapter, as
 * `StatsNavigator.test.tsx` does: a link adapter (the Stats route's shape)
 * and a button adapter (the compose picker's shape).
 *
 * The interface this file pins:
 *
 * - Each result is an `li` with `StatRow.module.css`'s `.item`, rendered by
 *   `StatListRow` from `components/ui/StatRow.tsx`.
 * - The `li` holds exactly one interactive element: the adapter's
 *   `playerLink(id, name)`, named by the player's full name and nothing else.
 * - The muted line ("F · LAL · 2003-04 to 2024-25") is in the `li`, in an
 *   element with `.detail`, outside the control.
 * - The `li` ends with a chevron, an `aria-hidden` svg.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import { playersStub, testPlayerListItem } from "../../test/stats";
import rowStyles from "../ui/StatRow.module.css";
import { PlayerResults } from "./PlayerResults";
import type { StatsNavAdapter } from "./types";

const HARDEN = testPlayerListItem({
  id: 201935,
  first_name: "James",
  last_name: "Harden",
  position: "G",
  latest_team_abbreviation: "LAC",
  first_season: "2009-10",
  last_season: "2024-25",
});
const LEBRON = testPlayerListItem();

const links: StatsNavAdapter = {
  gameLink: (gameId: number, children: ReactNode) => (
    <a href={`#game-${gameId}`}>{children}</a>
  ),
  playerLink: (playerId: number, children: ReactNode) => (
    <a href={`#player-${playerId}`}>{children}</a>
  ),
};

const buttons: StatsNavAdapter = {
  gameLink: (_gameId: number, children: ReactNode) => (
    <button type="button">{children}</button>
  ),
  playerLink: (_playerId: number, children: ReactNode) => (
    <button type="button">{children}</button>
  ),
};

async function results(adapter: StatsNavAdapter): Promise<HTMLElement[]> {
  server.use(
    playersStub((q) => (q === "james" ? [HARDEN, LEBRON] : [])).handler,
  );
  render(
    <QueryClientProvider client={createTestQueryClient()}>
      <PlayerResults q="james" adapter={adapter} />
    </QueryClientProvider>,
  );
  const region = await screen.findByRole("region", { name: "Results" });
  await within(region).findByText("LeBron James");
  return within(region).getAllByRole("listitem");
}

function controls(item: HTMLElement): HTMLElement[] {
  return [
    ...within(item).queryAllByRole("link"),
    ...within(item).queryAllByRole("button"),
  ];
}

describe("a player result row", () => {
  it("is a StatRow list item", async () => {
    const items = await results(links);

    expect(items).toHaveLength(2);
    for (const item of items)
      expect(item.classList.contains(rowStyles.item), item.className).toBe(
        true,
      );
  });

  it("holds one link, named by the player alone, to the player", async () => {
    const items = await results(links);

    const each = items.map(controls);
    expect(each.map((found) => found.length)).toEqual([1, 1]);
    expect(each.map(([control]) => control.getAttribute("href"))).toEqual([
      `#player-${HARDEN.id}`,
      `#player-${LEBRON.id}`,
    ]);
    expect(each[0][0]).toHaveAccessibleName("James Harden");
    expect(each[1][0]).toHaveAccessibleName("LeBron James");
  });

  it("keeps the muted line in the row, outside the link", async () => {
    const [, lebron] = await results(links);
    const [link] = controls(lebron);

    const detail = lebron.querySelector(`.${rowStyles.detail}`);
    expect(detail).not.toBeNull();
    expect((detail?.textContent ?? "").trim()).toBe(
      "F · LAL · 2003-04 to 2024-25",
    );
    expect(link.contains(detail)).toBe(false);
    expect(detail?.contains(link)).toBe(false);
  });

  it("ends with a chevron", async () => {
    const items = await results(links);

    for (const item of items)
      expect(item.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
  });

  it("is one button, the row's only control, in the picker", async () => {
    const items = await results(buttons);

    for (const item of items) {
      expect(item.classList.contains(rowStyles.item)).toBe(true);
      const found = controls(item);
      expect(found).toHaveLength(1);
      expect(found[0].tagName).toBe("BUTTON");
      expect(
        found[0].contains(item.querySelector(`.${rowStyles.detail}`)),
      ).toBe(false);
    }
  });
});

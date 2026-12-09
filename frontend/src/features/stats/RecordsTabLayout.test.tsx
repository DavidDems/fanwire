/**
 * The records tab's layout, adjusted by hand after FRONTEND-031 (the human,
 * 2026-11-04):
 *
 * - **One title.** On the records home (Top records, Team, Player) the
 *   level's name is shown once, as its `h2`: the navigator's one-item
 *   breadcrumb ("Stats path"), which repeated it as plain text, is gone. A
 *   record's own level keeps its breadcrumb (`RecordLevel.test.tsx`).
 * - **The view bar's own row** (FRONTEND-071, UI review F10, which reverses
 *   the shared row of 2026-11-04): the Historical / Seasonal bar comes first,
 *   alone on its row, on every Records view. On Historical the Top records /
 *   Team / Player bar has a row of its own under the heading; on Seasonal
 *   the season picker's row follows the view bar; on a record's level, which
 *   has no group bar, it stays above the navigator. The view bar still
 *   switches a panel holding the records. The full order is
 *   `records-bars.test.tsx`'s.
 */
import { screen, within } from "@testing-library/react";
import { beforeAll, describe, expect, it } from "vitest";

import {
  groupBar,
  openRecords,
  panelOf,
  queryTablistHolding,
  viewBar,
} from "../../test/records-screen";

beforeAll(async () => {
  await import("./RecordsTab");
}, 30_000);

function follows(first: Node, second: Node): boolean {
  return Boolean(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

/** The nearest element holding both nodes. */
function commonParent(a: HTMLElement, b: HTMLElement): HTMLElement {
  let node: HTMLElement | null = a.parentElement;
  while (node !== null && !node.contains(b)) node = node.parentElement;
  if (node === null) throw new Error("no common parent");
  return node;
}

describe("one title on the records home", () => {
  for (const [path, title] of [
    ["/stats/records", "Top records"],
    ["/stats/records?group=team", "Team records"],
    ["/stats/records?group=player", "Player records"],
  ] as const) {
    it(`${title}: the h2 alone, no one-item breadcrumb`, async () => {
      openRecords(path);

      await screen.findByRole("heading", { level: 2, name: title });
      expect(
        screen.queryByRole("navigation", { name: "Stats path" }),
      ).toBeNull();
      expect(
        within(screen.getByRole("main")).queryAllByText(title, {
          selector: ":not(h2):not(h2 *)",
          ignore: "[role=tab], [role=tab] *, script, style",
        }),
      ).toEqual([]);
    });
  }
});

describe("the view bar has a row of its own, first (FRONTEND-071, F10)", () => {
  it("puts the view bar first and the group bar on its own row under the heading", async () => {
    openRecords();
    const heading = await screen.findByRole("heading", {
      level: 2,
      name: "Top records",
    });

    const group = groupBar();
    const view = viewBar();
    expect(follows(view, heading)).toBe(true);
    expect(follows(heading, group)).toBe(true);
    // No shared row: what holds both bars holds the heading between them.
    expect(commonParent(group, view).contains(heading)).toBe(true);
  });

  it("keeps the view bar switching a panel that holds the group bar and the records", async () => {
    openRecords();
    await screen.findByRole("heading", { level: 2, name: "Top records" });

    const panel = panelOf(viewBar());
    expect(panel.contains(groupBar())).toBe(true);
    expect(panel.contains(screen.getByRole("heading", { level: 2 }))).toBe(
      true,
    );
  });

  it("has the view bar above the records home's heading again", async () => {
    openRecords();
    const heading = await screen.findByRole("heading", {
      level: 2,
      name: "Top records",
    });

    expect(follows(viewBar(), heading)).toBe(true);
  });

  it("on Seasonal, puts the view bar above the season picker, not in its row", async () => {
    openRecords("/stats/records?view=seasonal");
    const select = await screen.findByRole("combobox", { name: "Season" });

    const view = viewBar();
    expect(follows(view, select)).toBe(true);
    const leaders = await screen.findByRole("heading", {
      level: 2,
      name: /leaders$/,
    });
    expect(
      commonParent(select, view).contains(leaders),
      "the view bar shares no row with the picker",
    ).toBe(true);
  });

  it("on a record's level, stays above the navigator, with no group bar", async () => {
    openRecords("/stats/records?record=team-best-season");
    await screen.findByRole("heading", {
      level: 2,
      name: "Best regular season",
    });

    expect(queryTablistHolding("Player")).toBeNull();
    const path = screen.getByRole("navigation", { name: "Stats path" });
    expect(follows(viewBar(), path)).toBe(true);
    expect(panelOf(viewBar()).contains(path)).toBe(true);
  });
});

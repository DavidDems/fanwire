/**
 * FRONTEND-071 (UI review F10): the Historical / Seasonal bar sits in one
 * place on every Records view, through the real route table, as a guest.
 *
 * The interface this file pins:
 *
 * - **First, alone.** On every Records view (the Historical home, a group
 *   tab, a record's level and Seasonal) the "Records view" bar is the first
 *   thing under the Stats tabs: no heading, tablist, link, button or field
 *   comes between the Stats tabs and it. It is alone on its row: the nearest
 *   element holding it and the next part of the view (the heading, the
 *   season select or the breadcrumb) also holds what follows that part, so
 *   it is the view's column, not a row of two.
 * - **One place.** The view bar's position in the DOM (its path of child
 *   indices from `main`) is the same in all four views.
 * - **Historical.** The view bar, then the navigator's heading ("Top
 *   records", "Team records"), then the "Top records / Team / Player" bar,
 *   then the search box, then the cards.
 * - **A record's level.** The view bar, then the breadcrumb ("Stats path"),
 *   then the record's heading; still no group bar.
 * - **Seasonal.** The view bar, then the season select, then
 *   "<season> leaders".
 */
import { screen, waitFor, within } from "@testing-library/react";
import { beforeAll, describe, expect, it } from "vitest";

import { recordDefinition } from "../../test/records";
import {
  findCardList,
  groupBar,
  openRecords,
  queryTablistHolding,
  searchBox,
  viewBar,
  type RecordsBar,
} from "../../test/records-screen";
import { NEWEST_SEASON } from "../../test/stats";

// As the other Records files: warm the lazy chunk outside any test.
beforeAll(async () => {
  await import("./RecordsTab");
}, 30_000);

/** Things a reader meets in a view, in the order they meet them. */
const PARTS =
  'h1, h2, h3, a[href], button, input, select, textarea, [role="tablist"], nav';

function follows(first: Node, second: Node): boolean {
  return Boolean(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

function expectInOrder(parts: [string, HTMLElement][]): void {
  for (let index = 1; index < parts.length; index += 1) {
    const [beforeName, before] = parts[index - 1];
    const [afterName, after] = parts[index];
    expect(
      follows(before, after),
      `${afterName} comes after ${beforeName}`,
    ).toBe(true);
  }
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function statsTabs(): HTMLElement {
  return screen.getByRole("navigation", { name: "Stats" });
}

/** The first part of the view after the Stats tabs. */
function firstPartAfterStatsTabs(): HTMLElement {
  const tabs = statsTabs();
  const first = Array.from(main().querySelectorAll<HTMLElement>(PARTS)).find(
    (element) => !tabs.contains(element) && follows(tabs, element),
  );
  if (first === undefined) throw new Error("nothing after the Stats tabs");
  return first;
}

/** The view bar's path of child indices from `main`. */
function pathFromMain(element: HTMLElement): number[] {
  const root = main();
  const path: number[] = [];
  let node: HTMLElement = element;
  while (node !== root) {
    const parent = node.parentElement;
    if (parent === null) throw new Error("the element is not in main");
    path.unshift(Array.from(parent.children).indexOf(node));
    node = parent;
  }
  return path;
}

/** The nearest element holding both nodes. */
function commonParent(a: HTMLElement, b: HTMLElement): HTMLElement {
  let node: HTMLElement | null = a.parentElement;
  while (node !== null && !node.contains(b)) node = node.parentElement;
  if (node === null) throw new Error("no common parent");
  return node;
}

/**
 * The view bar is first after the Stats tabs, and alone on its row: the
 * element holding it and `next` holds `after` too.
 */
function expectFirstAndAlone(next: HTMLElement, after: HTMLElement): void {
  const view = viewBar();
  const first = firstPartAfterStatsTabs();
  expect(
    first === view || view.contains(first),
    `the first thing under the Stats tabs is the view bar, not ${first.tagName} "${first.textContent?.trim()}"`,
  ).toBe(true);
  expect(
    commonParent(view, next).contains(after),
    "the view bar shares a row with the next part of the view",
  ).toBe(true);
}

async function historicalShown(
  path: string,
  bar: RecordsBar,
  title: string,
): Promise<{ heading: HTMLElement; cards: HTMLElement }> {
  openRecords(path);
  const heading = await screen.findByRole("heading", {
    level: 2,
    name: title,
  });
  const cards = await findCardList(bar);
  return { heading, cards };
}

async function recordShown(id: string): Promise<{
  heading: HTMLElement;
  crumbs: HTMLElement;
}> {
  openRecords(`/stats/records?record=${id}`);
  const heading = await screen.findByRole("heading", {
    level: 2,
    name: recordDefinition(id).title,
  });
  await waitFor(() => expect(main().querySelector("table")).not.toBeNull());
  return {
    heading,
    crumbs: screen.getByRole("navigation", { name: "Stats path" }),
  };
}

async function seasonalShown(): Promise<{
  select: HTMLElement;
  heading: HTMLElement;
}> {
  openRecords("/stats/records?view=seasonal");
  const heading = await screen.findByRole("heading", {
    level: 2,
    name: `${NEWEST_SEASON} leaders`,
  });
  return {
    select: screen.getByRole("combobox", { name: "Season" }),
    heading,
  };
}

describe("on Historical: view bar, heading, group bar, search, cards", () => {
  it.each([
    ["/stats/records", "top", "Top records"],
    ["/stats/records?group=team", "team", "Team records"],
    ["/stats/records?group=player", "player", "Player records"],
  ] as const)("at %s", async (path, bar, title) => {
    const { heading, cards } = await historicalShown(path, bar, title);

    expectInOrder([
      ["the Stats tabs", statsTabs()],
      ["the view bar", viewBar()],
      ["the heading", heading],
      ["the group bar", groupBar()],
      ["the search box", searchBox()],
      ["the cards", cards],
    ]);
    expectFirstAndAlone(heading, groupBar());
  });

  it("puts the group bar on a row of its own: not beside the view bar or the search box", async () => {
    const { heading } = await historicalShown(
      "/stats/records",
      "top",
      "Top records",
    );

    const group = groupBar();
    expect(commonParent(viewBar(), group).contains(heading)).toBe(true);
    expect(commonParent(group, searchBox()).contains(heading)).toBe(false);
    expect(
      within(group).queryByRole("searchbox"),
      "the search box is not in the group bar",
    ).toBeNull();
  });
});

describe("on a record's level: view bar, breadcrumb, heading", () => {
  it.each(["team-best-season", "player-points-game"])(
    "%s, with no group bar",
    async (id) => {
      const { heading, crumbs } = await recordShown(id);

      expect(queryTablistHolding("Player")).toBeNull();
      expectInOrder([
        ["the Stats tabs", statsTabs()],
        ["the view bar", viewBar()],
        ["the breadcrumb", crumbs],
        ["the heading", heading],
      ]);
      expectFirstAndAlone(crumbs, heading);
    },
  );
});

describe("on Seasonal: view bar, season select, leaders", () => {
  it("puts the season select on its own row under the view bar", async () => {
    const { select, heading } = await seasonalShown();

    expectInOrder([
      ["the Stats tabs", statsTabs()],
      ["the view bar", viewBar()],
      ["the season select", select],
      ["the leaders' heading", heading],
    ]);
    expectFirstAndAlone(select, heading);
  });
});

describe("one place on every Records view", () => {
  it("the view bar's position in the DOM is the same on the home, a group tab, a record's level and Seasonal", async () => {
    const paths: [string, number[]][] = [];

    let shown = openRecords("/stats/records");
    await findCardList("top");
    paths.push(["Historical home", pathFromMain(viewBar())]);
    shown.unmount();

    shown = openRecords("/stats/records?group=team");
    await findCardList("team");
    paths.push(["a group tab", pathFromMain(viewBar())]);
    shown.unmount();

    shown = openRecords("/stats/records?record=team-best-season");
    await screen.findByRole("heading", {
      level: 2,
      name: recordDefinition("team-best-season").title,
    });
    await waitFor(() => expect(main().querySelector("table")).not.toBeNull());
    paths.push(["a record's level", pathFromMain(viewBar())]);
    shown.unmount();

    openRecords("/stats/records?view=seasonal");
    await screen.findByRole("heading", {
      level: 2,
      name: `${NEWEST_SEASON} leaders`,
    });
    paths.push(["Seasonal", pathFromMain(viewBar())]);

    const [, home] = paths[0];
    for (const [view, path] of paths)
      expect(path, `the view bar's place on ${view}`).toEqual(home);
  });
});

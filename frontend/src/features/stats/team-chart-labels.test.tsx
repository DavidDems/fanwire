/**
 * FRONTEND-070 (UI review F5): the team level's record chart keeps its labels
 * at 14 px at every width, through the real route table.
 *
 * jsdom lays nothing out, so this pins the structure that makes the labels
 * unscalable, and the rules from `StatsNav.module.css` (read through the
 * classes the chart's elements carry, `verification.md` §2c):
 *
 * - no `svg` in the chart has a `viewBox`, the one that draws the labels
 *   included: SVG user units are then CSS pixels, and nothing scales;
 * - the month labels are still `<text>` elements inside the `img` named
 *   "Wins and losses after each game, <team>, <season>"; "Wins" and "Losses"
 *   are still drawn (inside the `img` or in the axis column beside it);
 * - every label's font size is `var(--font-size-sm)` (a class it or an
 *   ancestor inside the chart carries);
 * - bars and month labels take `x` in percentages of the plot's width;
 * - a month gets a label only when it is at least 15 % of the plot's width
 *   from the previous label: over a full season whose October holds four games
 *   of 82, November's first game is under 5 % along, so there are fewer
 *   labels than months, in calendar order, the first October's;
 * - the chart's height is fixed in `rem` (every `height` its `svg`'s classes
 *   declare is a `rem` length, at every width), and the axis labels sit in a
 *   fixed `4rem` column (a `4rem` width, flex basis or grid column on the
 *   chart's elements).
 */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import navStyles from "../../components/stats-nav/StatsNav.module.css";
import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import {
  allBlocks,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";
import { lastCompoundClasses } from "../../test/module-css";
import {
  CELTICS,
  championStub,
  fullTeamSeason,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
} from "../../test/stats";

const SEASON = "2023-24";
const CHART_NAME = `Wins and losses after each game, ${CELTICS.name}, ${SEASON}`;
const MONTHS = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr"];

function openFullSeason() {
  renderAppAt(
    `/stats/seasons?season=${SEASON}&team=${CELTICS.id}`,
    "anonymous",
    [
      teamsAre(statsTeams()),
      seasonsStub().handler,
      championStub({ [SEASON]: testChampion(SEASON) }).handler,
      standingsStub().handler,
      teamSeasonStub((_teamId, season) => fullTeamSeason(CELTICS, season))
        .handler,
    ],
  );
}

async function chartImage(): Promise<Element> {
  return screen.findByRole("img", { name: CHART_NAME });
}

/**
 * The chart's own container: the nearest ancestor of the `img` that also
 * holds the "Wins" and "Losses" labels.
 */
function chartContainer(img: Element): Element {
  let current: Element | null = img;
  while (current !== null) {
    const scope = within(current as HTMLElement);
    if (
      scope.queryAllByText("Wins", { exact: true }).length > 0 &&
      scope.queryAllByText("Losses", { exact: true }).length > 0
    )
      return current;
    current = current.parentElement;
  }
  throw new Error("no element holds the chart and its axis labels");
}

/** The element whose own text is exactly `label`, inside `root`. */
function labelElement(root: Element, label: string): Element {
  const found = within(root as HTMLElement).getAllByText(label, {
    exact: true,
  });
  expect(found, `one "${label}" label`).toHaveLength(1);
  return found[0];
}

/** The month labels: `<text>` in the img whose text is a month. */
function monthLabels(img: Element): SVGTextElement[] {
  return [...img.querySelectorAll("text")].filter((text) =>
    MONTHS.includes((text.textContent ?? "").trim()),
  );
}

function percent(value: string | null): number {
  expect(value, "an x in percent").toMatch(/^-?\d+(\.\d+)?%$/);
  return Number.parseFloat(value ?? "");
}

const NAV_CSS = "components/stats-nav/StatsNav.module.css";

function navRules(): CssBlock[] {
  return allBlocks(parseCss(readSrcFile(NAV_CSS))).filter(
    (block) => !block.prelude.startsWith("@"),
  );
}

/** Every value StatsNav.module.css declares for `property` on a class `element` carries. */
function declaredOn(element: Element, property: string): string[] {
  return navRules()
    .filter((rule) =>
      selectors(rule).some((selector) =>
        lastCompoundClasses(selector).some((name) =>
          element.classList.contains(navStyles[name]),
        ),
      ),
    )
    .flatMap((rule) =>
      rule.declarations
        .filter((declaration) => declaration.property === property)
        .map((declaration) => normaliseValue(declaration.value)),
    );
}

/** `element` and its ancestors up to and including `root`. */
function lineage(element: Element, root: Element): Element[] {
  const found: Element[] = [];
  let current: Element | null = element;
  while (current !== null) {
    found.push(current);
    if (current === root) break;
    current = current.parentElement;
  }
  return found;
}

describe("the team chart's labels never scale (F5)", () => {
  it("draws the labels in an svg with no viewBox, and no svg in the chart has one", async () => {
    openFullSeason();
    const img = await chartImage();
    const chart = chartContainer(img);

    for (const label of ["Wins", "Losses"]) {
      const element = labelElement(chart, label);
      const svg = element.closest("svg");
      if (svg !== null) expect(svg).not.toHaveAttribute("viewBox");
    }
    const months = monthLabels(img);
    expect(months.length).toBeGreaterThan(0);
    for (const month of months)
      expect(month.closest("svg")).not.toHaveAttribute("viewBox");
    const svgs = [
      ...(img.tagName.toLowerCase() === "svg" ? [img] : []),
      ...chart.querySelectorAll("svg"),
    ];
    expect(svgs.length).toBeGreaterThan(0);
    for (const svg of svgs) expect(svg).not.toHaveAttribute("viewBox");
  });

  it("keeps the month labels as <text> inside the named img", async () => {
    openFullSeason();
    const img = await chartImage();

    const months = monthLabels(img);
    expect(months.length).toBeGreaterThanOrEqual(2);
    for (const month of months) {
      expect(month.tagName.toLowerCase()).toBe("text");
      expect(img.contains(month)).toBe(true);
    }
  });

  it("names a month only 15 % or more from the previous label: fewer labels than months, in order", async () => {
    openFullSeason();
    const img = await chartImage();

    const months = monthLabels(img);
    const names = months.map((month) => (month.textContent ?? "").trim());
    const xs = months.map((month) => percent(month.getAttribute("x")));

    expect(names.length).toBeLessThan(MONTHS.length);
    expect(names[0]).toBe("Oct");
    expect(names).not.toContain("Nov");
    expect(names).toEqual(MONTHS.filter((month) => names.includes(month)));
    for (let index = 1; index < xs.length; index += 1)
      expect(
        xs[index] - xs[index - 1],
        `${names[index]} is 15 % or more after ${names[index - 1]}`,
      ).toBeGreaterThanOrEqual(15);
    for (const x of xs) {
      expect(x).toBeGreaterThanOrEqual(0);
      expect(x).toBeLessThanOrEqual(100);
    }
  });

  it("positions the bars in percentages of the plot's width", async () => {
    openFullSeason();
    const img = await chartImage();

    const bars = [...img.querySelectorAll("rect")];
    expect(bars.length).toBeGreaterThanOrEqual(82);
    for (const bar of bars) percent(bar.getAttribute("x"));
  });

  it("sizes every label at var(--font-size-sm)", async () => {
    openFullSeason();
    const img = await chartImage();
    const chart = chartContainer(img);

    const labels = [
      labelElement(chart, "Wins"),
      labelElement(chart, "Losses"),
      ...monthLabels(img),
    ];
    for (const label of labels) {
      const sizes = lineage(label, chart).flatMap((element) =>
        declaredOn(element, "font-size"),
      );
      expect(sizes, `${label.textContent}'s font size`).toContain(
        "var(--font-size-sm)",
      );
      for (const size of sizes)
        expect(size, `${label.textContent}'s font size`).toBe(
          "var(--font-size-sm)",
        );
    }
  });

  it("fixes the chart's height in rem and gives the axis labels a 4rem column", async () => {
    openFullSeason();
    const img = await chartImage();
    const chart = chartContainer(img);

    const heights = declaredOn(img, "height");
    expect(heights.length, "the chart's svg declares a height").toBeGreaterThan(
      0,
    );
    for (const height of heights) expect(height).toMatch(/^\d+(\.\d+)?rem$/);

    // The chart's container, its ancestors in the page and its descendants.
    const elements = [
      ...lineage(chart, screen.getByRole("main")),
      ...chart.querySelectorAll("*"),
    ];
    const column = elements.flatMap((element) =>
      [
        "width",
        "inline-size",
        "flex",
        "flex-basis",
        "grid-template-columns",
      ].flatMap((property) => declaredOn(element, property)),
    );
    expect(column.some((value) => /(^|[\s(])4rem\b/.test(value))).toBe(true);
  });
});

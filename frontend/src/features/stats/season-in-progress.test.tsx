/**
 * FRONTEND-070 (UI review F4): the season level's champion place, in its four
 * states, through the real route table.
 *
 * The interface this file pins (the season level renders straight after the
 * navigator's "<season> season" heading, then its Standings section):
 *
 * - **In progress** (`GET …/champion` answers `champion: null`): one `<p>`
 *   reading "Season in progress", the level's first element (straight after
 *   the heading, straight before the Standings section), drawn in
 *   `--color-text-muted` (its class's rule in `StatsNav.module.css`). No
 *   "Champion" heading, no region named "Champion", no `EmptyState` (its court
 *   art) and no "no champion" text.
 * - **Finished**: the "Champion" section, unchanged: a region named by its
 *   "Champion" heading, naming the champion, the runner-up and the result.
 * - **Loading**: the place holds one line, the `StatusLine` "Loading the
 *   champion…", with no heading.
 * - **Failed**: the `InlineAlert` alone in that place, with no heading; the
 *   standings still render.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { describe, expect, it } from "vitest";

import emptyStateStyles from "../../components/ui/EmptyState.module.css";
import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import {
  allBlocks,
  isAtRule,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
} from "../../test/css";
import { lastCompoundClasses } from "../../test/module-css";
import navStyles from "../../components/stats-nav/StatsNav.module.css";
import {
  MAVERICKS,
  NEWEST_SEASON,
  championStub,
  noChampion,
  seasonsStub,
  standingsStub,
  statsTeams,
  testChampion,
  type Stub,
} from "../../test/stats";

function openSeason(
  season: string,
  tweak: (champion: Stub) => void = () => {},
) {
  const champion = championStub({ "2023-24": testChampion("2023-24") });
  tweak(champion);
  renderAppAt(`/stats/seasons?season=${season}`, "anonymous", [
    teamsAre(statsTeams()),
    seasonsStub().handler,
    champion.handler,
    standingsStub().handler,
  ]);
  return { champion };
}

async function seasonHeading(season: string): Promise<HTMLElement> {
  return screen.findByRole("heading", {
    level: 2,
    name: `${season} season`,
  });
}

async function standingsSection(): Promise<HTMLElement> {
  return screen.findByRole("region", { name: "Standings" });
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

/** No "Champion" heading or region, no EmptyState art, no "no champion" text. */
function expectNoChampionBlock(): void {
  expect(screen.queryByRole("heading", { name: /champion/i })).toBeNull();
  expect(screen.queryByRole("region", { name: /champion/i })).toBeNull();
  expect(
    main().getElementsByClassName(emptyStateStyles.empty).length,
    "no EmptyState",
  ).toBe(0);
  expect(main().textContent).not.toMatch(/no champion/i);
}

/** Whether a class `element` carries has a StatsNav.module.css rule setting `color` to `value`. */
function hasColourRule(element: Element, value: string): boolean {
  return allBlocks(
    parseCss(readSrcFile("components/stats-nav/StatsNav.module.css")),
  )
    .filter((block) => !isAtRule(block))
    .filter((block) =>
      block.declarations.some(
        (declaration) =>
          declaration.property === "color" &&
          normaliseValue(declaration.value) === value,
      ),
    )
    .flatMap((block) => selectors(block))
    .filter((selector) => !/:/.test(selector))
    .flatMap((selector) => lastCompoundClasses(selector))
    .some((name) => element.classList.contains(navStyles[name]));
}

describe("a season in progress (champion: null)", () => {
  it("shows one muted <p> 'Season in progress' as the level's first element", async () => {
    openSeason(NEWEST_SEASON);
    const heading = await seasonHeading(NEWEST_SEASON);
    const standings = await standingsSection();

    const line = await screen.findByText("Season in progress");
    expect(line.tagName).toBe("P");
    expect(line.textContent?.trim()).toBe("Season in progress");
    expect(heading.nextElementSibling).toBe(line);
    expect(line.nextElementSibling).toBe(standings);
    expect(line).not.toHaveAttribute("role");
    expect(hasColourRule(line, "var(--color-text-muted)")).toBe(true);
  });

  it("has no Champion heading or region, no EmptyState art and no 'no champion' line", async () => {
    openSeason(NEWEST_SEASON);
    await screen.findByText("Season in progress");

    expectNoChampionBlock();
  });

  it("does the same for any season the API answers without a champion", async () => {
    const { champion } = openSeason("2022-23");

    await screen.findByText("Season in progress");
    expectNoChampionBlock();
    expect(champion.requests.map((request) => request.path.season)).toEqual([
      "2022-23",
    ]);
    // The fixture's answer for it, for the reader.
    expect(noChampion("2022-23").champion).toBeNull();
  });
});

describe("a finished season", () => {
  it("keeps the Champion section: its heading names the region, with the champion, the runner-up and the result", async () => {
    openSeason("2023-24");

    const champion = await screen.findByRole("region", { name: "Champion" });
    expect(
      within(champion).getByRole("heading", { name: "Champion" }),
    ).toBeVisible();
    await within(champion).findByText(/Boston Celtics/);
    expect(champion.textContent).toContain(MAVERICKS.name);
    expect(champion.textContent).toContain("4-1");
    expect(screen.queryByText("Season in progress")).toBeNull();
  });
});

describe("while the champion loads", () => {
  it("holds the place with one line, the StatusLine 'Loading the champion…', and no heading", async () => {
    let release: () => void = () => {};
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    renderAppAt(`/stats/seasons?season=${NEWEST_SEASON}`, "anonymous", [
      teamsAre(statsTeams()),
      seasonsStub().handler,
      standingsStub().handler,
      http.get("*/events/seasons/:season/champion", async () => {
        await held;
        return HttpResponse.json(noChampion(NEWEST_SEASON));
      }),
    ]);
    const heading = await seasonHeading(NEWEST_SEASON);
    const standings = await standingsSection();

    const status = await screen.findByText("Loading the champion…");
    const line = status.closest("p");
    expect(line).not.toBeNull();
    expect(line).toHaveAttribute("role", "status");
    expect(heading.nextElementSibling).toBe(line);
    expect(line?.nextElementSibling).toBe(standings);
    expect(screen.queryByRole("heading", { name: /champion/i })).toBeNull();
    expect(screen.queryByRole("region", { name: /champion/i })).toBeNull();

    release();
    await screen.findByText("Season in progress");
    expect(screen.queryByText("Loading the champion…")).toBeNull();
  });
});

describe("when the champion read fails", () => {
  it("shows the InlineAlert alone in its place, no heading, and the standings still render", async () => {
    openSeason(NEWEST_SEASON, (champion) => champion.fail());
    const heading = await seasonHeading(NEWEST_SEASON);
    const standings = await standingsSection();

    const alert = await within(main()).findByRole("alert");
    expect(heading.nextElementSibling).toBe(alert);
    expect(alert.nextElementSibling).toBe(standings);
    expect(screen.queryByRole("heading", { name: /champion/i })).toBeNull();
    expect(screen.queryByRole("region", { name: /champion/i })).toBeNull();
    expect(screen.queryByText("Season in progress")).toBeNull();
    await waitFor(() =>
      expect(within(standings).getAllByRole("table")).toHaveLength(2),
    );
  });
});

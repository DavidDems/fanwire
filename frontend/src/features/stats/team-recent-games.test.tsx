/**
 * FRONTEND-070 (UI review F6): a team level shows its five most recent played
 * games, dated, and "Show all N games", on Stats (links, through the real
 * route table) and in the compose picker's shape (buttons).
 *
 * The interface this file pins (fixture: `inProgressTeamSeason`, 24 games
 * newest first, the two newest scheduled 0–0):
 *
 * - **By default** the result list holds the five most recent played games:
 *   the first five with a score that is not 0–0, in the API's order. No
 *   scheduled game shows.
 * - **Each card** keeps today's form (the matchup, the W or L, one control:
 *   a link to `/games/<id>?season=…` on Stats, a button in the picker). Its
 *   second line is the date as `EEE d MMM` ("Tue 3 Dec"), then the score; the
 *   game's label and sub-label follow the score only when the game has a label
 *   or a `game_type` other than "regular" (then the type in words). "Regular
 *   season" no longer appears on a regular game's card.
 * - **Under the cards**, one `ExpandToggle` "Show all 24 games" (N is every
 *   game the API sent, scheduled ones included), `aria-expanded` false,
 *   `aria-controls` naming the list or an element holding it. Pressed, the
 *   list holds all 24 in the API's order, the button reads "Show fewer games"
 *   with `aria-expanded` true and keeps focus; pressed again, the five.
 * - With five or fewer games there is no such control.
 * - It makes no request: the team season is read once.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState, type ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { StatsNavigator } from "../../components/stats-nav/StatsNavigator";
import type {
  StatsLevel,
  StatsNavAdapter,
} from "../../components/stats-nav/types";
import { teamsAre } from "../../test/auth";
import { renderAppAt } from "../../test/app-route";
import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import {
  CELTICS,
  championStub,
  inProgressTeamSeason,
  seasonsStub,
  standingsStub,
  statsTeams,
  teamSeasonStub,
  testChampion,
  testTeamSeason,
  type TeamSeasonOut,
} from "../../test/stats";

const SEASON = "2024-25";
const EN_DASH = String.fromCodePoint(0x2013);
const FIXTURE = inProgressTeamSeason(CELTICS, SEASON);
const ALL_IDS = FIXTURE.games.map((game) => game.game_id);
const RECENT_IDS = [9302, 9303, 9304, 9305, 9306];

/** The five most recent played games' second lines, as the cards show them. */
const RECENT: { id: number; date: string; score: string; label?: string }[] = [
  {
    id: 9302,
    date: "Tue 3 Dec",
    score: `98${EN_DASH}107`,
    label: "Emirates NBA Cup",
  },
  { id: 9303, date: "Sun 1 Dec", score: `100${EN_DASH}110` },
  {
    id: 9304,
    date: "Fri 29 Nov",
    score: `110${EN_DASH}100`,
    label: "Playoffs",
  },
  { id: 9305, date: "Wed 27 Nov", score: `100${EN_DASH}110` },
  { id: 9306, date: "Mon 25 Nov", score: `110${EN_DASH}100` },
];

function openTeam(data: TeamSeasonOut = FIXTURE) {
  const teamSeason = teamSeasonStub(() => data);
  renderAppAt(
    `/stats/seasons?season=${data.season}&team=${CELTICS.id}`,
    "anonymous",
    [
      teamsAre(statsTeams()),
      seasonsStub().handler,
      championStub({ "2023-24": testChampion("2023-24") }).handler,
      standingsStub().handler,
      teamSeason.handler,
    ],
  );
  return { teamSeason, user: userEvent.setup() };
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function controlsIn(element: HTMLElement): HTMLElement[] {
  return [
    ...within(element).queryAllByRole("link"),
    ...within(element).queryAllByRole("button"),
  ];
}

/** The game id a card's control leads to: its link's path, or its name's order in the fixture. */
function linkedId(control: HTMLElement): number {
  const href = control.getAttribute("href");
  if (href === null) throw new Error("not a link");
  const found = /^\/games\/(\d+)$/.exec(
    new URL(href, "http://x.test").pathname,
  );
  if (found === null) throw new Error(`not a game link: ${href}`);
  return Number(found[1]);
}

/** The list of result cards: items whose one control is named Won, Lost or Not played yet. */
async function resultList(root: HTMLElement = main()): Promise<HTMLElement> {
  let found: HTMLElement | undefined;
  await waitFor(() => {
    found = within(root)
      .queryAllByRole("list")
      .find((list) =>
        within(list)
          .queryAllByRole("listitem")
          .some((item) =>
            controlsIn(item).some((control) =>
              /\b(Won|Lost|Not played yet)\b/.test(
                control.getAttribute("aria-label") ?? control.textContent ?? "",
              ),
            ),
          ),
      );
    expect(found, "a list of the team's games").toBeDefined();
  });
  return found as HTMLElement;
}

function items(list: HTMLElement): HTMLElement[] {
  return within(list).getAllByRole("listitem");
}

function text(element: Element): string {
  return (element.textContent ?? "").replace(/\s+/g, " ").trim();
}

/** Each card's one control, failing unless it is exactly one. */
function cardControls(list: HTMLElement): HTMLElement[] {
  return items(list).map((item) => {
    const controls = controlsIn(item);
    expect(controls, "one control per card").toHaveLength(1);
    return controls[0];
  });
}

function showAll(root: HTMLElement = main()): HTMLElement {
  return within(root).getByRole("button", { name: /^Show all \d+ games$/ });
}

function expectControls(button: HTMLElement, list: HTMLElement): void {
  const id = button.getAttribute("aria-controls") ?? "";
  expect(id, "aria-controls").not.toBe("");
  const target = document.getElementById(id);
  expect(target, `#${id} exists`).not.toBeNull();
  expect(target?.contains(list)).toBe(true);
}

describe("the five most recent played games (F6)", () => {
  it("lists the first five games with a score, in the API's order, each one link", async () => {
    openTeam();
    const list = await resultList();

    const controls = cardControls(list);
    expect(controls.map((control) => control.tagName)).toEqual(
      Array(5).fill("A"),
    );
    expect(controls.map(linkedId)).toEqual(RECENT_IDS);
    for (const control of controls)
      expect(control).not.toHaveAccessibleName(/Not played yet/);
    expect(text(list)).not.toContain(`0${EN_DASH}0`);
  });

  it.each(RECENT)(
    "game $id: its second line is the date ($date), then the score",
    async ({ id, date, score }) => {
      openTeam();
      const list = await resultList();
      const control = cardControls(list).find((c) => linkedId(c) === id);
      if (control === undefined) throw new Error(`no card for game ${id}`);

      const shown = text(control);
      expect(shown).toContain(date);
      expect(shown).toContain(score);
      expect(shown.indexOf(date)).toBeLessThan(shown.indexOf(score));
      expect(control).toHaveAccessibleName(expect.stringContaining(date));
    },
  );

  it("adds the label after the score only for a labelled or non-regular game; never 'Regular season'", async () => {
    openTeam();
    const list = await resultList();
    const controls = cardControls(list);

    for (const { id, score, label } of RECENT) {
      const control = controls.find((c) => linkedId(c) === id);
      if (control === undefined) throw new Error(`no card for game ${id}`);
      const shown = text(control);
      if (label === undefined) {
        expect(shown.endsWith(score), `${id} ends with its score`).toBe(true);
      } else {
        expect(shown).toContain(label);
        expect(shown.indexOf(label)).toBeGreaterThan(shown.indexOf(score));
      }
    }
    const cup = controls.find((c) => linkedId(c) === 9302);
    expect(text(cup as HTMLElement)).toContain("East Group B");
    expect(text(list)).not.toMatch(/Regular season/);
    expect(
      controls.some((control) =>
        /Regular season/.test(
          control.getAttribute("aria-label") ?? control.textContent ?? "",
        ),
      ),
    ).toBe(false);
  });
});

describe("Show all N games (F2's ExpandToggle on a team's games)", () => {
  it("sits under the cards, reads 'Show all 24' (scheduled games counted), collapsed, controlling the list", async () => {
    openTeam();
    const list = await resultList();

    const button = showAll();
    expect(button).toHaveAccessibleName("Show all 24 games");
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(
      list.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING,
      "the control comes after the cards",
    ).toBeTruthy();
    expect(list.contains(button)).toBe(false);
    expectControls(button, list);
  });

  it("pressed, lists all 24 in the API's order, each still one link, and reads 'Show fewer games' with focus kept", async () => {
    const { user } = openTeam();
    await resultList();

    await user.click(showAll());

    const button = screen.getByRole("button", { name: "Show fewer games" });
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveFocus();
    const list = await resultList();
    const controls = cardControls(list);
    expect(controls.map(linkedId)).toEqual(ALL_IDS);
    for (const control of controls) expect(control.tagName).toBe("A");
    expect(controls[0]).toHaveAccessibleName(/Not played yet/);
    expectControls(button, list);
  });

  it("pressed again, returns to the five", async () => {
    const { user } = openTeam();
    await resultList();

    await user.click(showAll());
    await user.click(screen.getByRole("button", { name: "Show fewer games" }));

    const button = showAll();
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
    expect(cardControls(await resultList()).map(linkedId)).toEqual(RECENT_IDS);
  });

  it("makes no request: the team season is read once", async () => {
    const { teamSeason, user } = openTeam();
    await resultList();

    await user.click(showAll());
    await user.click(screen.getByRole("button", { name: "Show fewer games" }));
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(teamSeason.requests).toHaveLength(1);
  });

  it("is absent with five games or fewer", async () => {
    openTeam(testTeamSeason(CELTICS, "2023-24"));
    const list = await resultList();

    expect(items(list)).toHaveLength(3);
    expect(
      within(main()).queryByRole("button", { name: /show (all|fewer)/i }),
    ).toBeNull();
  });
});

describe("in the compose picker's shape (select mode, no levelHref)", () => {
  const pickerAdapter: StatsNavAdapter = {
    gameLink: (gameId: number, children: ReactNode) => (
      <a href={`#game-${gameId}`}>{children}</a>
    ),
    playerLink: (playerId: number, children: ReactNode) => (
      <a href={`#player-${playerId}`}>{children}</a>
    ),
  };

  function Harness({ opened }: { opened: StatsLevel[] }) {
    const [stack, setStack] = useState<StatsLevel[]>([
      { kind: "season", season: SEASON, conf: "all" },
      { kind: "team", season: SEASON, teamId: CELTICS.id },
    ]);
    return (
      <main>
        <StatsNavigator
          stack={stack}
          adapter={pickerAdapter}
          selectMode
          open={(level) => {
            opened.push(level);
            setStack((current) => [...current, level]);
          }}
          replace={(level) =>
            setStack((current) => [...current.slice(0, -1), level])
          }
          pop={(toDepth) => setStack((current) => current.slice(0, toDepth))}
          levelViews={{
            name: (level) =>
              level.kind === "game" ? `Game ${level.gameId}` : null,
            view: (level) =>
              level.kind === "game" ? <p>Game level {level.gameId}</p> : null,
          }}
        />
      </main>
    );
  }

  function renderPicker() {
    server.use(
      teamsAre(statsTeams()),
      seasonsStub().handler,
      championStub().handler,
      standingsStub().handler,
      teamSeasonStub(() => FIXTURE).handler,
    );
    const opened: StatsLevel[] = [];
    render(
      <QueryClientProvider client={createTestQueryClient()}>
        <Harness opened={opened} />
      </QueryClientProvider>,
    );
    return { opened, user: userEvent.setup() };
  }

  /** The picker's cards are buttons: the result list's items, with no links. */
  async function pickerCards(): Promise<HTMLElement[]> {
    const list = await resultList(screen.getByRole("main"));
    return items(list).map((item) => {
      expect(within(item).queryAllByRole("link")).toEqual([]);
      const buttons = within(item).getAllByRole("button");
      expect(buttons, "one button per card").toHaveLength(1);
      return buttons[0];
    });
  }

  it("shows the five, each card one button with its date, and Show all 24 games", async () => {
    const { user } = renderPicker();

    const cards = await pickerCards();
    expect(cards).toHaveLength(5);
    RECENT.forEach(({ date, score }, index) => {
      expect(cards[index]).toHaveAccessibleName(expect.stringContaining(date));
      expect(cards[index]).toHaveAccessibleName(expect.stringContaining(score));
    });

    const button = showAll(screen.getByRole("main"));
    expect(button).toHaveAccessibleName("Show all 24 games");
    expect(button).toHaveAttribute("aria-expanded", "false");
    await user.click(button);

    expect(
      screen.getByRole("button", { name: "Show fewer games" }),
    ).toHaveAttribute("aria-expanded", "true");
    expect(await pickerCards()).toHaveLength(24);
  });

  it("opens the game's level from a card", async () => {
    const { opened, user } = renderPicker();

    const cards = await pickerCards();
    await user.click(cards[0]);

    expect(opened).toEqual([{ kind: "game", gameId: 9302 }]);
  });
});

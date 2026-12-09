/**
 * FRONTEND-072 (UI review F11): Records > Seasonal's leader cards are the
 * record card's stretched `StatCard`. Through the real route table, as a
 * guest; the data is `test/leader-boards.ts`'s.
 *
 * The interface this file pins:
 *
 * - **One control.** Each leader card is `StatsNav.module.css`'s stretched
 *   card (`.card` and `.cardStretched`, the record card's hover and focus
 *   fill). Its one control, and its one tab stop, is its View all `button`,
 *   named "View all <board title> leaders", reading "View all" and ending in
 *   FRONTEND-069's `LinkChevron` (a hidden svg after the text). No player's
 *   name is a link: the card holds no `a`.
 * - **Nothing underlined, nothing link-coloured.** The View all button
 *   resolves to `text-decoration: none`, and not to `--color-link` (dark
 *   `--color-link` must never sit on the card's hover fill).
 * - **An entry** (the top three): line 1 the name, then the value pushed to
 *   the line's end (a rule on the value or around it sets an `auto` start
 *   margin, the name grows, or the line spaces its items between). The
 *   leader's value, and any value tied with it, resolves to
 *   `--font-size-lg` and `--font-weight-semibold`; a value below the
 *   leader's to regular. Line 2, muted (`--color-text-muted`,
 *   `--font-size-sm`), reads "<teams, joined by ', '> · <n> games", and on a
 *   percentage board " · <made>–<attempted>" after it.
 * - **No leader:** "No player qualifies yet." and no View all.
 * - **The click** on View all opens the board's dialog, titled
 *   "<board title> leaders, <season>".
 *
 * That the whole card is the button's hit area (its `::after`), and the
 * hover fill and focus ring, are the Director's browser check; jsdom computes
 * no CSS, so styles are resolved from the stylesheets by `test/record-cards.ts`.
 */
import { waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it } from "vitest";

import nav from "../../components/stats-nav/StatsNav.module.css";
import {
  COMPLETE_SEASON,
  DEFAULT_BOARDS,
  GAFFORD,
  GIANNIS,
  HALIBURTON,
  IN_PROGRESS_SEASON,
  LUKA,
  SIMMONS,
  YOUNG,
  boardName,
  leaderName,
  type BoardLeaderOut,
  type BoardStat,
} from "../../test/leader-boards";
import {
  REGULAR,
  SEMIBOLD,
  chain,
  holding,
  ownStyle,
  styleOf,
} from "../../test/record-cards";
import {
  elementWithText,
  norm,
  openRecords,
  panelOf,
  viewBar,
} from "../../test/records-screen";
import { openDialog } from "../../test/thread";

// As the other records files: warm the lazy Records chunk outside any test.
beforeAll(async () => {
  await import("./RecordsTab");
}, 30_000);

const FOCUSABLE =
  'a[href], button, input, select, textarea, summary, [tabindex]:not([tabindex="-1"])';

const seasonalAt = (season: string) =>
  `/stats/records?view=seasonal&season=${season}`;

/** The Seasonal panel's leader cards, outside any dialog. */
function shownCards(): HTMLElement[] {
  return [
    ...panelOf(viewBar()).querySelectorAll<HTMLElement>(`.${nav.cards} > li`),
  ].filter((card) => card.closest("dialog") === null);
}

function titleOf(card: HTMLElement): string {
  return norm(within(card).getByRole("heading", { level: 3 }).textContent);
}

/**
 * The shown cards, once each has its top three or its "no player" line. How
 * many show by default is `leader-boards-default.test.tsx`'s; every card
 * shown here is held to F11.
 */
async function findCards(): Promise<HTMLElement[]> {
  let cards: HTMLElement[] = [];
  await waitFor(
    () => {
      cards = shownCards();
      expect(cards.length, "the default leader cards").toBeGreaterThanOrEqual(
        DEFAULT_BOARDS.length,
      );
      for (const card of cards)
        expect(
          card.querySelector("ol") !== null ||
            norm(card.textContent).includes("No player qualifies yet."),
        ).toBe(true);
    },
    { timeout: 3000 },
  );
  return cards;
}

async function findCard(stat: BoardStat): Promise<HTMLElement> {
  const title = boardName(stat).title;
  const card = (await findCards()).find((each) => titleOf(each) === title);
  expect(card, `no card titled "${title}"`).toBeDefined();
  return card as HTMLElement;
}

function entriesOf(card: HTMLElement): HTMLElement[] {
  const lists = card.querySelectorAll("ol");
  expect(lists, "a card holds one list of its top entries").toHaveLength(1);
  return [...lists[0].children].filter(
    (child): child is HTMLElement => child.tagName === "LI",
  );
}

/** An entry's line 1: the element holding both the name and the value. */
function lineOne(entry: HTMLElement, who: BoardLeaderOut, value: string) {
  const name = holding(entry, leaderName(who));
  const figure = holding(entry, value);
  const line = chain(name, entry).find((element) => element.contains(figure));
  expect(line, `${leaderName(who)} and ${value} share no line`).toBeDefined();
  return { name, figure, line: line as HTMLElement };
}

/**
 * Whether `figure` is pushed to the end of `line`: an `auto` start margin on
 * it or around it in the line, a growing name, or a line that spaces its
 * items between.
 */
function pushedToEnd(
  line: HTMLElement,
  name: HTMLElement,
  figure: HTMLElement,
): boolean {
  const inLine = (element: Element) =>
    element !== line && line.contains(element);
  const autoMargin = chain(figure, line)
    .filter(inLine)
    .some((element) =>
      ["margin-left", "margin-inline-start"].some(
        (property) => ownStyle(element, property) === "auto",
      ),
    );
  const grows = chain(name, line)
    .filter(inLine)
    .some((element) => {
      const grow = ownStyle(element, "flex-grow");
      const flex = ownStyle(element, "flex");
      return (
        (grow !== undefined && Number(grow) >= 1) ||
        (flex !== undefined && /^(auto|[1-9]\d*(\.\d+)?)(\s|$)/.test(flex))
      );
    });
  const between = ownStyle(line, "justify-content") === "space-between";
  return autoMargin || grows || between;
}

function expectValue(
  entry: HTMLElement,
  who: BoardLeaderOut,
  value: string,
  lead: boolean,
): void {
  const { name, figure, line } = lineOne(entry, who, value);
  expect(
    name.compareDocumentPosition(figure) & Node.DOCUMENT_POSITION_FOLLOWING,
    `${value} follows ${leaderName(who)}`,
  ).toBeTruthy();
  expect(
    pushedToEnd(line, name, figure),
    `${leaderName(who)}'s ${value} is not pushed to the line's end`,
  ).toBe(true);
  const weight = styleOf(figure, "font-weight") ?? "normal";
  if (lead) {
    expect(styleOf(figure, "font-size"), `${value}'s size`).toBe(
      "var(--font-size-lg)",
    );
    expect(SEMIBOLD, `${value} resolves to ${weight}`).toContain(weight);
  } else {
    expect(REGULAR, `${value} resolves to ${weight}`).toContain(weight);
  }
}

/** The entry's muted line 2, whose whole text is `text`. */
function expectLineTwo(entry: HTMLElement, text: string): void {
  const line = elementWithText(entry, text);
  expect(
    line,
    `no line "${text}" in: ${norm(entry.textContent)}`,
  ).not.toBeNull();
  expect(styleOf(line as HTMLElement, "color")).toBe("var(--color-text-muted)");
  expect(styleOf(line as HTMLElement, "font-size")).toBe("var(--font-size-sm)");
}

// --------------------------------------------------------- one control

describe("a leader card is one stretched control", () => {
  it("each card is the stretched card, its one control and tab stop View all", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    for (const card of await findCards()) {
      const title = titleOf(card);
      expect(card).toHaveClass(nav.card);
      expect(card).toHaveClass(nav.cardStretched);

      const focusable = [...card.querySelectorAll<HTMLElement>(FOCUSABLE)];
      expect(
        focusable.map((element) => norm(element.textContent)),
        `${title}: one tab stop`,
      ).toHaveLength(1);
      const [button] = focusable;
      expect(button.tagName).toBe("BUTTON");
      expect(button).toHaveAccessibleName(`View all ${title} leaders`);
      expect(norm(button.textContent)).toBe("View all");
      const svgs = button.querySelectorAll("svg");
      expect(svgs).toHaveLength(1);
      expect(svgs[0]).toHaveAttribute("aria-hidden", "true");
      expect(button.lastElementChild).toBe(svgs[0]);
    }
  });

  it("no player's name is a link: the card holds no link at all", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    for (const card of await findCards()) {
      expect(card.querySelectorAll("a"), titleOf(card)).toHaveLength(0);
      expect(within(card).queryAllByRole("link")).toEqual([]);
    }
    const points = await findCard("points");
    expect(norm(points.textContent)).toContain(leaderName(LUKA));
  });

  it("View all is not underlined and not link-coloured", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    for (const card of await findCards()) {
      const button = within(card).getByRole("button");
      expect(styleOf(button, "text-decoration")).toBe("none");
      expect(styleOf(button, "color")).not.toBe("var(--color-link)");
    }
  });

  it("the click on View all opens the board's dialog", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));
    const user = userEvent.setup();
    const card = await findCard("points");
    expect(openDialog()).toBeNull();

    await user.click(within(card).getByRole("button"));

    await waitFor(() => expect(openDialog()).not.toBeNull());
    const dialog = openDialog() as HTMLDialogElement;
    const id = dialog.getAttribute("aria-labelledby") ?? "";
    expect(norm(document.getElementById(id)?.textContent)).toBe(
      `Points per game leaders, ${COMPLETE_SEASON}`,
    );
  });

  it("a board no player qualifies for says so, with no View all", async () => {
    openRecords(seasonalAt(IN_PROGRESS_SEASON));

    const card = await findCard("three_point_pct");
    expect(norm(card.textContent)).toContain("No player qualifies yet.");
    expect(within(card).queryAllByRole("button")).toEqual([]);
    expect(within(card).queryAllByRole("link")).toEqual([]);
  });
});

// ----------------------------------------------------------- the entries

describe("a leader card's entries", () => {
  it("points: the value at the line's end, the leader's large and semibold, the rest regular", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    const entries = entriesOf(await findCard("points"));
    expect(entries).toHaveLength(3);
    expectValue(entries[0], LUKA, "33.9", true);
    expectValue(entries[1], GIANNIS, "30.4", false);
  });

  it("assists: a value tied with the leader's is large and semibold too", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    const entries = entriesOf(await findCard("assists"));
    expectValue(entries[0], HALIBURTON, "10.9", true);
    expectValue(entries[1], SIMMONS, "10.9", true);
    expectValue(entries[2], YOUNG, "10.8", false);
  });

  it("line 2 is muted: the teams and the games", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));

    const points = entriesOf(await findCard("points"));
    expectLineTwo(points[0], "DAL · 70 games");
    const assists = entriesOf(await findCard("assists"));
    expectLineTwo(assists[1], "BKN, PHX · 66 games");
  });

  it("a percentage board's line 2 adds made–attempted", async () => {
    openRecords(seasonalAt(COMPLETE_SEASON));
    const user = userEvent.setup();
    const fieldGoals = boardName("field_goal_pct").title;
    // Field goal % is behind "More leaders" (F12), when it is not shown.
    if (!(await findCards()).some((each) => titleOf(each) === fieldGoals))
      await user.click(
        within(panelOf(viewBar())).getByRole("button", {
          name: /^More leaders/,
        }),
      );

    let card: HTMLElement | undefined;
    await waitFor(() => {
      card = shownCards().find((each) => titleOf(each) === fieldGoals);
      expect(card).toBeDefined();
    });
    const [first] = entriesOf(card as HTMLElement);
    expectValue(first, GAFFORD, "72.5%", true);
    expectLineTwo(first, "WAS, DAL · 74 games · 343–473");
  });
});

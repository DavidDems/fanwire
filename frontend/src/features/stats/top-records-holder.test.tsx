/**
 * FRONTEND-071 (UI review F8): on Top records each card shows the holder
 * only; the Team and Player bars keep three entries a card. Through the real
 * route table, as a guest.
 *
 * The interface this file pins:
 *
 * - **The holder only.** A Top records card shows its holder's value and
 *   none of the entries below it (the 2nd and 3rd of `top`). The value
 *   resolves to `--font-size-lg` and `--font-weight-semibold`. After it, one
 *   muted line (`--color-text-muted`) holds the holder's name and the season
 *   or the game's date; the value is not in that line.
 * - **Ties.** When `tied_count` is above 1, a muted line says how many others
 *   share the record: "N more", N = `tied_count` - 1. With no tie, no "more"
 *   line.
 * - **The held room** of a Top records card's entries area is one entry's:
 *   its `min-height`, with its custom properties expanded from the
 *   stylesheets, is not a group card's (three entries) and multiplies
 *   nothing by 3. While the holders load, a Top records card shows one
 *   entry's placeholder (one bar, or two for two lines), not three.
 * - **One control.** The card stays one stretched control: one tab stop, its
 *   link at `/stats/records?record=<id>`, and the card is
 *   `StatsNav.module.css`'s stretched card.
 * - **The Team and Player bars** keep three entries a card, as today.
 *
 * jsdom computes no CSS, so sizes, weights and colours are resolved from the
 * stylesheets by `test/record-cards.ts` (`verification.md` §2a).
 */
import { waitFor, within } from "@testing-library/react";
import { delay, http } from "msw";
import { beforeAll, describe, expect, it } from "vitest";

import statsNavStyles from "../../components/stats-nav/StatsNav.module.css";
import skeletonStyles from "../../components/ui/Skeleton.module.css";
import { formatGameDate, teamShortName } from "../../lib/format";
import {
  ADEBAYO,
  ADEBAYO_GAME,
  playerName,
  testRecordsSummary,
} from "../../test/records";
import {
  SEMIBOLD,
  chain,
  holding,
  ownStyle,
  styleOf,
} from "../../test/record-cards";
import {
  findRecordCard,
  norm,
  openRecords,
  viewAll,
} from "../../test/records-screen";
import { CELTICS } from "../../test/stats";

// As the other Records files: warm the lazy chunk outside any test.
beforeAll(async () => {
  await import("./RecordsTab");
}, 30_000);

const FOCUSABLE =
  'a[href], button, input, select, textarea, summary, [tabindex]:not([tabindex="-1"])';

/** A card once its holder has landed: its value is on it. */
async function landedCard(id: string, value: string): Promise<HTMLElement> {
  await waitFor(async () =>
    expect(norm((await findRecordCard(id)).textContent)).toContain(value),
  );
  return findRecordCard(id);
}

/** The innermost element under `root` whose text holds every one of `parts`. */
function lineHolding(root: Element, ...parts: string[]): HTMLElement | null {
  const holders = Array.from(root.querySelectorAll<HTMLElement>("*")).filter(
    (element) =>
      parts.every((part) => norm(element.textContent).includes(part)),
  );
  return (
    holders.find(
      (element) =>
        !holders.some((other) => other !== element && element.contains(other)),
    ) ?? null
  );
}

function expectMuted(element: HTMLElement, what: string): void {
  expect(styleOf(element, "color"), `${what} is muted`).toBe(
    "var(--color-text-muted)",
  );
}

/** The card's entries: the list items of a list inside it, if any. */
function entriesOf(card: HTMLElement): HTMLElement[] {
  const lists = within(card).queryAllByRole("list");
  expect(lists, "the card holds one list of entries").toHaveLength(1);
  const [list] = lists;
  return within(list)
    .queryAllByRole("listitem")
    .filter((item) => item.parentElement === list);
}

// --------------------------------------------------------- custom properties

/** `value` with every `var(--x)` replaced by what `element` resolves for it. */
function expand(element: Element, value: string, depth = 0): string {
  if (depth > 8) return value;
  return value.replace(/var\(\s*(--[\w-]+)\s*\)/g, (whole, name: string) => {
    const resolved = styleOf(element, name);
    return resolved === undefined
      ? whole
      : `(${expand(element, resolved, depth + 1)})`;
  });
}

/**
 * The held room of the entries area holding `text`: the first element from
 * it up to the card whose own rule sets a `min-height`, expanded.
 */
function heldRoom(card: HTMLElement, text: string): string {
  const held = chain(holding(card, text), card).find(
    (element) => ownStyle(element, "min-height") !== undefined,
  );
  expect(held, `nothing around "${text}" keeps a min-height`).toBeDefined();
  const element = held as Element;
  return expand(element, ownStyle(element, "min-height") as string);
}

const THREE_TIMES = /(?<![\d.])3\s*\*/;

// ------------------------------------------------------------ the holder

describe("a Top records card shows the holder only", () => {
  it("Best regular season: 73–9, large and semibold, then the Warriors and 2015-16 in one muted line; no 2nd or 3rd", async () => {
    openRecords();

    const card = await landedCard("team-best-season", "73–9");
    const value = holding(card, "73–9");
    expect(styleOf(value, "font-size")).toBe("var(--font-size-lg)");
    expect(SEMIBOLD).toContain(styleOf(value, "font-weight"));

    const line = lineHolding(card, "Warriors", "2015-16");
    expect(
      line,
      `no line holds the name and the season: ${norm(card.textContent)}`,
    ).not.toBeNull();
    expectMuted(line as HTMLElement, "the name and season line");
    expect(line?.contains(value)).toBe(false);
    expect(
      value.compareDocumentPosition(line as HTMLElement) &
        Node.DOCUMENT_POSITION_FOLLOWING,
      "the muted line follows the value",
    ).toBeTruthy();

    const text = norm(card.textContent);
    for (const other of ["69–13", "53–10", teamShortName(CELTICS.name)])
      expect(text, `the card still shows ${other}`).not.toContain(other);
  });

  it("Most points in a game (player): 83, then Bam Adebayo and the game's date in one muted line; no 81s", async () => {
    openRecords();

    const card = await landedCard("player-points-game", "83");
    const value = holding(card, "83");
    expect(styleOf(value, "font-size")).toBe("var(--font-size-lg)");
    expect(SEMIBOLD).toContain(styleOf(value, "font-weight"));

    const date = formatGameDate(ADEBAYO_GAME.date);
    const line = lineHolding(card, playerName(ADEBAYO), date);
    expect(
      line,
      `no line holds the name and the date: ${norm(card.textContent)}`,
    ).not.toBeNull();
    expectMuted(line as HTMLElement, "the name and date line");
    expect(line?.contains(value)).toBe(false);

    const text = norm(card.textContent);
    expect(text).not.toContain("Test Scorer");
    expect(text).not.toMatch(/(?<![\d.])81(?!\d)/);
  });

  it("a career record: the value, then the name in the muted line", async () => {
    openRecords();

    const card = await landedCard("player-career-points", "42,184");
    const value = holding(card, "42,184");
    expect(styleOf(value, "font-size")).toBe("var(--font-size-lg)");
    const line = lineHolding(card, "LeBron James");
    expect(line).not.toBeNull();
    expectMuted(line as HTMLElement, "the name line");
    expect(line?.contains(value)).toBe(false);
    expect(norm(card.textContent)).not.toContain("James Harden");
  });
});

describe("ties on a Top records card", () => {
  it.each([
    ["team-championships", "Celtics", 1],
    ["player-assists-game", "Rajon Rondo", 2],
  ] as const)(
    "%s: the holder (%s), then a muted 'N more' line for the others",
    async (id, holder, others) => {
      openRecords();

      const card = await landedCard(id, holder);
      const line = lineHolding(card, `${others} more`);
      expect(
        line,
        `no "${others} more" line: ${norm(card.textContent)}`,
      ).not.toBeNull();
      expect(norm(line?.textContent)).toMatch(
        new RegExp(`(?<!\\d)${others} more\\b`),
      );
      expectMuted(line as HTMLElement, `"${others} more"`);
    },
  );

  it("counts every other holder from tied_count, not from the entries shown", async () => {
    const summary = testRecordsSummary();
    const records = summary.records.map((record) =>
      record.id === "player-assists-game" && record.holder !== null
        ? { ...record, holder: { ...record.holder, tied_count: 5 } }
        : record,
    );
    openRecords("/stats/records", { summary: { ...summary, records } });

    const card = await landedCard("player-assists-game", "25");
    expect(norm(card.textContent)).toMatch(/(?<!\d)4 more\b/);
  });

  it("no tie: no 'more' line", async () => {
    openRecords();

    const card = await landedCard("team-best-season", "73–9");
    expect(norm(card.textContent)).not.toMatch(/\bmore\b/i);
  });
});

describe("a Top records card holds one entry's room", () => {
  it("its entries area's min-height is one entry's, not a group card's three", async () => {
    let shown = openRecords("/stats/records?group=team");
    const groupCard = await landedCard("team-best-season", "73–9");
    const groupRoom = heldRoom(groupCard, "73–9");
    expect(groupRoom, "a group card holds three entries").toMatch(THREE_TIMES);
    shown.unmount();

    shown = openRecords();
    const topCard = await landedCard("team-best-season", "73–9");
    const topRoom = heldRoom(topCard, "73–9");
    expect(topRoom).not.toBe(groupRoom);
    expect(topRoom, "a Top records card holds one entry").not.toMatch(
      THREE_TIMES,
    );
  });

  it("while the holders load, shows one entry's placeholder, not three", async () => {
    openRecords("/stats/records", {
      handlers: [
        http.get("*/events/records/holders", async () => {
          await delay("infinite");
        }),
      ],
    });

    const card = await findRecordCard("team-best-season");
    const bars = card.querySelectorAll(`.${skeletonStyles.bar}`);
    expect(
      [1, 2],
      `the loading Top records card shows ${bars.length} placeholder rows`,
    ).toContain(bars.length);
  });
});

describe("a Top records card stays one stretched control", () => {
  it.each(["team-best-season", "player-points-game", "team-championships"])(
    "%s: one tab stop, its link at its record, the stretched card",
    async (id) => {
      openRecords();

      const card = await findRecordCard(id);
      await waitFor(() =>
        expect(card.querySelectorAll(`.${skeletonStyles.bar}`)).toHaveLength(0),
      );
      expect(card.querySelectorAll(FOCUSABLE)).toHaveLength(1);
      expect(viewAll(card)).toHaveAttribute(
        "href",
        `/stats/records?record=${id}`,
      );
      expect(card).toHaveClass(statsNavStyles.cardStretched);
    },
  );
});

describe("the Team and Player bars keep three entries a card", () => {
  it.each([
    ["/stats/records?group=team", "team-best-season", "73–9"],
    ["/stats/records?group=player", "player-points-game", "83"],
    ["/stats/records?group=player", "player-assists-game", "25"],
  ] as const)("at %s, %s shows three", async (path, id, value) => {
    openRecords(path);

    const card = await landedCard(id, value);
    expect(entriesOf(card)).toHaveLength(3);
  });

  it("a group card's loading placeholder is still three entries'", async () => {
    openRecords("/stats/records?group=team", {
      handlers: [
        http.get("*/events/records/holders", async () => {
          await delay("infinite");
        }),
      ],
    });

    const card = await findRecordCard("team-best-season");
    const bars = card.querySelectorAll(`.${skeletonStyles.bar}`);
    expect([3, 6]).toContain(bars.length);
  });
});

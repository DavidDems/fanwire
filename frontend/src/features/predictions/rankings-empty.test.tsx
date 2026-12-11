/**
 * FRONTEND-076 (UI review F21): an empty Points board. Contract:
 * `.ai/tasks/FRONTEND-076/task.json` and `brief.md`.
 *
 * The interface this file pins:
 *
 * - `features/predictions/modelLine.ts` exports the pure
 *   `modelLineText(row: PredictionModelRow): string`: "Our prediction, if it
 *   picked every game: 12 points, 8–4." ("1 point" at one; the W–L with an
 *   en dash; a full stop at the end).
 * - On Points, when the read's entries are empty (every page loaded,
 *   `next_before_rank` null), the board shows the scope's empty state, then
 *   one `<p>` reading `modelLineText(model_row)`, in `--color-text-muted`:
 *   the `<p>` carries `styles.minimum` (reused) or `styles.modelLine` (its
 *   own), and that class's rule in `RankingsPage.module.css` sets
 *   `color: var(--color-text-muted)`. No ghost row is drawn. With `model_row`
 *   null there is no sentence.
 * - No entries and no viewer: no table at all. A viewer's `me` row and no
 *   entries: the table holds only the pinned row (no ghost), then the empty
 *   state, then the sentence.
 * - With entries the ghost row is placed as before, and there is no
 *   sentence. Beat the model is unchanged: no sentence, no ghost.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { screen, within } from "@testing-library/react";
import {
  afterEach,
  beforeAll,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { setTokenProvider } from "../../api/client";
import { renderAppAt } from "../../test/app-route";
import { TEST_ID_TOKEN } from "../../test/auth";
import {
  SRC_DIR,
  allBlocks,
  normaliseValue,
  parseCss,
  selectors,
} from "../../test/css";
import {
  elementWithText,
  elementsWithText,
  predictionsOn,
} from "../../test/predictions";
import {
  EMPTY_BEAT_MODEL_WITH_MODEL,
  EMPTY_BOARD_MODEL_ROW,
  EMPTY_FOLLOWING_WITH_ME_AND_MODEL,
  EMPTY_FOLLOWING_WITH_MODEL,
  EMPTY_GLOBAL,
  EMPTY_GLOBAL_WITH_ME_AND_MODEL,
  EMPTY_GLOBAL_WITH_MODEL,
  POINTS_MONTH_GLOBAL,
  VIEWER_NAME,
  leaderboardIs,
  testModelRow,
  type PredictionBoardOut,
} from "../../test/rankings";
import { bodyRows } from "../../test/tables";
import { modelLineText } from "./modelLine";
import styles from "./RankingsPage.module.css";

const PATH = "/rankings";
/** Noon Eastern, 18 November 2026: the current month is November. */
const NOV_18_NOON = "2026-11-18T17:00:00Z";

const NOVEMBER_GLOBAL = "Points · November 2026 · Global";
const NOVEMBER_FOLLOWING = "Points · November 2026 · Following";
const EMPTY_GLOBAL_TEXT = "No one has qualified for this board yet.";
const EMPTY_FOLLOWING_TEXT =
  "No settled picks from you or the people you follow yet.";

/** `EMPTY_BOARD_MODEL_ROW` as its sentence. */
const SENTENCE = "Our prediction, if it picked every game: 12 points, 8–4.";
/** Any form of the sentence, whatever its figures. */
const ANY_SENTENCE = /^Our prediction, if it picked every game/;

beforeAll(async () => {
  // Transform the lazy page once, before any timed `findBy…`.
  await import("./RankingsPage");
}, 30_000);

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(NOV_18_NOON));
});

afterEach(() => {
  vi.useRealTimers();
  setTokenProvider(() => null);
});

// --- Helpers ------------------------------------------------------------------

function main(): HTMLElement {
  return screen.getByRole("main");
}

function collapse(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

/** What a sighted reader sees: visually hidden text left out. */
function visibleText(element: Element): string {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  const parts: string[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.parentElement?.closest(".visually-hidden")) continue;
    parts.push(node.textContent ?? "");
  }
  return collapse(parts.join(" "));
}

function visibleRows(rows: HTMLTableRowElement[]): string[][] {
  return rows.map((row) => [...row.cells].map(visibleText));
}

function follows(first: Node, second: Node): boolean {
  return (
    (first.compareDocumentPosition(second) &
      Node.DOCUMENT_POSITION_FOLLOWING) !==
    0
  );
}

/** Every row of `board` with the ghost row's look. */
function ghostRows(board: HTMLTableElement): HTMLTableRowElement[] {
  return [...board.rows].filter((row) => row.classList.contains(styles.ghost));
}

/** Open `path` as `as`, the leaderboards answering `board` to every read. */
function open(
  path: string,
  as: "anonymous" | "member",
  board: PredictionBoardOut,
): void {
  const stub = leaderboardIs(() => board);
  setTokenProvider(() => (as === "member" ? TEST_ID_TOKEN : null));
  renderAppAt(path, as, [predictionsOn().handler, stub.handler]);
}

/**
 * The one element reading `text`, once the board has loaded: the minimum
 * line, drawn on every loaded board, is waited for first, so a missing empty
 * state fails on its own text rather than as a timeout.
 */
async function emptyState(text: string): Promise<HTMLElement> {
  await screen.findByText(
    /^(Global rankings list|No minimum on Following\.)/,
    undefined,
    { timeout: 5000 },
  );
  return elementWithText(main(), text);
}

async function table(caption: string): Promise<HTMLTableElement> {
  return (await screen.findByRole(
    "table",
    { name: caption },
    { timeout: 5000 },
  )) as HTMLTableElement;
}

/** The muted classes the sentence may carry: the minimum line's, or its own. */
const MUTED_CLASSES = ["minimum", "modelLine"] as const;

/** `.className`'s rules in `RankingsPage.module.css` set the muted colour. */
function stylesheetMutes(className: string): boolean {
  const css = readFileSync(
    join(SRC_DIR, "features", "predictions", "RankingsPage.module.css"),
    "utf8",
  );
  const pattern = new RegExp(`\\.${className}(?![\\w-])`);
  return allBlocks(parseCss(css))
    .filter((rule) =>
      selectors(rule).some((selector) => pattern.test(selector)),
    )
    .some((rule) =>
      rule.declarations.some(
        (declaration) =>
          declaration.property === "color" &&
          normaliseValue(declaration.value) === "var(--color-text-muted)",
      ),
    );
}

/** The one sentence on the page: a `<p>`, muted by a stylesheet class. */
function expectMutedSentence(text: string): HTMLElement {
  const sentence = elementWithText(main(), text);
  expect(sentence.tagName).toBe("P");
  const carried = MUTED_CLASSES.filter((name) =>
    sentence.classList.contains(styles[name]),
  );
  expect(
    carried,
    "the sentence carries styles.minimum or styles.modelLine",
  ).not.toEqual([]);
  expect(carried.some(stylesheetMutes)).toBe(true);
  return sentence;
}

// --- modelLineText ------------------------------------------------------------

describe("modelLineText(row)", () => {
  it("writes the points, plural, and the W–L with an en dash, ending in a full stop", () => {
    expect(modelLineText(EMPTY_BOARD_MODEL_ROW)).toBe(SENTENCE);
    expect(modelLineText(testModelRow({ points: 10, won: 1, lost: 0 }))).toBe(
      "Our prediction, if it picked every game: 10 points, 1–0.",
    );
  });

  it('writes "1 point" at one point', () => {
    expect(modelLineText(testModelRow({ points: 1, won: 1, lost: 0 }))).toBe(
      "Our prediction, if it picked every game: 1 point, 1–0.",
    );
  });

  it('writes "0 points" at none', () => {
    expect(modelLineText(testModelRow({ points: 0, won: 0, lost: 1 }))).toBe(
      "Our prediction, if it picked every game: 0 points, 0–1.",
    );
  });

  it("reads only the row's points, won and lost", () => {
    expect(
      modelLineText(
        testModelRow({
          points: 175,
          won: 34,
          lost: 19,
          accuracy: null,
          name: "Another model",
        }),
      ),
    ).toBe("Our prediction, if it picked every game: 175 points, 34–19.");
  });
});

// --- No entries, no viewer ----------------------------------------------------

describe("an empty Points board with our prediction, no viewer", () => {
  it("Global: the empty state, then the muted sentence, and no table", async () => {
    open(PATH, "anonymous", EMPTY_GLOBAL_WITH_MODEL);

    const empty = await emptyState(EMPTY_GLOBAL_TEXT);
    const sentence = expectMutedSentence(SENTENCE);
    expect(follows(empty, sentence)).toBe(true);
    expect(within(main()).queryByRole("table")).toBeNull();
    expect(elementsWithText(main(), "Our prediction")).toEqual([]);
    expect(elementsWithText(main(), EMPTY_FOLLOWING_TEXT)).toEqual([]);
  });

  it("Following: its own empty state, then the muted sentence, and no table", async () => {
    open(`${PATH}?scope=following`, "member", EMPTY_FOLLOWING_WITH_MODEL);

    const empty = await emptyState(EMPTY_FOLLOWING_TEXT);
    const sentence = expectMutedSentence(SENTENCE);
    expect(follows(empty, sentence)).toBe(true);
    expect(within(main()).queryByRole("table")).toBeNull();
    expect(elementsWithText(main(), "Our prediction")).toEqual([]);
    expect(elementsWithText(main(), EMPTY_GLOBAL_TEXT)).toEqual([]);
  });

  it('writes "1 point" on the page at one point', async () => {
    open(PATH, "anonymous", {
      ...EMPTY_GLOBAL,
      model_row: testModelRow({ points: 1, won: 1, lost: 0 }),
    });

    await emptyState(EMPTY_GLOBAL_TEXT);
    expectMutedSentence(
      "Our prediction, if it picked every game: 1 point, 1–0.",
    );
    expect(within(main()).queryByRole("table")).toBeNull();
  });

  it("shows no sentence while model_row is null", async () => {
    open(PATH, "anonymous", EMPTY_GLOBAL);

    await emptyState(EMPTY_GLOBAL_TEXT);
    expect(elementsWithText(main(), ANY_SENTENCE)).toEqual([]);
    expect(within(main()).queryByRole("table")).toBeNull();
  });
});

// --- No entries, the viewer's own row -----------------------------------------

describe("an empty Points board with our prediction and the viewer's row", () => {
  it("Global: the table holds only the pinned row, then the empty state, then the sentence", async () => {
    open(PATH, "member", EMPTY_GLOBAL_WITH_ME_AND_MODEL);

    const board = await table(NOVEMBER_GLOBAL);
    expect(
      visibleRows([...board.querySelectorAll<HTMLTableRowElement>("tbody tr")]),
    ).toEqual([
      ["—", `${VIEWER_NAME} 12 more picks to qualify`, "9", "3–2", "60%"],
    ]);
    expect(ghostRows(board)).toEqual([]);
    expect(elementsWithText(board, "Our prediction")).toEqual([]);

    const empty = await emptyState(EMPTY_GLOBAL_TEXT);
    const sentence = expectMutedSentence(SENTENCE);
    expect(follows(board, empty)).toBe(true);
    expect(follows(empty, sentence)).toBe(true);
  });

  it("Following: the table holds only the pinned row, then the empty state, then the sentence", async () => {
    open(
      `${PATH}?scope=following`,
      "member",
      EMPTY_FOLLOWING_WITH_ME_AND_MODEL,
    );

    const board = await table(NOVEMBER_FOLLOWING);
    expect(
      visibleRows([...board.querySelectorAll<HTMLTableRowElement>("tbody tr")]),
    ).toEqual([["—", VIEWER_NAME, "0", "0–0", "—"]]);
    expect(ghostRows(board)).toEqual([]);
    expect(elementsWithText(board, "Our prediction")).toEqual([]);

    const empty = await emptyState(EMPTY_FOLLOWING_TEXT);
    const sentence = expectMutedSentence(SENTENCE);
    expect(follows(board, empty)).toBe(true);
    expect(follows(empty, sentence)).toBe(true);
  });
});

// --- Unchanged ----------------------------------------------------------------

describe("what does not change", () => {
  it("a board with entries places the ghost row as before, with no empty state and no sentence", async () => {
    open(PATH, "anonymous", {
      ...POINTS_MONTH_GLOBAL,
      model_row: testModelRow({ points: 175 }),
    });

    const board = await table(NOVEMBER_GLOBAL);
    expect(visibleRows(bodyRows(board))).toEqual([
      ["1", "courtvision", "214", "38–21", "64%"],
      ["T-2", "benchmob", "187", "33–19", "63%"],
      ["T-2", "zonepress", "187", "29–22", "57%"],
      ["—", "Our prediction if it picked every game", "175", "34–19", "64%"],
      ["4", "raptorsfan", "163", "30–23", "57%"],
      ["5", "fastbreak", "151", "27–26", "51%"],
    ]);
    expect(bodyRows(board)[3]).toHaveClass(styles.ghost);
    expect(elementsWithText(main(), ANY_SENTENCE)).toEqual([]);
    expect(elementsWithText(main(), EMPTY_GLOBAL_TEXT)).toEqual([]);
  });

  it("Beat the model with no entries: the empty state, no sentence, no table", async () => {
    open(`${PATH}?board=beat_model`, "anonymous", EMPTY_BEAT_MODEL_WITH_MODEL);

    await emptyState(EMPTY_GLOBAL_TEXT);
    expect(elementsWithText(main(), ANY_SENTENCE)).toEqual([]);
    expect(elementsWithText(main(), "Our prediction")).toEqual([]);
    expect(within(main()).queryByRole("table")).toBeNull();
  });
});

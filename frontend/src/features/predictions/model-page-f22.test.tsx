/**
 * FRONTEND-077 (UI review F22): the model page at `/predictions/model` says
 * "past results only" once, leads each section with one plain figure, keeps
 * the Brier line in a closed "Details" disclosure, shows three calibration
 * columns, and shows Since launch as its sentence alone until `small_sample`
 * is false.
 *
 * The interface this file pins:
 *
 * - Intro: the h1, the `name` (when set), then the `description`. The
 *   hardcoded "Our model rates teams from past results only (no player or
 *   injury data)." renders only when `description` is null or empty, so
 *   "past results only" appears exactly once either way.
 * - "Tested on past seasons": its `p`s open with "The favourite won <share>
 *   of <count> past games.", "Tested on <n> past seasons (<first> to
 *   <last>), each forecast made only from games before it." and "This is a
 *   backtest, not a live record.". Then one `<details>`, closed, whose
 *   `<summary>` reads "Details" and which holds the Brier line. Then the
 *   calibration table, outside the disclosure.
 * - "Since launch": its first `p` is "The favourite won <won> of <games>
 *   games since launch", then " (<since>)" when set and " (<accuracy>)" when
 *   set, then a full stop. With `small_sample` true: that sentence and the
 *   small-sample note only, no `<details>`, no table. With it false: a closed
 *   "Details" holding the live Brier line (when not null), then the table.
 * - Both calibration tables: three column headers, "Our prediction",
 *   "Games", "The team won" ("–" for a bin of 0 games); captions unchanged;
 *   no `mean_forecast` figure.
 */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderAppAt } from "../../test/app-route";
import {
  MODEL_RECORD_EMPTY,
  MODEL_RECORD_FULL,
  MODEL_RECORD_LIVE_120,
  MODEL_RECORD_OTHER,
  PRODUCTION_MODEL_DESCRIPTION,
  elementWithText,
  elementsWithText,
  modelRecordStub,
  predictionsSettled,
  type PredictionModelOut,
} from "../../test/predictions";
import { columnHeaders, tableCaptioned } from "../../test/tables";

const PATH = "/predictions/model";
const H1 = "How accurate is our prediction?";
const FALLBACK =
  "Our model rates teams from past results only (no player or injury data).";
const UNVERIFIED =
  "The margin-of-victory formula could not be confirmed against FiveThirtyEight's published ratings.";
const BACKTEST_H2 = "Tested on past seasons";
const LIVE_H2 = "Since launch";
const BACKTEST_NOTE = "This is a backtest, not a live record.";
const SMALL_SAMPLE =
  "Fewer than 100 games so far: too few to judge the model by.";
const NO_LIVE = "No live games yet. The live record starts at launch.";
const BACKTEST_CAPTION = /^Past seasons: when we gave a team…$/;
const LIVE_CAPTION = /^Since launch: when we gave a team…$/;
const HEADERS = ["Our prediction", "Games", "The team won"];
const NBSP = " ";

function brier(score: string): string {
  return `Brier score ${score} (a coin flip scores 0.250; lower is better).`;
}

function textOf(element: Element): string {
  return (element.textContent ?? "").replace(/\s+/g, " ").trim();
}

function follows(first: Node, second: Node): boolean {
  return (
    (first.compareDocumentPosition(second) &
      Node.DOCUMENT_POSITION_FOLLOWING) !==
    0
  );
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function section(name: string): HTMLElement {
  return within(main()).getByRole("region", { name });
}

function paragraphs(root: HTMLElement): HTMLParagraphElement[] {
  return [...root.querySelectorAll("p")];
}

/** `"74 %"` with the no-break space the page sets before the sign. */
function pct(text: string): string {
  return text.replace(/ %/g, `${NBSP}%`);
}

function rowsOf(table: HTMLTableElement): string[][] {
  return [...table.tBodies]
    .flatMap((body) => [...body.rows])
    .map((row) =>
      [...row.cells].map((cell) => (cell.textContent ?? "").trim()),
    );
}

function pastResultsOnlyCount(): number {
  return (main().textContent ?? "").match(/past results only/g)?.length ?? 0;
}

/** The one `<details>` under `root`, checked closed, its summary "Details". */
function closedDetails(root: HTMLElement): HTMLDetailsElement {
  const all = root.querySelectorAll("details");
  expect(all).toHaveLength(1);
  const details = all[0];
  expect(details.open).toBe(false);
  expect(details.hasAttribute("open")).toBe(false);
  const summary = details.querySelector(":scope > summary");
  expect(summary).not.toBeNull();
  expect(details.firstElementChild).toBe(summary);
  expect(textOf(summary!)).toBe("Details");
  return details;
}

async function openOn(record: PredictionModelOut): Promise<void> {
  const stub = modelRecordStub(record);
  const app = renderAppAt(PATH, "anonymous", [stub.handler]);
  await screen.findByRole("heading", { level: 1, name: H1 });
  await predictionsSettled(app.queryClient, () => stub.requests.length);
}

describe('"past results only" is said once', () => {
  it("with the production description: the description, never the fallback sentence", async () => {
    await openOn({
      ...MODEL_RECORD_FULL,
      description: PRODUCTION_MODEL_DESCRIPTION,
    });
    const page = main();

    expect(pastResultsOnlyCount()).toBe(1);
    expect(elementsWithText(page, PRODUCTION_MODEL_DESCRIPTION)).toHaveLength(
      1,
    );
    expect(elementsWithText(page, FALLBACK)).toEqual([]);
  });

  it("with any description: the intro is the h1, the name, then the description, and no fallback", async () => {
    await openOn(MODEL_RECORD_FULL);
    const page = main();
    const h1 = within(page).getByRole("heading", { level: 1 });
    const name = elementWithText(page, "Fanwire Elo");
    const description = elementWithText(
      page,
      "Elo ratings updated after every game, with home advantage.",
    );

    expect(follows(h1, name)).toBe(true);
    expect(follows(name, description)).toBe(true);
    expect(follows(description, section(BACKTEST_H2))).toBe(true);
    expect(elementsWithText(page, FALLBACK)).toEqual([]);
  });

  it.each([
    ["null", null],
    ["empty", ""],
  ])(
    "with a %s description: the fallback sentence, once",
    async (_label, description) => {
      await openOn({ ...MODEL_RECORD_FULL, description });

      expect(pastResultsOnlyCount()).toBe(1);
      expect(elementsWithText(main(), FALLBACK)).toHaveLength(1);
    },
  );

  it("with every field null: the fallback sentence, once", async () => {
    await openOn(MODEL_RECORD_EMPTY);

    expect(pastResultsOnlyCount()).toBe(1);
    expect(elementsWithText(main(), FALLBACK)).toHaveLength(1);
  });

  it("keeps the unverified-formula sentence, with a description", async () => {
    await openOn({
      ...MODEL_RECORD_FULL,
      description: PRODUCTION_MODEL_DESCRIPTION,
      mov_formula_verified: false,
    });

    expect(elementsWithText(main(), UNVERIFIED)).toHaveLength(1);
    expect(pastResultsOnlyCount()).toBe(1);
  });
});

describe("Tested on past seasons", () => {
  const LEAD = "The favourite won 66 % of 25,937 past games.";
  const TESTED =
    "Tested on 21 past seasons (2005-06 to 2025-26), each forecast made only from games before it.";

  it("leads with the plain figure, then the method and the note, in that order", async () => {
    await openOn(MODEL_RECORD_FULL);
    const backtest = section(BACKTEST_H2);

    expect(paragraphs(backtest).slice(0, 3).map(textOf)).toEqual([
      LEAD,
      TESTED,
      BACKTEST_NOTE,
    ]);
  });

  it("then a closed Details holding the Brier line, then the table outside it", async () => {
    await openOn(MODEL_RECORD_FULL);
    const backtest = section(BACKTEST_H2);
    const note = elementWithText(backtest, BACKTEST_NOTE);
    const details = closedDetails(backtest);
    const table = tableCaptioned(backtest, BACKTEST_CAPTION);

    expect(elementsWithText(details, brier("0.213"))).toHaveLength(1);
    expect(elementsWithText(backtest, brier("0.213"))).toHaveLength(1);
    expect(details.contains(note)).toBe(false);
    expect(details.contains(table)).toBe(false);
    expect(follows(note, details)).toBe(true);
    expect(follows(details, table)).toBe(true);
  });

  it("a second record leads with its own figures", async () => {
    await openOn(MODEL_RECORD_OTHER);
    const backtest = section(BACKTEST_H2);

    expect(paragraphs(backtest).slice(0, 3).map(textOf)).toEqual([
      "The favourite won 64 % of 17,204 past games.",
      "Tested on 15 past seasons (2010-11 to 2024-25), each forecast made only from games before it.",
      BACKTEST_NOTE,
    ]);
    expect(
      elementsWithText(closedDetails(backtest), brier("0.218")),
    ).toHaveLength(1);
  });
});

describe("Since launch", () => {
  it("small_sample true: the sentence and the note only, no Details, no table", async () => {
    await openOn(MODEL_RECORD_FULL);
    const live = section(LIVE_H2);

    expect(
      paragraphs(live)
        .map(textOf)
        .filter((t) => t !== ""),
    ).toEqual([
      "The favourite won 40 of 61 games since launch (November 5, 2026) (66 %).",
      SMALL_SAMPLE,
    ]);
    expect(live.querySelectorAll("details")).toHaveLength(0);
    expect(live.querySelectorAll("table")).toHaveLength(0);
    expect(live.textContent).not.toMatch(/Brier|Details/);
  });

  it.each<[string, string | null, number | null, string]>([
    [
      "since and accuracy set",
      "2026-11-05T17:00:00Z",
      0.6557,
      "The favourite won 40 of 61 games since launch (November 5, 2026) (66 %).",
    ],
    [
      "since null",
      null,
      0.6557,
      "The favourite won 40 of 61 games since launch (66 %).",
    ],
    [
      "accuracy null",
      "2026-11-05T17:00:00Z",
      null,
      "The favourite won 40 of 61 games since launch (November 5, 2026).",
    ],
    ["both null", null, null, "The favourite won 40 of 61 games since launch."],
  ])("the first paragraph, %s", async (_label, since, accuracy, sentence) => {
    const live = MODEL_RECORD_FULL.live!;
    await openOn({ ...MODEL_RECORD_FULL, live: { ...live, since, accuracy } });

    expect(textOf(paragraphs(section(LIVE_H2))[0])).toBe(sentence);
  });

  it("small_sample false: the sentence, a closed Details with the Brier line, then the table", async () => {
    await openOn(MODEL_RECORD_LIVE_120);
    const live = section(LIVE_H2);
    const sentence = paragraphs(live)[0];
    const details = closedDetails(live);
    const table = tableCaptioned(live, LIVE_CAPTION);

    expect(textOf(sentence)).toBe(
      "The favourite won 78 of 120 games since launch (November 5, 2026) (65 %).",
    );
    expect(elementsWithText(details, brier("0.219"))).toHaveLength(1);
    expect(elementsWithText(live, SMALL_SAMPLE)).toEqual([]);
    expect(details.contains(table)).toBe(false);
    expect(follows(sentence, details)).toBe(true);
    expect(follows(details, table)).toBe(true);
  });

  it("a fractional won reads to one decimal", async () => {
    await openOn(MODEL_RECORD_OTHER);

    expect(textOf(paragraphs(section(LIVE_H2))[0])).toBe(
      "The favourite won 80.5 of 128 games since launch (November 12, 2026) (63 %).",
    );
  });

  it("small_sample false with a null Brier: the table, no Brier line", async () => {
    const live = MODEL_RECORD_LIVE_120.live!;
    await openOn({ ...MODEL_RECORD_LIVE_120, live: { ...live, brier: null } });
    const region = section(LIVE_H2);

    expect(tableCaptioned(region, LIVE_CAPTION)).toBeTruthy();
    expect(region.textContent).not.toContain("Brier");
  });

  it("keeps the empty line when there are no live games", async () => {
    await openOn({ ...MODEL_RECORD_FULL, live: null });
    const live = section(LIVE_H2);

    expect(
      paragraphs(live)
        .map(textOf)
        .filter((t) => t !== ""),
    ).toEqual([NO_LIVE]);
    expect(live.querySelectorAll("details, table")).toHaveLength(0);
  });
});

describe("the calibration tables have three columns", () => {
  it("the backtest table: the three headers, the band as the row header, no average forecast", async () => {
    await openOn(MODEL_RECORD_FULL);
    const table = tableCaptioned(section(BACKTEST_H2), BACKTEST_CAPTION);

    expect(columnHeaders(table)).toEqual(HEADERS);
    expect(table.textContent).not.toContain("Average forecast");
    expect(rowsOf(table)).toEqual(
      [
        ["50–60 %", "9,871", "56 %"],
        ["60–70 %", "8,924", "65 %"],
        ["70–80 %", "3,142", "73 %"],
        ["80–90 %", "3,512", "84 %"],
        ["90–100 %", "488", "91 %"],
      ].map((row) => row.map(pct)),
    );
    for (const row of [...table.tBodies].flatMap((b) => [...b.rows])) {
      expect(row.cells[0].tagName).toBe("TH");
      expect(row.cells[0].getAttribute("scope")).toBe("row");
    }
  });

  it("the live table: the three headers, and an en dash for a bin of 0 games", async () => {
    await openOn(MODEL_RECORD_LIVE_120);
    const table = tableCaptioned(section(LIVE_H2), LIVE_CAPTION);

    expect(columnHeaders(table)).toEqual(HEADERS);
    expect(table.textContent).not.toContain("Average forecast");
    expect(rowsOf(table)).toEqual(
      [
        ["50–60 %", "52", "56 %"],
        ["60–70 %", "41", "66 %"],
        ["70–80 %", "27", "81 %"],
        ["80–90 %", "0", "–"],
      ].map((row) => row.map(pct)),
    );
  });
});

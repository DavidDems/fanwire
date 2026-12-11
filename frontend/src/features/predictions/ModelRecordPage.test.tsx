/**
 * FRONTEND-063: the record page at `/predictions/model`, through the real
 * route table (`renderAppAt`), with FRONTEND-061's model stub installed by
 * each test (the shell answers its own reads only).
 *
 * The interface this file pins:
 *
 * - `routes.tsx` maps the public path "predictions/model" to the page, which
 *   reads `GET /predictions/model` once (`modelRecordQuery`).
 * - Pending: a `StatusLine` (`role="status"`) "Loading the record…".
 * - 404 (the flag off): the app's `NotFoundView`, the h1 "Not found", and no
 *   "How accurate" h1. Any other failure: an `InlineAlert` (`role="alert"`)
 *   "We could not load the record just now." and a "Retry" button that reads
 *   again.
 * - One h1 "How accurate is our prediction?"; under it the model's `name`
 *   (when not null), the `description`, or, when that is null or empty, "Our
 *   model rates teams from past results only (no player or injury data)."
 *   (FRONTEND-077), and, when `mov_formula_verified` is false only, the
 *   unverified-formula sentence.
 * - Two `section`s labelled by their h2s ("Tested on past seasons", "Since
 *   launch"), each leading with its plain figure, then its sentences, a
 *   closed "Details" disclosure holding its Brier line and its own captioned
 *   three-column calibration table in a `ScrollTable` region; Since launch
 *   shows only its sentence and the small-sample note while `small_sample`
 *   is true (FRONTEND-077, `model-page-f22.test.tsx`); or, when that record
 *   is missing, only its empty line.
 * - Every figure is a field of the response or a direct derivation of one:
 *   counts en-US, shares whole percents rounded half up with a no-break space
 *   before the sign, the Brier score to three decimals, `since` as a long
 *   en-US date in America/New_York whatever the process's zone.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";

import { renderAppAt, type AppRender } from "../../test/app-route";
import {
  FORBIDDEN_FORECAST_WORDS,
  MODEL_RECORD_EMPTY,
  MODEL_RECORD_FULL,
  MODEL_RECORD_LIVE_99,
  MODEL_RECORD_LIVE_100,
  MODEL_RECORD_LIVE_120,
  MODEL_RECORD_OTHER,
  elementWithText,
  elementsWithText,
  heldPredictions,
  modelRecordStub,
  predictionsSettled,
  type HeldPredictions,
  type PredictionModelOut,
  type PredictionsStub,
} from "../../test/predictions";
import {
  bodyRows,
  columnHeaders,
  scrollRegionOf,
  tableCaptioned,
  tableProblems,
} from "../../test/tables";

const PATH = "/predictions/model";
const H1 = "How accurate is our prediction?";
const INTRO =
  "Our model rates teams from past results only (no player or injury data).";
const UNVERIFIED =
  "The margin-of-victory formula could not be confirmed against FiveThirtyEight's published ratings.";
const BACKTEST_H2 = "Tested on past seasons";
const LIVE_H2 = "Since launch";
const BACKTEST_NOTE = "This is a backtest, not a live record.";
const SMALL_SAMPLE =
  "Fewer than 100 games so far: too few to judge the model by.";
const NO_LIVE = "No live games yet. The live record starts at launch.";
const NO_BACKTEST = "No backtest has been published yet.";
const LOADING = "Loading the record…";
const FAILED = "We could not load the record just now.";
const BACKTEST_CAPTION = /^Past seasons: when we gave a team…$/;
const LIVE_CAPTION = /^Since launch: when we gave a team…$/;
const HEADERS = ["Our prediction", "Games", "The team won"];
const NBSP = " ";

/** The Brier line, for a score already written to three places. */
function brier(score: string): string {
  return `Brier score ${score} (a coin flip scores 0.250; lower is better).`;
}

const FULL_BACKTEST = "The favourite won 66 % of 25,937 past games.";
const FULL_TESTED =
  "Tested on 21 past seasons (2005-06 to 2025-26), each forecast made only from games before it.";
const FULL_LIVE =
  "The favourite won 40 of 61 games since launch (November 5, 2026) (66 %).";
const OTHER_BACKTEST = "The favourite won 64 % of 17,204 past games.";
const OTHER_TESTED =
  "Tested on 15 past seasons (2010-11 to 2024-25), each forecast made only from games before it.";
const OTHER_LIVE =
  "The favourite won 80.5 of 128 games since launch (November 12, 2026) (63 %).";

let held: HeldPredictions | null = null;

afterEach(() => {
  held?.release();
  held = null;
});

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

/** Each body row as its cells' text: the row header, then the data cells. */
function rowsOf(table: HTMLTableElement): string[][] {
  return bodyRows(table).map((row) =>
    [...row.cells].map((cell) => (cell.textContent ?? "").trim()),
  );
}

/** `"74 %"` with the no-break space the page sets before the sign. */
function pct(text: string): string {
  return text.replace(/ %/g, `${NBSP}%`);
}

/** Open the page on `record` and wait for the h1 and the read to settle. */
async function openOn(
  record: PredictionModelOut,
): Promise<{ app: AppRender; stub: PredictionsStub }> {
  const stub = modelRecordStub(record);
  const app = renderAppAt(PATH, "anonymous", [stub.handler]);
  await screen.findByRole("heading", { level: 1, name: H1 });
  await predictionsSettled(app.queryClient, () => stub.requests.length);
  return { app, stub };
}

describe("the route and the read", () => {
  it("reads GET /predictions/model exactly once", async () => {
    const { stub } = await openOn(MODEL_RECORD_FULL);

    expect(stub.requests).toHaveLength(1);
    expect(stub.requests[0].method).toBe("GET");
    expect(stub.requests[0].path).toMatch(/\/predictions\/model$/);
  });

  it("is public: an anonymous visitor reads the page, one h1", async () => {
    await openOn(MODEL_RECORD_FULL);

    expect(
      within(main()).getAllByRole("heading", { level: 1 }).map(textOf),
    ).toEqual([H1]);
  });

  it('shows the StatusLine "Loading the record…" while the read is pending', async () => {
    held = heldPredictions();
    renderAppAt(PATH, "anonymous", [held.handler]);

    const loading = await screen.findByText(LOADING);
    expect(loading.closest('[role="status"]')).not.toBeNull();
    // The status renders before the query's fetch reaches msw: wait for it, or
    // under load the request lands in the next test's stub.
    await waitFor(() =>
      expect(
        held?.requests.some((path) => /\/predictions\/model$/.test(path)),
      ).toBe(true),
    );
    expect(screen.getByText(LOADING)).toBeInTheDocument();
  });

  it("renders the app's not-found view on a 404 (the flag off)", async () => {
    const stub = modelRecordStub(MODEL_RECORD_FULL);
    stub.refuse(404, "Not Found");
    const app = renderAppAt(PATH, "anonymous", [stub.handler]);
    await predictionsSettled(app.queryClient, () => stub.requests.length);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Not found" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { level: 1, name: /How accurate/ }),
    ).toBeNull();
    expect(stub.requests).toHaveLength(1);
  });

  it.each([
    ["a 500", (stub: PredictionsStub) => stub.refuse(500)],
    ["a network failure", (stub: PredictionsStub) => stub.disconnect()],
  ])("shows the alert on %s, and Retry reads again", async (_label, fail) => {
    const user = userEvent.setup();
    const stub = modelRecordStub(MODEL_RECORD_FULL);
    fail(stub);
    const app = renderAppAt(PATH, "anonymous", [stub.handler]);
    await predictionsSettled(app.queryClient, () => stub.requests.length);

    const alert = await screen.findByRole("alert");
    expect(textOf(alert)).toBe(FAILED);
    expect(screen.queryByText(FULL_BACKTEST)).toBeNull();

    stub.recover();
    await user.click(screen.getByRole("button", { name: "Retry" }));

    await waitFor(() => expect(stub.requests).toHaveLength(2));
    expect(await screen.findByText(FULL_BACKTEST)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("the intro", () => {
  it("reads the name, then the description, in that order, with no fixed sentence", async () => {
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
    expect(elementsWithText(page, INTRO)).toEqual([]);
  });

  it("leaves out a null name, and keeps the description alone", async () => {
    await openOn({ ...MODEL_RECORD_FULL, name: null });
    const page = main();

    expect(elementsWithText(page, "Fanwire Elo")).toEqual([]);
    expect(elementsWithText(page, INTRO)).toEqual([]);
    expect(
      elementsWithText(
        page,
        "Elo ratings updated after every game, with home advantage.",
      ),
    ).toHaveLength(1);
  });

  it.each([
    ["null", null],
    ["empty", ""],
  ])(
    "with a %s description: the fixed sentence once, and no empty paragraph",
    async (_label, description) => {
      await openOn({ ...MODEL_RECORD_FULL, description });
      const page = main();

      expect(elementsWithText(page, INTRO)).toHaveLength(1);
      expect(
        [...page.querySelectorAll("p")].filter((p) => textOf(p) === ""),
      ).toEqual([]);
    },
  );

  it("adds the unverified-formula sentence when mov_formula_verified is false", async () => {
    await openOn({ ...MODEL_RECORD_FULL, mov_formula_verified: false });

    expect(elementsWithText(main(), UNVERIFIED)).toHaveLength(1);
  });

  it.each([
    ["true", true],
    ["null", null],
  ])(
    "adds nothing when mov_formula_verified is %s",
    async (_label, verified) => {
      await openOn({ ...MODEL_RECORD_FULL, mov_formula_verified: verified });

      expect(main().textContent).not.toContain("could not be confirmed");
      expect(main().textContent).not.toContain("FiveThirtyEight");
    },
  );

  it("reads well with every field null: the sentence and both empty lines only", async () => {
    await openOn(MODEL_RECORD_EMPTY);
    const page = main();

    expect(elementsWithText(page, INTRO)).toHaveLength(1);
    expect(page.textContent).not.toContain("FiveThirtyEight");
    expect(within(section(BACKTEST_H2)).getByText(NO_BACKTEST)).toBeTruthy();
    expect(within(section(LIVE_H2)).getByText(NO_LIVE)).toBeTruthy();
    expect(page.querySelectorAll("table")).toHaveLength(0);
    expect(page.textContent).not.toMatch(/Brier/);
  });
});

describe("the backtest section", () => {
  it("reads the figure, the method, the note, Details with the Brier line, then the table", async () => {
    await openOn(MODEL_RECORD_FULL);
    const backtest = section(BACKTEST_H2);

    const sentence = elementWithText(backtest, FULL_BACKTEST);
    const tested = elementWithText(backtest, FULL_TESTED);
    const note = elementWithText(backtest, BACKTEST_NOTE);
    const details = backtest.querySelector("details");
    const score = elementWithText(backtest, brier("0.213"));
    const table = tableCaptioned(backtest, BACKTEST_CAPTION);
    expect(backtest.querySelector("p")).toBe(sentence);
    expect(follows(sentence, tested)).toBe(true);
    expect(follows(tested, note)).toBe(true);
    expect(details).not.toBeNull();
    expect(details!.open).toBe(false);
    expect(follows(note, details!)).toBe(true);
    expect(details!.contains(score)).toBe(true);
    expect(follows(details!, table)).toBe(true);
    expect(details!.contains(table)).toBe(false);
    expect(backtest.textContent).not.toContain(SMALL_SAMPLE);
  });

  it("is labelled by its h2 and comes before the live section", async () => {
    await openOn(MODEL_RECORD_FULL);
    const backtest = section(BACKTEST_H2);

    expect(backtest.tagName).toBe("SECTION");
    expect(
      within(backtest).getByRole("heading", { level: 2, name: BACKTEST_H2 }),
    ).toBeTruthy();
    expect(follows(backtest, section(LIVE_H2))).toBe(true);
  });

  it("calibration table: headers, one row per bin in API order, the bin as the row header", async () => {
    await openOn(MODEL_RECORD_FULL);
    const table = tableCaptioned(section(BACKTEST_H2), BACKTEST_CAPTION);

    expect(columnHeaders(table)).toEqual(HEADERS);
    expect(rowsOf(table)).toEqual(
      [
        ["50–60 %", "9,871", "56 %"],
        ["60–70 %", "8,924", "65 %"],
        ["70–80 %", "3,142", "73 %"],
        ["80–90 %", "3,512", "84 %"],
        ["90–100 %", "488", "91 %"],
      ].map((row) => row.map(pct)),
    );
    for (const row of bodyRows(table)) {
      const header = row.cells[0];
      expect(header.tagName).toBe("TH");
      expect(header.getAttribute("scope")).toBe("row");
      for (const cell of [...row.cells].slice(1))
        expect(cell.tagName).toBe("TD");
    }
  });

  it("shows only the empty line when backtest is null", async () => {
    await openOn({ ...MODEL_RECORD_FULL, backtest: null });
    const backtest = section(BACKTEST_H2);

    expect(elementsWithText(backtest, NO_BACKTEST)).toHaveLength(1);
    expect(backtest.querySelectorAll("table")).toHaveLength(0);
    expect(backtest.textContent).not.toMatch(
      /Brier|Tested on \d|backtest, not/,
    );
    expect(
      [...backtest.querySelectorAll("p")].map(textOf).filter((t) => t !== ""),
    ).toEqual([NO_BACKTEST]);
    // The live section is untouched.
    expect(elementsWithText(section(LIVE_H2), FULL_LIVE)).toHaveLength(1);
  });
});

describe("the live section", () => {
  it("small_sample true: the sentence, then the note, and nothing else", async () => {
    await openOn(MODEL_RECORD_FULL);
    const live = section(LIVE_H2);

    expect(
      [...live.querySelectorAll("p")].map(textOf).filter((t) => t !== ""),
    ).toEqual([FULL_LIVE, SMALL_SAMPLE]);
    expect(live.querySelectorAll("details, table")).toHaveLength(0);
    expect(live.textContent).not.toMatch(/Brier/);
  });

  it("small_sample false: the sentence, Details with the Brier line, then the table, in order", async () => {
    await openOn(MODEL_RECORD_OTHER);
    const live = section(LIVE_H2);

    const sentence = elementWithText(live, OTHER_LIVE);
    const details = live.querySelector("details");
    const score = elementWithText(live, brier("0.230"));
    const table = tableCaptioned(live, LIVE_CAPTION);
    expect(live.querySelector("p")).toBe(sentence);
    expect(details).not.toBeNull();
    expect(details!.open).toBe(false);
    expect(follows(sentence, details!)).toBe(true);
    expect(details!.contains(score)).toBe(true);
    expect(follows(details!, table)).toBe(true);
    expect(live.tagName).toBe("SECTION");
    expect(
      within(live).getByRole("heading", { level: 2, name: LIVE_H2 }),
    ).toBeTruthy();
    expect(live.textContent).not.toContain(BACKTEST_NOTE);
  });

  it("calibration table: a bin of 0 games shows an en dash for the share", async () => {
    await openOn(MODEL_RECORD_LIVE_120);
    const table = tableCaptioned(section(LIVE_H2), LIVE_CAPTION);

    expect(columnHeaders(table)).toEqual(HEADERS);
    expect(rowsOf(table)).toEqual(
      [
        ["50–60 %", "52", "56 %"],
        ["60–70 %", "41", "66 %"],
        ["70–80 %", "27", "81 %"],
        ["80–90 %", "0", "–"],
      ].map((row) => row.map(pct)),
    );
  });

  it("shows a fractional won to one decimal", async () => {
    await openOn(MODEL_RECORD_LIVE_100);

    expect(
      elementsWithText(
        section(LIVE_H2),
        "The favourite won 63.5 of 100 games since launch (November 5, 2026) (64 %).",
      ),
    ).toHaveLength(1);
  });

  it("shows the small-sample note for the full record's 61 games (small_sample true)", async () => {
    await openOn(MODEL_RECORD_FULL);
    expect(elementsWithText(section(LIVE_H2), SMALL_SAMPLE)).toHaveLength(1);
  });

  it.each([
    ["99 games (small_sample true): shown", MODEL_RECORD_LIVE_99, 1],
    ["100 games (small_sample false): not shown", MODEL_RECORD_LIVE_100, 0],
  ])("the small-sample note at %s", async (_label, record, count) => {
    await openOn(record);

    expect(elementsWithText(section(LIVE_H2), SMALL_SAMPLE)).toHaveLength(
      count,
    );
  });

  it.each([
    ["61 games with small_sample false: not shown", 61, false, 0],
    ["150 games with small_sample true: shown", 150, true, 1],
  ])(
    "follows small_sample, never the game count: %s",
    async (_label, games, smallSample, count) => {
      const live = MODEL_RECORD_FULL.live!;
      await openOn({
        ...MODEL_RECORD_FULL,
        live: { ...live, games, small_sample: smallSample },
      });

      expect(elementsWithText(section(LIVE_H2), SMALL_SAMPLE)).toHaveLength(
        count,
      );
    },
  );

  it.each<[string, PredictionModelOut["live"]]>([
    ["null", null],
    [
      "0 games",
      {
        since: "2026-11-05T17:00:00Z",
        games: 0,
        won: 0,
        accuracy: null,
        brier: null,
        small_sample: true,
        calibration: [],
      },
    ],
  ])("shows only the empty line when live is %s", async (_label, live) => {
    await openOn({ ...MODEL_RECORD_FULL, live });
    const section_ = section(LIVE_H2);

    expect(
      [...section_.querySelectorAll("p")].map(textOf).filter((t) => t !== ""),
    ).toEqual([NO_LIVE]);
    expect(section_.querySelectorAll("table")).toHaveLength(0);
    expect(section_.textContent).not.toMatch(/Brier|Fewer than|\d of \d/);
    // The backtest section is untouched.
    expect(elementsWithText(section(BACKTEST_H2), FULL_BACKTEST)).toHaveLength(
      1,
    );
  });
});

describe("since reads in Eastern, whatever the process's zone", () => {
  it("00:30 UTC on 6 November is 5 November in Eastern (process in Asia/Tokyo)", async () => {
    const tz = process.env.TZ;
    process.env.TZ = "Asia/Tokyo";
    try {
      const live = MODEL_RECORD_FULL.live!;
      await openOn({
        ...MODEL_RECORD_FULL,
        live: { ...live, since: "2026-11-06T00:30:00Z" },
      });

      expect(
        elementsWithText(section(LIVE_H2), FULL_LIVE),
        main().textContent ?? "",
      ).toHaveLength(1);
    } finally {
      if (tz === undefined) delete process.env.TZ;
      else process.env.TZ = tz;
    }
  });
});

describe("the tables", () => {
  it("pass the table contract: captions, scopes, each in its own named, focusable region", async () => {
    await openOn(MODEL_RECORD_LIVE_120);
    const page = main();

    expect(page.querySelectorAll("table")).toHaveLength(2);
    expect(tableProblems(page)).toEqual([]);
    const backtest = tableCaptioned(page, BACKTEST_CAPTION);
    const live = tableCaptioned(page, LIVE_CAPTION);
    expect(scrollRegionOf(backtest)).not.toBe(scrollRegionOf(live));
    expect(section(BACKTEST_H2).contains(backtest)).toBe(true);
    expect(section(LIVE_H2).contains(live)).toBe(true);
  });

  it("the row header puts a no-break space before the sign and an en dash between the bounds", async () => {
    await openOn(MODEL_RECORD_FULL);
    const table = tableCaptioned(section(BACKTEST_H2), BACKTEST_CAPTION);

    expect(bodyRows(table)[2].cells[0].textContent).toBe(`70–80${NBSP}%`);
  });

  it("there is no chart: the tables are the record", async () => {
    await openOn(MODEL_RECORD_FULL);

    for (const name of [BACKTEST_H2, LIVE_H2]) {
      const region = section(name);
      expect(region.querySelectorAll("svg, canvas, [role='img']")).toHaveLength(
        0,
      );
    }
  });
});

describe("every figure comes from the response", () => {
  it("a second record renders its own figures, and none of the first's", async () => {
    await openOn(MODEL_RECORD_OTHER);
    const page = main();
    const backtest = section(BACKTEST_H2);
    const live = section(LIVE_H2);

    expect(elementsWithText(page, "Fanwire Elo v2")).toHaveLength(1);
    expect(elementsWithText(page, UNVERIFIED)).toHaveLength(1);
    expect(elementsWithText(backtest, OTHER_BACKTEST)).toHaveLength(1);
    expect(elementsWithText(backtest, OTHER_TESTED)).toHaveLength(1);
    expect(elementsWithText(backtest, brier("0.218"))).toHaveLength(1);
    expect(elementsWithText(live, OTHER_LIVE)).toHaveLength(1);
    expect(elementsWithText(live, brier("0.230"))).toHaveLength(1);
    expect(elementsWithText(live, SMALL_SAMPLE)).toEqual([]);
    expect(rowsOf(tableCaptioned(backtest, BACKTEST_CAPTION))).toEqual(
      [
        ["50–60 %", "7,310", "54 %"],
        ["60–70 %", "6,376", "66 %"],
        ["70–80 %", "3,518", "72 %"],
      ].map((row) => row.map(pct)),
    );
    expect(rowsOf(tableCaptioned(live, LIVE_CAPTION))).toEqual(
      [
        ["50–60 %", "70", "57 %"],
        ["60–70 %", "58", "69 %"],
      ].map((row) => row.map(pct)),
    );

    const text = textOf(page);
    for (const first of [
      FULL_BACKTEST,
      FULL_TESTED,
      FULL_LIVE,
      brier("0.213"),
      brier("0.221"),
      "25,937",
      "3,142",
    ])
      expect(text).not.toContain(first);
  });
});

describe("the words the page never uses (ADR 0039 item 5, ADR 0040 item 10)", () => {
  it.each([
    ["the full record", MODEL_RECORD_FULL],
    ["the second record", MODEL_RECORD_OTHER],
    ["the all-null record", MODEL_RECORD_EMPTY],
  ])("%s: no tip, lock, odds or bet", async (_label, record) => {
    await openOn(record);

    expect(main().textContent ?? "").not.toMatch(FORBIDDEN_FORECAST_WORDS);
  });

  it("shows no margin when the formula is verified", async () => {
    await openOn(MODEL_RECORD_FULL);

    expect(main().textContent ?? "").not.toMatch(/margin|points?\b/i);
  });

  it("the failure state says none of them either", async () => {
    const stub = modelRecordStub(MODEL_RECORD_FULL);
    stub.refuse(500);
    const app = renderAppAt(PATH, "anonymous", [stub.handler]);
    await predictionsSettled(app.queryClient, () => stub.requests.length);
    await screen.findByRole("alert");

    expect(main().textContent ?? "").not.toMatch(FORBIDDEN_FORECAST_WORDS);
  });
});

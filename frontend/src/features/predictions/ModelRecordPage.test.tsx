/**
 * The page at `/predictions/model`, "How does Fanwire calculate team and
 * player ratings?" (ADR 0059, the human's text and order), through the real
 * route table.
 *
 * The interface this file pins:
 *
 * - One read of `GET /predictions/model`; pending a `StatusLine`, 404 the
 *   app's not-found view, any other failure an alert with Retry.
 * - "Back" goes to the entry before this one, whatever it was; opened
 *   directly, with nothing before it, it goes to `/stats/players`.
 * - The h1, one paragraph, then the h2s in order: Game Predictions, Our
 *   predictions so far this season, Team Ratings Formula, Player Ratings
 *   Formula.
 * - The prediction text says what the model reads today: team ratings, no
 *   player rating and no injury list (ADR 0039 item 5).
 * - This season is `this_season` alone: the share, "N of M games", and a
 *   captioned table of ten-point bands with the games called right of the
 *   games in it; a band with no games is left out. Never `live` or
 *   `backtest`. A small sample says so; no games is one line.
 * - Formulas are MathML, each in a named scroll region. The team Elo ones
 *   show only while the featured model is `elo-mov-1`, whose they are. The
 *   player formulas' constants are `GET /ratings/method`'s, and are left out
 *   when that read has none.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";

import { renderAppAt, renderAppWithHistory } from "../../test/app-route";
import {
  FORBIDDEN_FORECAST_WORDS,
  MODEL_RECORD_EMPTY,
  MODEL_RECORD_FULL,
  MODEL_RECORD_OTHER,
  heldPredictions,
  modelRecordStub,
  predictionsSettled,
  type HeldPredictions,
  type PredictionModelOut,
  type PredictionsStub,
} from "../../test/predictions";
import { methodStub, testMethod, type MethodOut } from "../../test/ratings";
import { bodyRows, tableCaptioned } from "../../test/tables";

const PATH = "/predictions/model";
const H1 = "How does Fanwire calculate team and player ratings?";
const SEASON_H2 = "Our predictions so far this season";
const TEAM_H2 = "Team Ratings Formula";
const PLAYER_H2 = "Player Ratings Formula";

let held: HeldPredictions | null = null;

afterEach(() => {
  held?.release();
  held = null;
});

function textOf(element: Element): string {
  return (element.textContent ?? "").replace(/\s+/g, " ").trim();
}

function main(): HTMLElement {
  return screen.getByRole("main");
}

function section(name: string): HTMLElement {
  return within(main()).getByRole("region", { name });
}

function formulas(root: HTMLElement): string[] {
  return [...root.querySelectorAll("math")].map(
    (math) =>
      math.closest('[role="region"]')?.getAttribute("aria-label") ?? "unnamed",
  );
}

async function openOn(
  record: PredictionModelOut,
  method: () => MethodOut | null = testMethod,
): Promise<PredictionsStub> {
  const stub = modelRecordStub(record);
  const app = renderAppAt(PATH, "anonymous", [
    stub.handler,
    methodStub(method).handler,
  ]);
  await screen.findByRole("heading", { level: 1, name: H1 });
  await predictionsSettled(app.queryClient, () => stub.requests.length);
  return stub;
}

describe("the read", () => {
  it("reads GET /predictions/model exactly once", async () => {
    const stub = await openOn(MODEL_RECORD_FULL);
    expect(stub.requests).toHaveLength(1);
  });

  it("shows a status while pending", async () => {
    held = heldPredictions();
    renderAppAt(PATH, "anonymous", [held.handler]);

    const loading = await screen.findByText("Loading the record…");
    expect(loading.closest('[role="status"]')).not.toBeNull();
    await waitFor(() => expect(held?.requests.length).toBeGreaterThan(0));
  });

  it("renders the app's not-found view on a 404 (the flag off)", async () => {
    const stub = modelRecordStub(MODEL_RECORD_FULL);
    stub.refuse(404, "Not Found");
    renderAppAt(PATH, "anonymous", [stub.handler]);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Not found" }),
    ).toBeInTheDocument();
  });

  it("shows the alert on a failure, and Retry reads again", async () => {
    const user = userEvent.setup();
    const stub = modelRecordStub(MODEL_RECORD_FULL);
    stub.refuse(500);
    renderAppAt(PATH, "anonymous", [stub.handler]);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We could not load the record just now.",
    );

    stub.recover();
    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(
      await screen.findByRole("heading", { level: 2, name: SEASON_H2 }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("Back", () => {
  it.each(["/stats/players?tab=all-time", "/search"])(
    "returns to the page before it, %s",
    async (before) => {
      const user = userEvent.setup();
      const { router } = renderAppWithHistory(
        { initialEntries: ["/stats/records", before, PATH] },
        "anonymous",
        [modelRecordStub(MODEL_RECORD_FULL).handler],
      );
      await user.click(await screen.findByRole("button", { name: "Back" }));

      await waitFor(() =>
        expect(
          router.state.location.pathname + router.state.location.search,
        ).toBe(before),
      );
    },
  );

  it("opened directly, goes to the players list", async () => {
    const user = userEvent.setup();
    const { router } = renderAppAt(PATH, "anonymous", [
      modelRecordStub(MODEL_RECORD_FULL).handler,
    ]);
    await user.click(await screen.findByRole("button", { name: "Back" }));

    await waitFor(() =>
      expect(router.state.location.pathname).toBe("/stats/players"),
    );
  });
});

describe("the text", () => {
  it("has the one h1 and the four h2s in order", async () => {
    await openOn(MODEL_RECORD_FULL);

    expect(
      within(main()).getAllByRole("heading", { level: 1 }).map(textOf),
    ).toEqual([H1]);
    expect(
      within(main()).getAllByRole("heading", { level: 2 }).map(textOf),
    ).toEqual(["Game Predictions", SEASON_H2, TEAM_H2, PLAYER_H2]);
  });

  it("explains the ratings, and what a prediction reads and does not", async () => {
    await openOn(MODEL_RECORD_FULL);

    expect(main()).toHaveTextContent(
      /purely based on game outcomes and box score figures/,
    );
    const predictions = section("Game Predictions");
    expect(predictions).toHaveTextContent(/always be 50.% or more/);
    expect(predictions).toHaveTextContent(
      /do not yet take player ratings or the injury list into account/,
    );
  });

  it("no longer carries the backtest, the Brier score or the fit's report", async () => {
    await openOn(MODEL_RECORD_FULL);

    expect(main()).not.toHaveTextContent(
      /Brier|backtest|past seasons|since launch|Fitted on|25,937/i,
    );
  });

  it("uses none of the forbidden forecast words", async () => {
    await openOn(MODEL_RECORD_FULL);
    expect(main().textContent).not.toMatch(FORBIDDEN_FORECAST_WORDS);
  });
});

describe("our predictions so far this season", () => {
  function rows(root: HTMLElement): string[][] {
    return bodyRows(tableCaptioned(root, /2026-27|2027-28/)).map((row) =>
      [...row.cells].map(textOf).filter((text) => text !== ""),
    );
  }

  it("shows this season's share and count, and a row per ten-point band with games", async () => {
    await openOn(MODEL_RECORD_FULL);
    const root = section(SEASON_H2);

    expect(root).toHaveTextContent(/66.%/);
    expect(root).toHaveTextContent("40 of 61 games");
    expect(rows(root)).toEqual([
      ["50–60 %", "15 of 27"],
      ["60–70 %", "14 of 21"],
      ["70–80 %", "11 of 13"],
    ]);
    expect(root).toHaveTextContent(/fewer than 100 games/i);
  });

  it("is this_season's, not the record since launch's", async () => {
    const live = { ...MODEL_RECORD_FULL.live!, games: 999, won: 500 };
    await openOn({ ...MODEL_RECORD_FULL, live });

    expect(section(SEASON_H2)).toHaveTextContent("40 of 61 games");
    expect(main()).not.toHaveTextContent("999");
  });

  it("keeps a half (a 50/50 forecast) and drops the note on a full sample", async () => {
    await openOn(MODEL_RECORD_OTHER);
    const root = section(SEASON_H2);

    expect(root).toHaveTextContent("80.5 of 128 games");
    expect(rows(root)).toEqual([
      ["50–60 %", "40.5 of 70"],
      ["90–100 %", "40 of 58"],
    ]);
    expect(root).not.toHaveTextContent(/fewer than 100/i);
  });

  it.each<[string, PredictionModelOut]>([
    ["no record", MODEL_RECORD_EMPTY],
    [
      "no finished game",
      {
        ...MODEL_RECORD_FULL,
        this_season: {
          ...MODEL_RECORD_FULL.this_season!,
          games: 0,
          won: 0,
          accuracy: null,
        },
      },
    ],
  ])("says so with %s, and shows no table", async (_name, record) => {
    await openOn(record);
    const root = section(SEASON_H2);

    expect(root).toHaveTextContent("No finished games yet this season.");
    expect(within(root).queryByRole("table")).toBeNull();
  });
});

describe("the formulas", () => {
  it("shows the team formulas while elo-mov-1 makes the predictions", async () => {
    await openOn({ ...MODEL_RECORD_FULL, key: "elo-mov-1" });

    expect(formulas(section(TEAM_H2))).toEqual([
      "Team rating",
      "Win probability",
      "Predictive strength, after each game",
      "Predictive strength, between seasons",
    ]);
  });

  it("shows only the team rating's for another featured model", async () => {
    await openOn(MODEL_RECORD_OTHER);
    expect(formulas(section(TEAM_H2))).toEqual(["Team rating"]);
  });

  it("shows the player formulas: performance, current and all-time, with the API's constants", async () => {
    await openOn(MODEL_RECORD_FULL, () => {
      const method = testMethod();
      return {
        ...method,
        params: {
          ...method.params,
          k: 0.375,
          weights: { pts: 0.35, fga: -0.15000000000000002 },
        },
      };
    });
    const root = section(PLAYER_H2);
    await within(root).findByText("K = 0.375");

    expect(formulas(root)).toEqual([
      "Box score value",
      "Game performance score",
      "Current rating, after each game",
      "Current rating, between seasons",
      "All-time rating",
    ]);
    expect(
      within(root).getAllByRole("heading", { level: 3 }).map(textOf),
    ).toEqual(["Performance score", "Current rating", "All-time rating"]);
    expect(root).toHaveTextContent("PTS 0.35");
    expect(root).toHaveTextContent("FGA −0.15");
    expect(root.textContent).not.toContain("0000000");
  });

  it.each<[string, () => MethodOut | null]>([
    ["absent", () => null],
    ["unfitted", () => testMethod({ fitted: false, fit: null, scores: null })],
  ])(
    "keeps the formulas without constants while the method is %s",
    async (_name, method) => {
      await openOn(MODEL_RECORD_FULL, method);
      const root = section(PLAYER_H2);

      expect(formulas(root)).toHaveLength(5);
      expect(root).not.toHaveTextContent(/PTS/);
    },
  );
});

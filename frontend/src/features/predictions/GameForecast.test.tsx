/**
 * FRONTEND-062: the game page's forecast block, `GameForecast`, alone
 * (`renderWithProviders`, the FRONTEND-061 stubs). Where it sits on the page
 * is `features/games/game-forecast.test.tsx`'s.
 *
 * The interface this file pins:
 *
 * - `features/predictions/GameForecast.tsx` has the **named** export
 *   `GameForecast`, props `{ nbaGameId: number; home: TeamRefOut; away:
 *   TeamRefOut }` (the game detail's `nba_game_id`, `home_team`,
 *   `away_team`). It reads `GET /predictions/games/{nbaGameId}` itself.
 * - For a game whose state is `settled` with an `our_prediction`, in DOM
 *   order: a paragraph "We gave Phoenix Suns 64 %" (the favourite's full
 *   name and share); then a group named "Our prediction: Phoenix Suns 64
 *   percent, Toronto Raptors 36 percent" holding the line "PHX 64 % … 36 %
 *   TOR" (away on the left, home on the right, the bar between); then the
 *   link "How accurate is this?" to `/predictions/model`, its arrow
 *   `aria-hidden`. FRONTEND-074 (F19) removed the visible label "Our
 *   prediction" that stood above the line (`forecast-label.test.tsx`).
 * - The figures are text with a no-break space before the sign, each in an
 *   element with `Forecast.module.css`'s `figure` class.
 * - The bar: one element inside an `aria-hidden` subtree, `bar` class, no
 *   text, exactly two children, away then home (`away` and `home` classes),
 *   whose `style.inlineSize` is that side's share ("64%", "36%").
 * - **Nothing** (no text at all) while the read is pending, on a 404, on a
 *   500 (and no alert), when `our_prediction` is null, and when the state is
 *   `void` or `open`. "Nothing" is asserted only after the stub has recorded
 *   the request and the query has settled.
 * - No forecast copy says tip, lock, odds or bet; `expected_margin` is never
 *   shown.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import {
  TEST_AWAY_TEAM,
  TEST_HOME_TEAM,
  testGameDetail,
} from "../../test/games";
import {
  FORBIDDEN_FORECAST_WORDS,
  GAME_PAGE_GAME_ID,
  PREDICTION_GAME_PAGE,
  elementWithText,
  elementsWithText,
  heldPredictions,
  predictionGameStub,
  predictionsSettled,
  testOurPrediction,
  type HeldPredictions,
  type PredictionGameOut,
  type PredictionsStub,
} from "../../test/predictions";
import { createTestQueryClient, renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import styles from "./Forecast.module.css";
import { GameForecast } from "./GameForecast";

/** The visible line: away and its share, the bar (no text), home's share and home. */
const LINE = /^PHX ?64 % ?36 % ?TOR$/;

const FULL_NAME =
  "Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36 percent";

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

function isVisible(element: Element): boolean {
  return (
    element.closest(".visually-hidden") === null &&
    !element.hasAttribute("hidden")
  );
}

/** The game page fixture with `overrides`. */
function gamePage(overrides: Partial<PredictionGameOut>): PredictionGameOut {
  return { ...PREDICTION_GAME_PAGE, ...overrides };
}

/** Render the block for the game page's game, answered by `stub`. */
async function show(stub: PredictionsStub = predictionGameStub()) {
  server.use(stub.handler);
  const queryClient = createTestQueryClient();
  const view = renderWithProviders(
    <GameForecast
      nbaGameId={GAME_PAGE_GAME_ID}
      home={TEST_HOME_TEAM}
      away={TEST_AWAY_TEAM}
    />,
    { queryClient },
  );
  await predictionsSettled(queryClient, () => stub.requests.length);
  return { ...view, queryClient, stub };
}

/** The bar's two parts: the elements under `root` given an inline size. */
function barParts(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>("*")].filter(
    (element) => element.style.inlineSize !== "",
  );
}

describe("a settled game with a forecast", () => {
  it("reads the game by the nba_game_id it is given", async () => {
    const { stub } = await show();

    expect(stub.requests).toHaveLength(1);
    expect(stub.requests[0].method).toBe("GET");
    expect(stub.requests[0].nbaGameId).toBe(testGameDetail().nba_game_id);
    expect(stub.requests[0].path).toMatch(/\/predictions\/games\/22300417$/);
  });

  it("says first, as a paragraph, the share the favourite was given, by full name", async () => {
    const { container } = await show();

    const sentence = await screen.findByText(/We gave/);
    const paragraph = elementWithText(container, "We gave Phoenix Suns 64 %");
    expect(paragraph.tagName).toBe("P");
    expect(paragraph.contains(sentence) || paragraph === sentence).toBe(true);
    expect(isVisible(paragraph)).toBe(true);
    expect(paragraph.textContent).toContain("64 %");
  });

  it("then a group named by the full sentence, favourite first", async () => {
    const { container } = await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const paragraph = elementWithText(container, "We gave Phoenix Suns 64 %");
    expect(group.contains(paragraph)).toBe(false);
    expect(follows(paragraph, group)).toBe(true);
  });

  // FRONTEND-074 (F19) changed this: the group held the visible label "Our
  // prediction" above the line; the label is gone.
  it("the group holds the line PHX 64 % … 36 % TOR, with no visible label", async () => {
    await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const line = elementWithText(group, LINE);
    expect(isVisible(line)).toBe(true);
    expect(elementsWithText(group, "Our prediction").filter(isVisible)).toEqual(
      [],
    );
    expect(line.textContent).toContain("64 %");
    expect(line.textContent).toContain("36 %");
  });

  it("puts the bar between the two figures, each figure in the figure class", async () => {
    await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const line = elementWithText(group, LINE);
    const away = elementWithText(line, "64 %");
    const home = elementWithText(line, "36 %");
    const [part] = barParts(group);
    expect(part).toBeDefined();
    const bar = part.parentElement as HTMLElement;

    expect(away).toHaveClass(styles.figure);
    expect(home).toHaveClass(styles.figure);
    expect(line.contains(bar)).toBe(true);
    expect(follows(away, bar)).toBe(true);
    expect(follows(bar, home)).toBe(true);
  });

  it("then the link How accurate is this? to /predictions/model, ending with its hidden chevron", async () => {
    await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const link = screen.getByRole("link", { name: "How accurate is this?" });
    const line = elementWithText(group, LINE);
    expect(link).toHaveAttribute("href", "/predictions/model");
    expect(follows(line, link)).toBe(true);
    expect(screen.getAllByRole("link")).toEqual([link]);
    const chevrons = link.querySelectorAll('svg[aria-hidden="true"]');
    expect(chevrons).toHaveLength(1);
    const text = [...link.childNodes].find((node) =>
      (node.textContent ?? "").includes("How accurate is this?"),
    );
    expect(text, "the link's text").toBeDefined();
    expect(follows(text as Node, chevrons[0])).toBe(true);
    expect(link.textContent ?? "").not.toMatch(/→/);
    expect(textOf(link)).toBe("How accurate is this?");
  });

  it("reads the sentence once: the visible abbreviations are hidden from it", async () => {
    await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const line = elementWithText(group, LINE);
    expect(line.closest('[aria-hidden="true"]')).not.toBeNull();
  });
});

describe("the bar", () => {
  it("is aria-hidden, holds exactly two parts, away then home, sized by the shares", async () => {
    await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const parts = barParts(group);
    expect(parts).toHaveLength(2);
    const bar = parts[0].parentElement as HTMLElement;
    expect(parts[1].parentElement).toBe(bar);
    expect([...bar.children]).toEqual(parts);
    expect(bar.closest('[aria-hidden="true"]')).not.toBeNull();
    expect(bar).toHaveClass(styles.bar);
    expect(parts[0]).toHaveClass(styles.away);
    expect(parts[1]).toHaveClass(styles.home);
    expect(parts[0].style.inlineSize).toBe("64%");
    expect(parts[1].style.inlineSize).toBe("36%");
  });

  it("has no text and no figure of its own", async () => {
    await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    const bar = barParts(group)[0].parentElement as HTMLElement;
    expect(bar.textContent).toBe("");
    expect(bar.getAttribute("aria-label")).toBeNull();
    expect(bar.getAttribute("title")).toBeNull();
  });

  it("is the only element of the block with an inline style", async () => {
    const { container } = await show();
    await screen.findByRole("group", { name: FULL_NAME });

    const styled = [...container.querySelectorAll<HTMLElement>("[style]")];
    expect(styled).toEqual(barParts(container));
    for (const element of styled) {
      expect(element.getAttribute("style")).not.toMatch(/--team-|color/i);
    }
  });
});

describe("the favourite", () => {
  it("is the home team when it has the larger share: We gave Toronto Raptors 64 %", async () => {
    const { container } = await show(
      predictionGameStub(() =>
        gamePage({
          our_prediction: testOurPrediction({ home_win_prob: 0.6449 }),
        }),
      ),
    );

    const group = await screen.findByRole("group", {
      name: "Our prediction: Toronto Raptors 64 percent, Phoenix Suns 36 percent",
    });
    expect(
      elementWithText(container, "We gave Toronto Raptors 64 %"),
    ).toBeDefined();
    expect(elementWithText(group, /^PHX ?36 % ?64 % ?TOR$/)).toBeDefined();
    const parts = barParts(group);
    expect(parts.map((part) => part.style.inlineSize)).toEqual(["36%", "64%"]);
  });

  it("is the home team at 50/50", async () => {
    const { container } = await show(
      predictionGameStub(() =>
        gamePage({ our_prediction: testOurPrediction({ home_win_prob: 0.5 }) }),
      ),
    );

    await screen.findByRole("group", {
      name: "Our prediction: Toronto Raptors 50 percent, Phoenix Suns 50 percent",
    });
    expect(
      elementWithText(container, "We gave Toronto Raptors 50 %"),
    ).toBeDefined();
  });

  it("rounds from basis points: 0.645 for the home team reads 65 and 35", async () => {
    const { container } = await show(
      predictionGameStub(() =>
        gamePage({
          our_prediction: testOurPrediction({ home_win_prob: 0.645 }),
        }),
      ),
    );

    const group = await screen.findByRole("group", {
      name: "Our prediction: Toronto Raptors 65 percent, Phoenix Suns 35 percent",
    });
    expect(
      elementWithText(container, "We gave Toronto Raptors 65 %"),
    ).toBeDefined();
    expect(elementWithText(group, /^PHX ?35 % ?65 % ?TOR$/)).toBeDefined();
  });
});

describe("the copy", () => {
  it("says no tip, lock, odds or bet, in its text or its names", async () => {
    const { container } = await show();
    const group = await screen.findByRole("group", { name: FULL_NAME });
    const link = within(container).getByRole("link");

    for (const copy of [
      textOf(container),
      FULL_NAME,
      group.getAttribute("aria-label") ?? "",
      textOf(link),
    ]) {
      expect(copy).not.toMatch(FORBIDDEN_FORECAST_WORDS);
    }
  });

  it("never shows the expected margin", async () => {
    const margin = PREDICTION_GAME_PAGE.our_prediction?.expected_margin;
    expect(margin).toBe(-4.2);
    const { container } = await show();
    await screen.findByRole("group", { name: FULL_NAME });

    expect(textOf(container)).not.toMatch(/4\.2|\bmargin\b/i);
  });
});

describe("renders nothing (the 404 switch)", () => {
  async function nothing(stub: PredictionsStub): Promise<HTMLElement> {
    const { container } = await show(stub);
    expect(container.textContent).toBe("");
    expect(screen.queryAllByRole("group")).toEqual([]);
    expect(screen.queryAllByRole("link")).toEqual([]);
    expect(screen.queryAllByRole("alert")).toEqual([]);
    expect(screen.queryAllByRole("status")).toEqual([]);
    return container;
  }

  it("while the read is pending", async () => {
    held = heldPredictions();
    server.use(held.handler);
    const view = renderWithProviders(
      <GameForecast
        nbaGameId={GAME_PAGE_GAME_ID}
        home={TEST_HOME_TEAM}
        away={TEST_AWAY_TEAM}
      />,
    );
    const requests = held.requests;
    // The read stays pending: wait for it to be asked, never for an answer.
    await waitFor(() => expect(requests.length).toBeGreaterThan(0));

    expect(requests).toEqual([`/api/predictions/games/${GAME_PAGE_GAME_ID}`]);
    expect(view.container.textContent).toBe("");
    expect(screen.queryAllByRole("status")).toEqual([]);
    expect(screen.queryAllByRole("alert")).toEqual([]);
  });

  it("on a 404 (the flag off)", async () => {
    const stub = predictionGameStub();
    stub.refuse(404, "Not Found");
    await nothing(stub);
  });

  it("on a 500, with no alert", async () => {
    const stub = predictionGameStub();
    stub.refuse(500);
    await nothing(stub);
  });

  it("when the game has no forecast (our_prediction null)", async () => {
    await nothing(predictionGameStub(() => gamePage({ our_prediction: null })));
  });

  it("when the game is void", async () => {
    await nothing(predictionGameStub(() => gamePage({ state: "void" })));
  });

  it("when the game is still open", async () => {
    await nothing(predictionGameStub(() => gamePage({ state: "open" })));
  });
});

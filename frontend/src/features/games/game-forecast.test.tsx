/**
 * FRONTEND-062: the forecast on the game page, through the real route table
 * (`renderAppAt("/games/<id>", "anonymous")` with `gameDetailStub`). What
 * the block itself shows is `features/predictions/GameForecast.test.tsx`'s.
 *
 * - The page reads `GET /predictions/games/{nba_game_id}` with the game
 *   detail's `nba_game_id` (22300417), never its `id` (501).
 * - The block sits immediately after the header (the score block) and before
 *   the line score: "We gave Phoenix Suns 64 %", the group "Our prediction:
 *   Phoenix Suns 64 percent, Toronto Raptors 36 percent", and the link "How
 *   accurate is this?".
 * - **Flag off** (every predictions read 404), and on a 500: the page's text
 *   and link names are main's, exactly (recorded below from main), with no
 *   alert.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { renderAppAt } from "../../test/app-route";
import { textOf } from "../../test/compose-modal";
import { gameDetailStub, testGameDetail } from "../../test/games";
import {
  elementWithText,
  heldPredictions,
  predictionGameStub,
  predictionsSettled,
  type HeldPredictions,
  type PredictionsStub,
} from "../../test/predictions";

const GAME = testGameDetail();
const FULL_NAME =
  "Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36 percent";

/**
 * The page's text without predictions, as on main, collapsed: FRONTEND-074
 * changed it from FRONTEND-062's recording (the scroll hint and the eighteen
 * columns). Now: no hint; the human's thirteen columns (item 6); each starter's
 * position after the name; made–attempted with an en dash; a Percentages row
 * after Totals. It is compared with all whitespace removed and the minus sign
 * read as a hyphen, so the spacing inside a cell and the minus's spelling are
 * not what this pins: that predictions off changes nothing else is.
 */
const MAIN_TEXT =
  "PHX Phoenix Suns 109 at TOR Toronto Raptors 11715 Jan 2024Line scoreTeamQ1Q2Q3Q4TPHX25273027109TOR30283128117Raptors 117Suns 109TOR Toronto RaptorsToronto Raptors box scorePlayerMINPTSFG3PTFTREBASTTOSTLBLKPF+/-Scottie Barnes F27:04228–132–54–4752103+12Immanuel Quickley G35:00259–183–84–5470000+8Gradey Dick4:0500–00–00–0000000-3Chris Boucher0:5921–10–00–00000000Totals67:084918–325–138–911122103Percentages56.338.588.9Jakob Poeltl: Injury/Illness - Left Knee; SorenessJamal Shead: Did not play";

/** `text` with no whitespace and U+2212 read as a hyphen, for `MAIN_TEXT`. */
function squashed(text: string): string {
  return text.replace(/\s+/g, "").replace(/\u2212/g, "-");
}

const MAIN_LINK_NAMES = [
  "Phoenix Suns",
  "Toronto Raptors",
  "Scottie Barnes",
  "Immanuel Quickley",
  "Gradey Dick",
  "Chris Boucher",
];

let held: HeldPredictions | null = null;

afterEach(() => {
  held?.release();
  held = null;
});

function main(): HTMLElement {
  return screen.getByRole("main");
}

function follows(first: Node, second: Node): boolean {
  return (
    (first.compareDocumentPosition(second) &
      Node.DOCUMENT_POSITION_FOLLOWING) !==
    0
  );
}

/**
 * FRONTEND-065: the shell (`routes/AppLayout.tsx`) reads
 * `GET /predictions/model` once per app load, to know whether predictions are
 * available (`features/predictions/available.ts`). That read is the shell's,
 * not the page's: `paths` without exactly that path, its first occurrence
 * only, so a second model read would still be counted.
 */
const SHELL_AVAILABILITY_READ = "/api/predictions/model";

function withoutShellAvailabilityRead(paths: readonly string[]): string[] {
  const index = paths.indexOf(SHELL_AVAILABILITY_READ);
  return index === -1
    ? [...paths]
    : [...paths.slice(0, index), ...paths.slice(index + 1)];
}

async function openGame(stub: PredictionsStub) {
  const app = renderAppAt(`/games/${GAME.id}`, "anonymous", [
    gameDetailStub([GAME]).handler,
    stub.handler,
  ]);
  await screen.findByRole("region", { name: "Line score" });
  await predictionsSettled(app.queryClient, () => stub.requests.length);
  return app;
}

describe("the game page's forecast", () => {
  it("reads the forecast by the game's nba_game_id, once", async () => {
    const stub = predictionGameStub();
    await openGame(stub);

    expect(stub.requests).toHaveLength(1);
    expect(stub.requests[0].method).toBe("GET");
    expect(stub.requests[0].nbaGameId).toBe(GAME.nba_game_id);
    expect(stub.requests[0].path).toBe(
      `/api/predictions/games/${GAME.nba_game_id}`,
    );
  });

  it("follows the header (the score block) and precedes the line score", async () => {
    const stub = predictionGameStub();
    await openGame(stub);

    const group = await within(main()).findByRole("group", {
      name: FULL_NAME,
    });
    const header = within(main())
      .getByRole("heading", { level: 1 })
      .closest("header") as HTMLElement;
    const weGave = elementWithText(main(), "We gave Phoenix Suns 64 %");
    const link = within(main()).getByRole("link", {
      name: "How accurate is this?",
    });
    const lineScore = within(main()).getByRole("region", {
      name: "Line score",
    });

    expect(header).not.toBeNull();
    expect(header.contains(weGave)).toBe(false);
    expect(follows(header, weGave)).toBe(true);
    expect(follows(weGave, group)).toBe(true);
    expect(follows(group, lineScore)).toBe(true);
    expect(follows(link, lineScore)).toBe(true);
    expect(lineScore.contains(weGave)).toBe(false);
    expect(link).toHaveAttribute("href", "/predictions/model");
  });

  it("sits immediately after the header: nothing of the page's between them", async () => {
    const stub = predictionGameStub();
    await openGame(stub);

    await within(main()).findByRole("group", { name: FULL_NAME });
    const header = within(main())
      .getByRole("heading", { level: 1 })
      .closest("header") as HTMLElement;
    const lineScore = within(main()).getByRole("region", {
      name: "Line score",
    });
    // The text between the header and the line score is the forecast's alone.
    const between: string[] = [];
    let node = header.nextElementSibling;
    while (node !== null && !node.contains(lineScore) && node !== lineScore) {
      between.push(textOf(node));
      node = node.nextElementSibling;
    }
    expect(between.join(" ")).toMatch(/^We gave Phoenix Suns 64 %/);
    expect(between.join(" ")).toMatch(/How accurate is this\?/);
  });
});

describe("the game page with the flag off", () => {
  it("reads exactly as on main: the same text and the same link names", async () => {
    const stub = predictionGameStub();
    stub.refuse(404, "Not Found");
    await openGame(stub);

    expect(squashed(textOf(main()))).toBe(squashed(MAIN_TEXT));
    const links = within(main()).getAllByRole("link");
    expect(links).toHaveLength(MAIN_LINK_NAMES.length);
    links.forEach((link, index) =>
      expect(link).toHaveAccessibleName(MAIN_LINK_NAMES[index]),
    );
  });

  it("a failed read (500) shows no alert, and the page reads as on main", async () => {
    const stub = predictionGameStub();
    stub.refuse(500);
    await openGame(stub);

    expect(within(main()).queryAllByRole("alert")).toEqual([]);
    expect(squashed(textOf(main()))).toBe(squashed(MAIN_TEXT));
  });

  it("while the read is pending, the page is already main's", async () => {
    held = heldPredictions();
    const pending = held;
    renderAppAt(`/games/${GAME.id}`, "anonymous", [
      gameDetailStub([GAME]).handler,
      pending.handler,
    ]);
    await screen.findByRole("region", { name: "Line score" });
    await waitFor(() =>
      expect(
        withoutShellAvailabilityRead(pending.requests).length,
      ).toBeGreaterThan(0),
    );

    expect(withoutShellAvailabilityRead(pending.requests)).toEqual([
      `/api/predictions/games/${GAME.nba_game_id}`,
    ]);
    expect(squashed(textOf(main()))).toBe(squashed(MAIN_TEXT));
  });
});

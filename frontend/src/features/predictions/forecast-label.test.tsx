/**
 * FRONTEND-074 (UI review F19): the forecast loses its visible "Our
 * prediction" label. Three lines carried one figure; now the sentence and the
 * bar line carry it.
 *
 * The interface this file pins (`GameForecast` alone, the FRONTEND-061
 * stubs, as `GameForecast.test.tsx` renders it):
 *
 * - No visible element reads "Our prediction": nothing whose text starts with
 *   it outside base.css's `visually-hidden` text.
 * - The group's accessible name is unchanged, from its hidden sentence:
 *   "Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36 percent".
 * - "We gave Phoenix Suns 64 %", the abbreviated line and "How accurate is
 *   this?" stay.
 * - `Forecast.module.css` has no `.label` rule (nothing else uses it).
 */
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { readSrcFile, allBlocks, parseCss, selectors } from "../../test/css";
import { TEST_AWAY_TEAM, TEST_HOME_TEAM } from "../../test/games";
import { lastCompoundClasses } from "../../test/module-css";
import {
  GAME_PAGE_GAME_ID,
  elementWithText,
  elementsWithText,
  predictionGameStub,
  predictionsSettled,
} from "../../test/predictions";
import { createTestQueryClient, renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { GameForecast } from "./GameForecast";

const FULL_NAME =
  "Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36 percent";

async function show() {
  const stub = predictionGameStub();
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
  return view;
}

describe("the forecast without its label (F19)", () => {
  it("shows no visible element reading Our prediction", async () => {
    const { container } = await show();
    await screen.findByRole("group", { name: FULL_NAME });

    const visible = elementsWithText(container, /^Our prediction/i).filter(
      (element) => element.closest(".visually-hidden") === null,
    );
    expect(visible).toEqual([]);
  });

  it("keeps the group's name, the sentence, the line and the link", async () => {
    const { container } = await show();

    const group = await screen.findByRole("group", { name: FULL_NAME });
    elementWithText(container, "We gave Phoenix Suns 64 %");
    elementWithText(group, /^PHX ?64 % ?36 % ?TOR$/);
    expect(
      screen.getByRole("link", { name: "How accurate is this?" }),
    ).toHaveAttribute("href", "/predictions/model");
  });

  it("drops the .label rule from Forecast.module.css", () => {
    const blocks = allBlocks(
      parseCss(readSrcFile("features/predictions/Forecast.module.css")),
    );

    expect(blocks.length).toBeGreaterThan(5);
    const label = blocks.filter((block) =>
      selectors(block).some((selector) =>
        lastCompoundClasses(selector).includes("label"),
      ),
    );
    expect(label).toEqual([]);
  });
});

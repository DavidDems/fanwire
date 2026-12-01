/**
 * FRONTEND-068: a pick as the composer's address link. "Share" on a pick
 * (`features/predictions/postLinks.ts`) opens
 * `/compose?link=pick&ref=<pick id>&game=<nba_game_id>`, FRONTEND-013's
 * address contract with a fourth form. This replaces POSTS-011's placeholders
 * (`pick-link-minimal.test.ts`: `describeBareLink` "Pick 42" and an
 * `checkAddressLink` that always refuses).
 *
 * - **`dataLinkIn`** accepts exactly `link=pick` with a digits-only positive
 *   `ref` and `game`, and no `scope`, answering
 *   `{ link: { type: "pick", ref_id }, gameId }`; every other form is `null`.
 *   `game` is how the pick is found, not part of what the server receives: no
 *   single-pick read exists.
 * - **`checkAddressLink`** for a pick reads
 *   `GET /predictions/games/{gameId}` and accepts only when its `my_pick` has
 *   the address's id and is not void, with the summary "Your pick: Boston
 *   Celtics · +14": the team named by `my_pick.picked_team_id` from
 *   `GET /events/teams` (`fetchTeams`), because the game read carries no teams
 *   (ADR 0049 item 6), and the value `my_pick.points_if_correct`. Otherwise one
 *   of two notes. The notes use the typographic apostrophe, as every compose
 *   note does (FRONTEND-059, `typographic-apostrophes.test.ts`), so the spec's
 *   "can't" is "can’t" here.
 * - **`describeBareLink`** words a bare pick "Your pick"; `dataLinkKey` keys
 *   it apart from a game result with the same id.
 * - **The page**: with a pick attached the summary region is "Attached pick"
 *   and its button "Remove attached pick" (stats keep "Attached stats" and
 *   "Remove attached stats"), and `POST /posts` sends
 *   `data_link: { type: "pick", ref_id }` with only its own keys.
 * - **Refusals.** `POST /posts` refuses a pick with `link_target_not_found`,
 *   `pick_not_yours` or `pick_void` (`0x03b-posts-actions.md`, POSTS-011's
 *   `validate_pick_link`). Each gets its own message. `link_target_not_found`
 *   is the stats' code too: with a pick attached it names the pick, with
 *   stats attached it keeps the stats' message. The words are the test
 *   author's, in the six stats messages' pattern; the spec gives none.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http } from "msw";
import { afterEach, describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import { attachServer, textOf } from "../../test/attach";
import { renderWithAuth } from "../../test/auth";
import { createPost } from "../../test/compose";
import {
  OPEN_BOS_AT_MIA,
  VOID_PHX_AT_NYK,
  WON_BOS_AT_MIA,
  pickGameOf,
  pickTeams,
} from "../../test/my-picks";
import {
  predictionGameStub,
  type PredictionsStub,
} from "../../test/predictions";
import { server } from "../../test/server";
import { checkAddressLink, describeBareLink } from "./attachmentReads";
import { ComposePage, dataLinkIn } from "./ComposePage";
import { dataLinkKey, type DataLink } from "./dataLink";

type CreatePostRequest = components["schemas"]["CreatePostRequest"];
type PredictionGameOut = components["schemas"]["PredictionGameOut"];
type TeamOut = components["schemas"]["TeamOut"];

const PICK_ID = OPEN_BOS_AT_MIA.id;
const GAME_ID = OPEN_BOS_AT_MIA.nba_game_id;
const PICK: DataLink = { type: "pick", ref_id: PICK_ID };
const ADDRESS = `?link=pick&ref=${PICK_ID}&game=${GAME_ID}`;
const SUMMARY = "Your pick: Boston Celtics · +14";

const NOT_FOUND =
  "That pick could not be found, so nothing is attached. You can still attach stats yourself.";
const NOT_COUNTED =
  "A pick that was not counted can’t be shared, so nothing is attached. You can still attach stats yourself.";

function parse(query: string) {
  return dataLinkIn(new URLSearchParams(query));
}

interface PickReads {
  game: PredictionsStub;
  /** One entry per `GET /events/teams`. */
  teams: string[];
}

/** The game read answering `games` (404 for any other id), and the teams. */
function pickReads(
  games: Record<number, PredictionGameOut> = {
    [GAME_ID]: pickGameOf(OPEN_BOS_AT_MIA),
  },
): PickReads {
  const game = predictionGameStub(games);
  const teams: string[] = [];
  server.use(
    game.handler,
    http.get("*/events/teams", ({ request }) => {
      teams.push(request.url);
      return HttpResponse.json<TeamOut[]>(pickTeams());
    }),
  );
  return { game, teams };
}

// ------------------------------------------------------------ the parser

describe("dataLinkIn reads a pick", () => {
  it("accepts link=pick with a ref and a game, the game kept apart from the link", () => {
    expect(parse(`link=pick&ref=${PICK_ID}&game=${GAME_ID}`)).toEqual({
      link: { type: "pick", ref_id: PICK_ID },
      gameId: GAME_ID,
    });
  });

  it("gives the link only its own keys", () => {
    const parsed = parse(`link=pick&ref=${PICK_ID}&game=${GAME_ID}`);

    expect(Object.keys(parsed?.link ?? {}).sort()).toEqual(["ref_id", "type"]);
  });

  it("ignores the parameters that are not part of a link", () => {
    expect(
      parse(`repost_of=7&link=pick&ref=${PICK_ID}&game=${GAME_ID}`),
    ).toEqual({ link: { type: "pick", ref_id: PICK_ID }, gameId: GAME_ID });
  });

  it.each([
    ["no game", `link=pick&ref=${PICK_ID}`],
    ["an empty game", `link=pick&ref=${PICK_ID}&game=`],
    ["a zero game", `link=pick&ref=${PICK_ID}&game=0`],
    ["a negative game", `link=pick&ref=${PICK_ID}&game=-5`],
    ["a game that is not a number", `link=pick&ref=${PICK_ID}&game=x`],
    ["a game that is not an integer", `link=pick&ref=${PICK_ID}&game=1.5`],
    ["a game in exponent form", `link=pick&ref=${PICK_ID}&game=1e3`],
    ["a game with a sign", `link=pick&ref=${PICK_ID}&game=%2B${GAME_ID}`],
    ["a game given twice", `link=pick&ref=${PICK_ID}&game=1&game=2`],
    ["no ref", `link=pick&game=${GAME_ID}`],
    ["a zero ref", `link=pick&ref=0&game=${GAME_ID}`],
    ["a ref that is not a number", `link=pick&ref=abc&game=${GAME_ID}`],
    ["a ref with a sign", `link=pick&ref=%2B${PICK_ID}&game=${GAME_ID}`],
    ["a ref given twice", `link=pick&ref=1&ref=2&game=${GAME_ID}`],
    ["a scope", `link=pick&ref=${PICK_ID}&game=${GAME_ID}&scope=regular`],
    ["an empty scope", `link=pick&ref=${PICK_ID}&game=${GAME_ID}&scope=`],
    ["a type not in lower case", `link=Pick&ref=${PICK_ID}&game=${GAME_ID}`],
    ["the link given twice", `link=pick&link=pick&ref=1&game=${GAME_ID}`],
  ])("refuses %s", (_name, query) => {
    expect(parse(query)).toBeNull();
  });

  it("still refuses a game result with a game (the other forms are unchanged)", () => {
    expect(parse("link=game_final&ref=501&game=501")).toBeNull();
  });
});

// ------------------------------------------------------- the pure words

describe("a bare pick's words and key", () => {
  it("describeBareLink names it Your pick", () => {
    expect(describeBareLink(PICK)).toBe("Your pick");
  });

  it("dataLinkKey keys it apart from a game result with the same id", () => {
    expect(dataLinkKey(PICK)).not.toBe(
      dataLinkKey({ type: "game_final", ref_id: PICK_ID }),
    );
    expect(dataLinkKey(PICK)).toBe(
      dataLinkKey({ type: "pick", ref_id: PICK_ID }),
    );
  });
});

// ------------------------------------------------ the address check

describe("checkAddressLink for a pick", () => {
  it("reads the game and the teams, and words the summary", async () => {
    const { game, teams } = pickReads();

    await expect(checkAddressLink(PICK, GAME_ID)).resolves.toEqual({
      ok: true,
      summary: SUMMARY,
    });
    expect(game.requests.map((request) => request.nbaGameId)).toEqual([
      GAME_ID,
    ]);
    expect(teams).toHaveLength(1);
  });

  it("accepts a settled pick that won, and words it the same way", async () => {
    pickReads({ [WON_BOS_AT_MIA.nba_game_id]: pickGameOf(WON_BOS_AT_MIA) });

    await expect(
      checkAddressLink(
        { type: "pick", ref_id: WON_BOS_AT_MIA.id },
        WON_BOS_AT_MIA.nba_game_id,
      ),
    ).resolves.toEqual({ ok: true, summary: SUMMARY });
  });

  it("refuses a game whose pick is another pick", async () => {
    pickReads();

    await expect(
      checkAddressLink({ type: "pick", ref_id: PICK_ID + 1 }, GAME_ID),
    ).resolves.toEqual({ ok: false, note: NOT_FOUND });
  });

  it("refuses a game with no pick of the viewer's", async () => {
    pickReads({ [GAME_ID]: pickGameOf(OPEN_BOS_AT_MIA, { my_pick: null }) });

    await expect(checkAddressLink(PICK, GAME_ID)).resolves.toEqual({
      ok: false,
      note: NOT_FOUND,
    });
  });

  it("refuses a game the read does not know (404)", async () => {
    pickReads({});

    await expect(checkAddressLink(PICK, GAME_ID)).resolves.toEqual({
      ok: false,
      note: NOT_FOUND,
    });
  });

  it("refuses a pick that was not counted", async () => {
    pickReads({ [VOID_PHX_AT_NYK.nba_game_id]: pickGameOf(VOID_PHX_AT_NYK) });

    await expect(
      checkAddressLink(
        { type: "pick", ref_id: VOID_PHX_AT_NYK.id },
        VOID_PHX_AT_NYK.nba_game_id,
      ),
    ).resolves.toEqual({ ok: false, note: NOT_COUNTED });
  });

  it("refuses a pick with no game to find it in, reading nothing", async () => {
    const { game, teams } = pickReads();

    await expect(checkAddressLink(PICK, null)).resolves.toEqual({
      ok: false,
      note: NOT_FOUND,
    });
    expect(game.requests).toEqual([]);
    expect(teams).toEqual([]);
  });
});

// -------------------------------------------------------------- the page

let bodies: CreatePostRequest[] = [];

afterEach(() => {
  bodies = [];
});

function renderAt(
  query: string,
  post: Parameters<typeof createPost>[0] = {},
  games?: Record<number, PredictionGameOut>,
) {
  const reads = pickReads(games);
  server.use(createPost({ ...post, onRequest: (body) => bodies.push(body) }));
  renderWithAuth(<ComposePage />, { route: `/compose${query}` });
  return { user: userEvent.setup(), reads };
}

function textBox(): HTMLElement {
  return screen.getByRole("textbox", { name: /post/i });
}

async function post(user: ReturnType<typeof userEvent.setup>) {
  await user.type(textBox(), "Called it");
  await user.click(screen.getByRole("button", { name: /^post$/i }));
  await waitFor(() => expect(bodies).toHaveLength(1));
  return bodies[0];
}

function attachedPick(): Promise<HTMLElement> {
  return screen.findByRole("region", { name: "Attached pick" });
}

describe("a pre-filled pick on the page", () => {
  it("is summarised in a region named Attached pick", async () => {
    renderAt(ADDRESS);

    const region = await attachedPick();
    await waitFor(() => expect(textOf(region)).toContain(SUMMARY));
    expect(within(region).getByText(SUMMARY)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Attached stats" })).toBeNull();
  });

  it("is removed by a button named Remove attached pick", async () => {
    const { user } = renderAt(ADDRESS);

    const region = await attachedPick();
    expect(
      within(region).queryByRole("button", { name: "Remove attached stats" }),
    ).toBeNull();
    await user.click(
      within(region).getByRole("button", { name: "Remove attached pick" }),
    );

    await waitFor(() =>
      expect(
        screen.queryByRole("region", { name: "Attached pick" }),
      ).toBeNull(),
    );
    expect(Object.keys(await post(user))).not.toContain("data_link");
  });

  it("is sent as { type: pick, ref_id } with only its own keys", async () => {
    const { user } = renderAt(ADDRESS);
    await attachedPick();

    const body = await post(user);

    expect(body.data_link).toEqual({ type: "pick", ref_id: PICK_ID });
    expect(Object.keys(body.data_link ?? {}).sort()).toEqual([
      "ref_id",
      "type",
    ]);
  });

  it("opens with the not-found note and nothing attached for another pick's id", async () => {
    const { user } = renderAt(`?link=pick&ref=${PICK_ID + 1}&game=${GAME_ID}`);

    expect(await screen.findByText(NOT_FOUND)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Attached pick" })).toBeNull();
    expect(Object.keys(await post(user))).not.toContain("data_link");
  });

  it("opens with the not-counted note and nothing attached for a void pick", async () => {
    const { user } = renderAt(
      `?link=pick&ref=${VOID_PHX_AT_NYK.id}&game=${VOID_PHX_AT_NYK.nba_game_id}`,
      {},
      { [VOID_PHX_AT_NYK.nba_game_id]: pickGameOf(VOID_PHX_AT_NYK) },
    );

    expect(await screen.findByText(NOT_COUNTED)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Attached pick" })).toBeNull();
    expect(Object.keys(await post(user))).not.toContain("data_link");
  });
});

describe("stats keep their own names", () => {
  it("a game result is Attached stats, removed by Remove attached stats", async () => {
    server.use(...attachServer().handlers);
    renderWithAuth(<ComposePage />, {
      route: "/compose?link=game_final&ref=501",
    });

    const region = await screen.findByRole("region", {
      name: "Attached stats",
    });
    expect(
      within(region).getByRole("button", { name: "Remove attached stats" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Attached pick" })).toBeNull();
  });
});

// ------------------------------------------------------- the refusals

const PICK_REFUSALS: [string, string][] = [
  [
    "link_target_not_found",
    "We could not post that: the pick you attached no longer exists. Your draft is still here — remove it or attach something else.",
  ],
  [
    "pick_not_yours",
    "We could not post that: only your own picks can be shared. Your draft is still here — remove the pick and try again.",
  ],
  [
    "pick_void",
    "We could not post that: the pick you attached was not counted, so it can’t be shared. Your draft is still here — remove it and try again.",
  ],
];

describe("a refused pick keeps the draft and says why", () => {
  it.each(PICK_REFUSALS)("%s", async (detail, message) => {
    const { user } = renderAt(ADDRESS, { status: 422, detail });
    await attachedPick();

    await post(user);

    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(textBox()).toHaveValue("Called it");
    expect(
      screen.getByRole("region", { name: "Attached pick" }),
    ).toBeInTheDocument();
  });

  it("gives each of the three codes a different message", () => {
    expect(new Set(PICK_REFUSALS.map(([, message]) => message)).size).toBe(3);
  });

  it("keeps the stats' message for link_target_not_found when stats are attached", async () => {
    server.use(
      ...attachServer().handlers,
      createPost({
        status: 422,
        detail: "link_target_not_found",
        onRequest: (body) => bodies.push(body),
      }),
    );
    renderWithAuth(<ComposePage />, {
      route: "/compose?link=game_final&ref=501",
    });
    const user = userEvent.setup();
    await screen.findByRole("region", { name: "Attached stats" });

    await post(user);

    expect(
      await screen.findByText(
        "We could not post that: the stats you attached no longer exist. Your draft is still here — remove them or attach something else.",
      ),
    ).toBeInTheDocument();
  });
});

import { HttpResponse, http, type RequestHandler } from "msw";

import type { components } from "../api/schema";
import { testProfile } from "./auth";
import type { GetResponseBody } from "./server";

/**
 * FRONTEND-066: the Rankings page's network kit. Fixtures for
 * `GET /predictions/leaderboards` (`wiki/CodeContext/Modules/0x09-predictions.md`
 * "Boards"), typed by the generated schema, and a stub that records every
 * request's query before answering.
 *
 * The numbers are not round and differ board to board, so a page that
 * hard-codes a minimum (ADR 0040 item 1 fixes 15, 50 and 10; these fixtures
 * answer 17, 53 and 11), reads `points` on Beat the model, or rounds an
 * accuracy the wrong way, fails against them. Ranks are competition ranks
 * (1, 2, 2, 4), so every board but the empty ones has a shared rank.
 *
 * The viewer is the `member` visitor of `./app-route` (`testProfile()`:
 * id 7, "raptorsfan"). The stub answers `me: null` to a request without an
 * `Authorization` header, as the route does for a guest.
 */

export type PredictionBoardOut = GetResponseBody<"/predictions/leaderboards">;
export type PredictionBoardEntryOut =
  components["schemas"]["PredictionBoardEntryOut"];
export type PredictionBoardMeOut =
  components["schemas"]["PredictionBoardMeOut"];
export type PredictionBoardUserOut =
  components["schemas"]["PredictionBoardUserOut"];
export type PredictionModelRowOut =
  components["schemas"]["PredictionModelRowOut"];

/** The signed-in viewer (`testProfile()`). */
export const VIEWER_ID = testProfile().id;
export const VIEWER_NAME = testProfile().username;

/** A board's user: no avatar, no picture. */
export function boardUser(
  id: number,
  username: string,
): PredictionBoardUserOut {
  return {
    id,
    username,
    avatar_inner_color: null,
    avatar_outer_color: null,
    profile_picture_key: null,
  };
}

export const VIEWER = boardUser(VIEWER_ID, VIEWER_NAME);

export function testEntry(
  rank: number,
  user: PredictionBoardUserOut,
  figures: Pick<
    PredictionBoardEntryOut,
    "points" | "won" | "lost" | "accuracy"
  >,
): PredictionBoardEntryOut {
  return { rank, user, ...figures };
}

/** The viewer's own row: ranked unless overridden, nothing to qualify. */
export function testMe(
  overrides: Partial<PredictionBoardMeOut> = {},
): PredictionBoardMeOut {
  return {
    rank: 4,
    user: VIEWER,
    points: 163,
    won: 30,
    lost: 23,
    accuracy: 0.566,
    picks_to_qualify: 0,
    needs_verified_email: false,
    ...overrides,
  };
}

/** Our prediction as a row: 175 points, between the shared 2nd and the 4th. */
export function testModelRow(
  overrides: Partial<PredictionModelRowOut> = {},
): PredictionModelRowOut {
  return {
    model_key: "elo-mov-v1",
    name: "Fanwire Elo",
    points: 175,
    won: 34,
    lost: 19,
    accuracy: 0.6415,
    ...overrides,
  };
}

/** An opaque cursor, as the route writes one (URL-safe base64, unpadded). */
export const NEXT_CURSOR = "WzE1MSwwLjU2NjAsImZhc3RfYnJlYWsiLDY4XQ-_q";

// --- Points, November 2026, Global --------------------------------------------

/**
 * Five rows, ranks 1, 2, 2, 4, 5; the viewer 4th. Accuracies 0.6441 (64%),
 * 0.6346 (63%), 0.5686 (57%), 0.566 (57%), 0.5094 (51%). Minimum 17.
 */
export const POINTS_MONTH_ENTRIES: PredictionBoardEntryOut[] = [
  testEntry(1, boardUser(31, "courtvision"), {
    points: 214,
    won: 38,
    lost: 21,
    accuracy: 0.6441,
  }),
  testEntry(2, boardUser(44, "benchmob"), {
    points: 187,
    won: 33,
    lost: 19,
    accuracy: 0.6346,
  }),
  testEntry(2, boardUser(52, "zonepress"), {
    points: 187,
    won: 29,
    lost: 22,
    accuracy: 0.5686,
  }),
  testEntry(4, VIEWER, { points: 163, won: 30, lost: 23, accuracy: 0.566 }),
  testEntry(5, boardUser(68, "fastbreak"), {
    points: 151,
    won: 27,
    lost: 26,
    accuracy: 0.5094,
  }),
];

export const POINTS_MONTH_GLOBAL: PredictionBoardOut = {
  entries: POINTS_MONTH_ENTRIES,
  me: testMe(),
  minimum: 17,
  model_row: null,
  next_before_rank: null,
};

/** The same board with a next page (`NEXT_CURSOR`). */
export const POINTS_MONTH_PAGE_1: PredictionBoardOut = {
  ...POINTS_MONTH_GLOBAL,
  next_before_rank: NEXT_CURSOR,
};

/**
 * Its second page: a 5th that shares the first page's last rank (so
 * "fastbreak" becomes "T-5" once it loads), then a 7th. The last page.
 */
export const POINTS_MONTH_PAGE_2: PredictionBoardOut = {
  ...POINTS_MONTH_GLOBAL,
  entries: [
    testEntry(5, boardUser(75, "pickandroll"), {
      points: 151,
      won: 26,
      lost: 27,
      accuracy: 0.4906,
    }),
    testEntry(7, boardUser(81, "outletpass"), {
      points: 140,
      won: 25,
      lost: 28,
      accuracy: 0.4717,
    }),
  ],
  next_before_rank: null,
};

// --- Points, 2026-27 season, Global -------------------------------------------

export const POINTS_SEASON_GLOBAL: PredictionBoardOut = {
  entries: [
    testEntry(1, boardUser(44, "benchmob"), {
      points: 412,
      won: 71,
      lost: 40,
      accuracy: 0.6396,
    }),
    testEntry(2, boardUser(31, "courtvision"), {
      points: 398,
      won: 69,
      lost: 43,
      accuracy: 0.6161,
    }),
  ],
  me: testMe({
    rank: null,
    points: 163,
    won: 30,
    lost: 23,
    picks_to_qualify: 23,
  }),
  minimum: 53,
  model_row: null,
  next_before_rank: null,
};

// --- Beat the model, 2026-27 season, Global -----------------------------------

/**
 * Ranked by net wins: +3 (9–6) and +3 (8–5) sharing 1st, 0 (5–5), −2 (7–9). `points`
 * holds numbers that are never the net, so a page that shows `points` here
 * fails. A model row is present and must never show. Minimum 11.
 */
export const BEAT_MODEL_GLOBAL: PredictionBoardOut = {
  entries: [
    testEntry(1, boardUser(52, "zonepress"), {
      points: 91,
      won: 9,
      lost: 6,
      accuracy: 0.6,
    }),
    testEntry(1, boardUser(31, "courtvision"), {
      points: 83,
      won: 8,
      lost: 5,
      accuracy: 0.6154,
    }),
    testEntry(3, boardUser(44, "benchmob"), {
      points: 59,
      won: 5,
      lost: 5,
      accuracy: 0.5,
    }),
    testEntry(4, boardUser(68, "fastbreak"), {
      points: 77,
      won: 7,
      lost: 9,
      accuracy: 0.4375,
    }),
  ],
  me: testMe({
    rank: null,
    points: 46,
    won: 4,
    lost: 2,
    accuracy: 0.6667,
    picks_to_qualify: 5,
  }),
  minimum: 11,
  model_row: testModelRow({ points: 88 }),
  next_before_rank: null,
};

// --- Points, November 2026, Following -----------------------------------------

/**
 * The viewer and two people they follow, one with no settled pick (0–0, no
 * accuracy). No minimum: `minimum` is 0.
 */
export const POINTS_MONTH_FOLLOWING: PredictionBoardOut = {
  entries: [
    testEntry(1, boardUser(44, "benchmob"), {
      points: 187,
      won: 33,
      lost: 19,
      accuracy: 0.6346,
    }),
    testEntry(2, VIEWER, { points: 163, won: 30, lost: 23, accuracy: 0.566 }),
    testEntry(3, boardUser(90, "newfan"), {
      points: 0,
      won: 0,
      lost: 0,
      accuracy: null,
    }),
  ],
  me: testMe({ rank: 2 }),
  minimum: 0,
  model_row: null,
  next_before_rank: null,
};

// --- Empty boards -------------------------------------------------------------

export const EMPTY_GLOBAL: PredictionBoardOut = {
  entries: [],
  me: null,
  minimum: 17,
  model_row: null,
  next_before_rank: null,
};

export const EMPTY_FOLLOWING: PredictionBoardOut = {
  entries: [],
  me: testMe({ rank: null, points: 0, won: 0, lost: 0, accuracy: null }),
  minimum: 0,
  model_row: null,
  next_before_rank: null,
};

// --- Empty Points boards with our prediction (FRONTEND-076) -----------------

/**
 * Our prediction on a board nobody has qualified for yet: 12 points, 8–4.
 * The page reads it as one sentence under the empty state, never as a row.
 */
export const EMPTY_BOARD_MODEL_ROW: PredictionModelRowOut = testModelRow({
  points: 12,
  won: 8,
  lost: 4,
  accuracy: 0.6667,
});

/** No entries, no viewer, our prediction's figures. */
export const EMPTY_GLOBAL_WITH_MODEL: PredictionBoardOut = {
  ...EMPTY_GLOBAL,
  model_row: EMPTY_BOARD_MODEL_ROW,
};

/** The same on Following, for a member the board answers no `me` row. */
export const EMPTY_FOLLOWING_WITH_MODEL: PredictionBoardOut = {
  ...EMPTY_FOLLOWING,
  me: null,
  model_row: EMPTY_BOARD_MODEL_ROW,
};

/**
 * A signed-in viewer who has not qualified (9 points, 3–2, 60%, 12 more
 * picks), no entries, and our prediction's figures.
 */
export const EMPTY_GLOBAL_WITH_ME_AND_MODEL: PredictionBoardOut = {
  ...EMPTY_GLOBAL_WITH_MODEL,
  me: testMe({
    rank: null,
    points: 9,
    won: 3,
    lost: 2,
    accuracy: 0.6,
    picks_to_qualify: 12,
  }),
};

/** `EMPTY_FOLLOWING` (the viewer's 0–0 row) with our prediction's figures. */
export const EMPTY_FOLLOWING_WITH_ME_AND_MODEL: PredictionBoardOut = {
  ...EMPTY_FOLLOWING,
  model_row: EMPTY_BOARD_MODEL_ROW,
};

/** Beat the model with no entries: its model row must never show. */
export const EMPTY_BEAT_MODEL_WITH_MODEL: PredictionBoardOut = {
  entries: [],
  me: null,
  minimum: 11,
  model_row: EMPTY_BOARD_MODEL_ROW,
  next_before_rank: null,
};

/**
 * The fixture for a request: Beat the model, a following board, a season
 * board, or (otherwise) the November global board.
 */
export function standardBoard(query: URLSearchParams): PredictionBoardOut {
  if (query.get("board") === "beat_model") return BEAT_MODEL_GLOBAL;
  if (query.get("scope") === "following") return POINTS_MONTH_FOLLOWING;
  if (query.get("period") === "season") return POINTS_SEASON_GLOBAL;
  return POINTS_MONTH_GLOBAL;
}

// --- The stub -----------------------------------------------------------------

/** One leaderboards request, recorded before it was answered. */
export interface LeaderboardRequest {
  query: URLSearchParams;
  /** The `Authorization` header, or null for a guest. */
  authorization: string | null;
}

/** A refusal an answer function may give instead of a board. */
export interface Refusal {
  status: number;
  detail: unknown;
}

export type LeaderboardAnswer =
  | PredictionBoardOut
  | ((request: LeaderboardRequest) => PredictionBoardOut | Refusal);

export interface LeaderboardStub {
  handler: RequestHandler;
  /** Every leaderboards request, in order (and no other route's). */
  readonly requests: LeaderboardRequest[];
  /** Each request's query as a plain object. */
  queries(): Record<string, string>[];
  /**
   * Answer everything from here on with `status` and `{"detail": detail}`:
   * 404 "Not Found" (the flag off), 422 `bad_cursor`, 500 and so on.
   */
  refuse(status: number, detail?: unknown): void;
  /** Answer from `answer` again. */
  recover(): void;
  /**
   * Hold every request from here on, recorded but unanswered, until the
   * returned function is called.
   */
  hold(): () => void;
}

/** `bad_cursor`, the route's 422 for a cursor that does not decode. */
export const BAD_CURSOR: Refusal = { status: 422, detail: "bad_cursor" };

const DEFAULT_DETAIL: Record<number, string> = {
  404: "Not Found",
  422: "bad_cursor",
};

function isRefusal(value: PredictionBoardOut | Refusal): value is Refusal {
  return "status" in value;
}

/**
 * `GET /predictions/leaderboards`: `answer` (a board, or a function of the
 * request), by default `standardBoard`; `me` is null for a guest.
 */
export function leaderboardIs(
  answer: LeaderboardAnswer = ({ query }) => standardBoard(query),
): LeaderboardStub {
  const requests: LeaderboardRequest[] = [];
  let refusal: Refusal | null = null;
  let gate: Promise<void> | null = null;
  return {
    handler: http.get("*/predictions/leaderboards", async ({ request }) => {
      const seen: LeaderboardRequest = {
        query: new URL(request.url).searchParams,
        authorization: request.headers.get("authorization"),
      };
      requests.push(seen);
      const held = gate;
      if (held !== null) await held;
      if (refusal !== null)
        return HttpResponse.json(
          { detail: refusal.detail },
          { status: refusal.status },
        );
      const answered = typeof answer === "function" ? answer(seen) : answer;
      if (isRefusal(answered))
        return HttpResponse.json(
          { detail: answered.detail },
          { status: answered.status },
        );
      const board =
        seen.authorization === null ? { ...answered, me: null } : answered;
      return HttpResponse.json<PredictionBoardOut>(board);
    }),
    requests,
    queries: () =>
      requests.map((request) => Object.fromEntries(request.query.entries())),
    refuse(status: number, detail?: unknown): void {
      refusal = {
        status,
        detail: detail ?? DEFAULT_DETAIL[status] ?? "Internal Server Error",
      };
    },
    recover(): void {
      refusal = null;
    },
    hold(): () => void {
      let open: () => void = () => {};
      gate = new Promise<void>((resolve) => {
        open = resolve;
      });
      return () => {
        gate = null;
        open();
      };
    },
  };
}

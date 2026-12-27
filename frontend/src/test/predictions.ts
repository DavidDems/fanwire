import type { QueryClient } from "@tanstack/react-query";
import { act, screen, waitFor, within } from "@testing-library/react";
import { expect } from "vitest";
import { HttpResponse, http, type RequestHandler } from "msw";

import type { components } from "../api/schema";
import {
  CELTICS_REF,
  KNICKS_REF,
  NOV_7_EVENING,
  NOV_7_FINAL,
  NOV_7_TIME_TBD,
  NOV_9_LATE,
  RAPTORS,
  SCHEDULE_SEASON,
  SCHEDULE_TODAY,
  SUNS,
} from "./schedule";

/**
 * FRONTEND-061: the predictions network kit. Fixtures for every state a
 * predictions read can answer, and msw stubs for the three reads and the two
 * pick writes ([[0x09-predictions]] Routes), typed against the generated
 * schema, so a fixture that drifts from the route is a typecheck failure.
 *
 * The fixtures are keyed on the schedule kit's games (`./schedule`), so a
 * later unit can render a schedule card and its forecast together:
 *
 * - `NOV_7_EVENING` (22600152, Raptors at Celtics, 7:30 PM): open.
 * - `NOV_7_TIME_TBD` (22600150, Knicks at Suns, time TBD): locked, its lock at
 *   00:00 Eastern on its day.
 * - `NOV_7_FINAL` (22600151, Celtics 99 at Knicks 101): settled.
 * - `NOV_9_LATE` (22600170, Suns at Knicks, 10:00 PM): open, no forecast.
 * - The game page's `testGameDetail()` (22300417, Suns at Raptors,
 *   15 January 2024): settled.
 * - One game off the schedule kit, 22600012 (Raptors at Knicks,
 *   24 October 2026), because none of the kit's games falls in daylight time:
 *   the void-state game, its lock in EDT.
 *
 * At `SCHEDULE_NOON` (noon Eastern, 7 November) those states are the true
 * ones: the evening game has not started, the TBD game locked at midnight.
 *
 * `lock_at` is UTC, as the route sends it: EST (UTC-5) after 1 November
 * 2026 and in January, EDT (UTC-4) in October. The probabilities are not
 * round, and `points_if_correct` is `SCORING_RULE` of them (0x09 "Scoring"),
 * so the two sides differ (10 and 16 on the TBD game). A later unit that
 * hard-codes a number, or reads the local zone, fails against these.
 *
 * `my_pick` is never status `void` (0x09 "Reads": the caller's non-void
 * pick); the void-state game's pick is still `open`.
 */

export type PredictionGameOut = components["schemas"]["PredictionGameOut"];
export type PredictionGamesOut = components["schemas"]["PredictionGamesOut"];
export type PickOut = components["schemas"]["PickOut"];
export type PickIn = components["schemas"]["PickIn"];
export type OurPredictionOut = components["schemas"]["OurPredictionOut"];
export type CommunitySplitOut = components["schemas"]["CommunitySplitOut"];
export type PredictionModelOut = components["schemas"]["PredictionModelOut"];
export type CalibrationBinOut = components["schemas"]["CalibrationBinOut"];

/** The day the predictions day read is asked for in the default stub. */
export const PREDICTIONS_DAY = SCHEDULE_TODAY;
export const PREDICTIONS_SEASON = SCHEDULE_SEASON;

/** The void-state game's id, off the schedule kit (see the header). */
export const OCT_24_VOID_GAME_ID = 22600012;
/** The game page's game (`testGameDetail()`, `./games`). */
export const GAME_PAGE_GAME_ID = 22300417;

/** 7:30 PM EST on 7 November 2026. */
export const NOV_7_EVENING_LOCK = "2026-11-08T00:30:00Z";
/** 00:00 EST on 7 November 2026: a time-TBD game locks at midnight Eastern. */
export const NOV_7_TIME_TBD_LOCK = "2026-11-07T05:00:00Z";
/** 1:00 PM EST on 7 November 2026. */
export const NOV_7_FINAL_LOCK = "2026-11-07T18:00:00Z";
/** 10:00 PM EST on 9 November 2026. */
export const NOV_9_LATE_LOCK = "2026-11-10T03:00:00Z";
/** 7:30 PM EDT on 24 October 2026 (daylight time, UTC-4). */
export const OCT_24_VOID_LOCK = "2026-10-24T23:30:00Z";
/** 10:30 PM EST on 15 January 2024. */
export const GAME_PAGE_LOCK = "2024-01-16T03:30:00Z";

export const MODEL_KEY = "elo-mov-v1";

export function testOurPrediction(
  overrides: Partial<OurPredictionOut> & { home_win_prob: number },
): OurPredictionOut {
  return {
    model_key: MODEL_KEY,
    expected_margin: 3.7,
    computed_at: "2026-11-06T11:00:00Z",
    ...overrides,
  };
}

/** A pick: `open` unless overridden, never settled, made the day before. */
export function testPick(
  overrides: Partial<PickOut> &
    Pick<PickOut, "nba_game_id" | "side" | "picked_team_id">,
): PickOut {
  return {
    id: 7001,
    season: PREDICTIONS_SEASON,
    game_date: PREDICTIONS_DAY,
    status: "open",
    model_prob: null,
    points_if_correct: 10,
    settled_at: null,
    created_at: "2026-11-06T15:12:00Z",
    updated_at: "2026-11-06T15:12:00Z",
    ...overrides,
  };
}

/** A game of `GET /predictions/games`: no pick, no community unless overridden. */
export function testPredictionGame(
  overrides: Partial<PredictionGameOut> &
    Pick<PredictionGameOut, "nba_game_id" | "lock_at" | "state">,
): PredictionGameOut {
  return {
    season: PREDICTIONS_SEASON,
    our_prediction: null,
    points_if_correct: { home: 10, away: 10 },
    my_pick: null,
    community: null,
    ...overrides,
  };
}

// --- Raptors at Celtics, 7:30 PM, 7 November: open ---------------------------

/**
 * Celtics (home) at 0.6449: home 10, away (0.3551) 13. Shown as "BOS 64 %":
 * 0.6449 rounds to 64 (half up from basis points), where 0.645 would be 65.
 */
const EVENING_FORECAST = testOurPrediction({
  home_win_prob: 0.6449,
  expected_margin: 4.2,
});

/** Open, no pick. */
export const PREDICTION_OPEN_NO_PICK = testPredictionGame({
  nba_game_id: NOV_7_EVENING.nba_game_id,
  lock_at: NOV_7_EVENING_LOCK,
  state: "open",
  our_prediction: EVENING_FORECAST,
  points_if_correct: { home: 10, away: 13 },
});

/** Open, the viewer picked the home side (Celtics). */
export const PREDICTION_OPEN_HOME_PICK = testPredictionGame({
  ...PREDICTION_OPEN_NO_PICK,
  my_pick: testPick({
    id: 7002,
    nba_game_id: NOV_7_EVENING.nba_game_id,
    side: "home",
    picked_team_id: CELTICS_REF.id,
    model_prob: 0.6449,
    points_if_correct: 10,
  }),
});

// --- Knicks at Suns, time TBD, 7 November: locked at 00:00 Eastern ----------

/** Suns (home) at 0.2049: home 16, away (0.7951) 10. */
const TIME_TBD_FORECAST = testOurPrediction({
  home_win_prob: 0.2049,
  expected_margin: -7.9,
});

/** Locked, the viewer made no pick, and nobody else did either. */
export const PREDICTION_LOCKED_NO_PICK = testPredictionGame({
  nba_game_id: NOV_7_TIME_TBD.nba_game_id,
  lock_at: NOV_7_TIME_TBD_LOCK,
  state: "locked",
  our_prediction: TIME_TBD_FORECAST,
  points_if_correct: { home: 16, away: 10 },
});

/** Locked, the viewer picked the home side (Suns, the upset: 16 points), and is the one pick. */
export const PREDICTION_LOCKED_WITH_PICK = testPredictionGame({
  ...PREDICTION_LOCKED_NO_PICK,
  my_pick: testPick({
    id: 7003,
    nba_game_id: NOV_7_TIME_TBD.nba_game_id,
    side: "home",
    picked_team_id: SUNS.id,
    model_prob: 0.2049,
    points_if_correct: 16,
  }),
  community: { home_share: 1, away_share: 0, picks: 1 },
});

/** Locked, no pick of the viewer's, the community split shown. */
export const PREDICTION_LOCKED_WITH_COMMUNITY = testPredictionGame({
  ...PREDICTION_LOCKED_NO_PICK,
  community: { home_share: 0.6449, away_share: 0.3551, picks: 31 },
});

// --- Celtics 99 at Knicks 101, 1:00 PM, 7 November: settled -----------------

/** Knicks (home) at 0.5512: home 10, away (0.4488) 11. */
const FINAL_FORECAST = testOurPrediction({
  home_win_prob: 0.5512,
  expected_margin: 1.6,
});
const FINAL_COMMUNITY: CommunitySplitOut = {
  home_share: 0.5833,
  away_share: 0.4167,
  picks: 12,
};

function settledFinal(myPick: PickOut | null): PredictionGameOut {
  return testPredictionGame({
    nba_game_id: NOV_7_FINAL.nba_game_id,
    lock_at: NOV_7_FINAL_LOCK,
    state: "settled",
    our_prediction: FINAL_FORECAST,
    points_if_correct: { home: 10, away: 11 },
    my_pick: myPick,
    community: FINAL_COMMUNITY,
  });
}

/** Settled, the viewer picked the Knicks, who won: 10 points. */
export const PREDICTION_SETTLED_WON = settledFinal(
  testPick({
    id: 7004,
    nba_game_id: NOV_7_FINAL.nba_game_id,
    side: "home",
    picked_team_id: KNICKS_REF.id,
    model_prob: 0.5512,
    points_if_correct: 10,
    status: "won",
    settled_at: "2026-11-07T21:05:00Z",
  }),
);

/** Settled, the viewer picked the Celtics, who lost. */
export const PREDICTION_SETTLED_LOST = settledFinal(
  testPick({
    id: 7005,
    nba_game_id: NOV_7_FINAL.nba_game_id,
    side: "away",
    picked_team_id: CELTICS_REF.id,
    model_prob: 0.4488,
    points_if_correct: 11,
    status: "lost",
    settled_at: "2026-11-07T21:05:00Z",
  }),
);

/** Settled game, but settlement has not reached the viewer's pick yet: still open. */
export const PREDICTION_SETTLED_PICK_OPEN = settledFinal(
  testPick({
    id: 7006,
    nba_game_id: NOV_7_FINAL.nba_game_id,
    side: "home",
    picked_team_id: KNICKS_REF.id,
    model_prob: 0.5512,
    points_if_correct: 10,
  }),
);

// --- Raptors at Knicks, 24 October 2026, EDT: void state ----------------------

/**
 * Never played, 96 hours past its lock: the game is `void`, and the viewer's
 * pick on it is still `open` until settlement voids it (and a void pick is
 * never `my_pick`). Knicks (home) at 0.4381: home 11, away (0.5619) 10.
 */
export const PREDICTION_VOID_PICK_OPEN = testPredictionGame({
  nba_game_id: OCT_24_VOID_GAME_ID,
  lock_at: OCT_24_VOID_LOCK,
  state: "void",
  our_prediction: testOurPrediction({
    home_win_prob: 0.4381,
    expected_margin: -1.1,
    computed_at: "2026-10-23T11:00:00Z",
  }),
  points_if_correct: { home: 11, away: 10 },
  my_pick: testPick({
    id: 7007,
    nba_game_id: OCT_24_VOID_GAME_ID,
    game_date: "2026-10-24",
    side: "away",
    picked_team_id: RAPTORS.id,
    model_prob: 0.5619,
    points_if_correct: 10,
    created_at: "2026-10-23T18:40:00Z",
    updated_at: "2026-10-23T18:40:00Z",
  }),
  community: { home_share: 0.4286, away_share: 0.5714, picks: 7 },
});

// --- Suns at Knicks, 10:00 PM, 9 November: open, no forecast ----------------

/** No prediction from the model: `our_prediction` null, 10 points either side. */
export const PREDICTION_NO_FORECAST = testPredictionGame({
  nba_game_id: NOV_9_LATE.nba_game_id,
  lock_at: NOV_9_LATE_LOCK,
  state: "open",
});

// --- The game page's game, 15 January 2024: settled ---------------------------

/**
 * Raptors (home) at 0.3551, so the Suns (away, 0.6449) are the favourite:
 * home 13, away 10. Shown as "We gave Phoenix Suns 64 %". No pick of the
 * viewer's.
 */
export const PREDICTION_GAME_PAGE = testPredictionGame({
  nba_game_id: GAME_PAGE_GAME_ID,
  season: "2023-24",
  lock_at: GAME_PAGE_LOCK,
  state: "settled",
  our_prediction: testOurPrediction({
    home_win_prob: 0.3551,
    expected_margin: -4.2,
    computed_at: "2024-01-15T11:00:00Z",
  }),
  points_if_correct: { home: 13, away: 10 },
  community: { home_share: 0.7059, away_share: 0.2941, picks: 17 },
});

/**
 * The 7 November day read, in the route's order (date, then `nba_game_id`).
 * The undecided-team game (22600153) is absent, as the route leaves it out.
 */
export const NOV_7_PREDICTIONS: PredictionGameOut[] = [
  PREDICTION_LOCKED_WITH_COMMUNITY,
  PREDICTION_SETTLED_WON,
  PREDICTION_OPEN_NO_PICK,
];

// --- The model record ---------------------------------------------------------

const CALIBRATION: CalibrationBinOut[] = [
  { low: 0.5, high: 0.6, n: 4211, mean_forecast: 0.5487, observed: 0.5523 },
  { low: 0.6, high: 0.7, n: 3106, mean_forecast: 0.6471, observed: 0.6398 },
  { low: 0.7, high: 0.8, n: 1874, mean_forecast: 0.7462, observed: 0.7551 },
];

/** A model record with both sections: the backtest and the live record. */
export const MODEL_RECORD: PredictionModelOut = {
  key: MODEL_KEY,
  name: "Fanwire Elo",
  description: "Elo with a margin-of-victory multiplier and home advantage.",
  mov_formula_verified: true,
  backtest: {
    first_season: "2015-16",
    last_season: "2025-26",
    games: 12_307,
    accuracy: 0.6612,
    brier: 0.2138,
    log_loss: 0.6187,
    calibration: CALIBRATION,
    ran_at: "2026-10-01T09:30:00Z",
  },
  live: {
    since: "2026-10-20",
    games: 214,
    won: 139,
    accuracy: 0.6495,
    brier: 0.2201,
    small_sample: false,
    calibration: CALIBRATION,
  },
  this_season: {
    season: "2026-27",
    games: 214,
    won: 139,
    accuracy: 0.6495,
    small_sample: false,
    calibration: CALIBRATION,
  },
};

/** What `PREDICTIONS-001`'s stub serves until `PREDICTIONS-010`: every field null. */
export const MODEL_RECORD_EMPTY: PredictionModelOut = {
  key: null,
  name: null,
  description: null,
  mov_formula_verified: null,
  backtest: null,
  live: null,
  this_season: null,
};

/** A live record of 99 games: one short of a full sample. */
export const MODEL_RECORD_LIVE_99: PredictionModelOut = {
  ...MODEL_RECORD,
  live: {
    since: "2026-10-20",
    games: 99,
    won: 64,
    accuracy: 0.6465,
    brier: 0.2234,
    small_sample: true,
    calibration: [],
  },
};

// --- FRONTEND-063: the record page's fixtures ----------------------------------

/**
 * The record FRONTEND-063 shows (`0x09c` "Sources and wording"), filled in: 21 seasons
 * (2005-06 to 2025-26), 25,937 games, the favourite winning 66 %; a 70–80 %
 * bin of 3,142 games at 74 % forecast, 73 % won; live since 5 November 2026
 * (Eastern), 40 of 61 (66 %), under 100 games. The backtest bins sum to its
 * games and the live bins to its games, and the live table has a bin of 0
 * games. A share of exactly half a percent (0.6450) pins the half-up rounding.
 */
export const MODEL_RECORD_FULL: PredictionModelOut = {
  key: MODEL_KEY,
  name: "Fanwire Elo",
  description: "Elo ratings updated after every game, with home advantage.",
  mov_formula_verified: true,
  backtest: {
    first_season: "2005-06",
    last_season: "2025-26",
    games: 25_937,
    accuracy: 0.6612,
    brier: 0.2131,
    log_loss: 0.6142,
    calibration: [
      { low: 0.5, high: 0.6, n: 9871, mean_forecast: 0.5493, observed: 0.5612 },
      { low: 0.6, high: 0.7, n: 8924, mean_forecast: 0.6488, observed: 0.645 },
      { low: 0.7, high: 0.8, n: 3142, mean_forecast: 0.7449, observed: 0.7306 },
      { low: 0.8, high: 0.9, n: 3512, mean_forecast: 0.8391, observed: 0.8402 },
      { low: 0.9, high: 1.0, n: 488, mean_forecast: 0.9187, observed: 0.9139 },
    ],
    ran_at: "2026-11-01T09:30:00Z",
  },
  live: {
    since: "2026-11-05T17:00:00Z",
    games: 61,
    won: 40,
    accuracy: 0.6557,
    brier: 0.2208,
    small_sample: true,
    calibration: [
      { low: 0.5, high: 0.6, n: 27, mean_forecast: 0.5521, observed: 0.5556 },
      { low: 0.6, high: 0.7, n: 21, mean_forecast: 0.6467, observed: 0.6667 },
      { low: 0.7, high: 0.8, n: 13, mean_forecast: 0.7392, observed: 0.7692 },
      { low: 0.8, high: 0.9, n: 0, mean_forecast: 0, observed: 0 },
    ],
  },
  this_season: {
    season: "2026-27",
    games: 61,
    won: 40,
    accuracy: 0.6557,
    small_sample: true,
    calibration: [
      { low: 0.5, high: 0.55, n: 12, mean_forecast: 0.5231, observed: 0.5 },
      { low: 0.55, high: 0.6, n: 15, mean_forecast: 0.5752, observed: 0.6 },
      { low: 0.6, high: 0.65, n: 10, mean_forecast: 0.6253, observed: 0.6 },
      { low: 0.65, high: 0.7, n: 11, mean_forecast: 0.6662, observed: 8 / 11 },
      { low: 0.7, high: 0.75, n: 13, mean_forecast: 0.7392, observed: 11 / 13 },
      { low: 0.75, high: 0.8, n: 0, mean_forecast: 0, observed: 0 },
      { low: 0.8, high: 0.85, n: 0, mean_forecast: 0, observed: 0 },
      { low: 0.85, high: 0.9, n: 0, mean_forecast: 0, observed: 0 },
      { low: 0.9, high: 1.0, n: 0, mean_forecast: 0, observed: 0 },
    ],
  },
};

/**
 * A second full record with every figure different from `MODEL_RECORD_FULL`:
 * a fractional `won` (80.5 of 128), a full sample, and a margin formula that
 * could not be confirmed (`mov_formula_verified` false).
 */
export const MODEL_RECORD_OTHER: PredictionModelOut = {
  key: "elo-mov-v2",
  name: "Fanwire Elo v2",
  description: "A second version, rated from the same results.",
  mov_formula_verified: false,
  backtest: {
    first_season: "2010-11",
    last_season: "2024-25",
    games: 17_204,
    accuracy: 0.6449,
    brier: 0.2177,
    log_loss: 0.6233,
    calibration: [
      { low: 0.5, high: 0.6, n: 7310, mean_forecast: 0.5512, observed: 0.5398 },
      { low: 0.6, high: 0.7, n: 6376, mean_forecast: 0.6531, observed: 0.6604 },
      { low: 0.7, high: 0.8, n: 3518, mean_forecast: 0.7286, observed: 0.7171 },
    ],
    ran_at: "2026-11-02T09:30:00Z",
  },
  live: {
    since: "2026-11-12T17:00:00Z",
    games: 128,
    won: 80.5,
    accuracy: 0.6289,
    brier: 0.2299,
    small_sample: false,
    calibration: [
      { low: 0.5, high: 0.6, n: 70, mean_forecast: 0.5534, observed: 0.5714 },
      { low: 0.6, high: 0.7, n: 58, mean_forecast: 0.6412, observed: 0.6897 },
    ],
  },
  this_season: {
    season: "2027-28",
    games: 128,
    won: 80.5,
    accuracy: 0.6289,
    small_sample: false,
    calibration: [
      {
        low: 0.5,
        high: 0.55,
        n: 70,
        mean_forecast: 0.5234,
        observed: 40.5 / 70,
      },
      { low: 0.9, high: 1.0, n: 58, mean_forecast: 0.9412, observed: 40 / 58 },
    ],
  },
};

// --- The stubs ----------------------------------------------------------------

/** One request a stub answered, recorded before answering. */
export interface PredictionsRequest {
  method: string;
  /** The URL's path, e.g. `/api/predictions/games/22600152`. */
  path: string;
  /** `{nba_game_id}`, for the game read and the two writes; otherwise null. */
  nbaGameId: number | null;
  query: URLSearchParams;
  /** The JSON body, or null when there is none. */
  body: unknown;
  headers: Headers;
  /** The `Authorization` header, or null when absent. */
  authorization: string | null;
}

export interface PredictionsStub {
  handler: RequestHandler;
  /** Every request answered, in order. */
  readonly requests: PredictionsRequest[];
  /**
   * Answer everything from here on with `status` and `{"detail": detail}`
   * (404, 409, 429, 500, or any other). The default detail is the route's:
   * 404 "Game not found", 409 `pick_locked`, 429 "pick rate limit exceeded",
   * otherwise "Internal Server Error".
   */
  refuse(status: number, detail?: unknown): void;
  /** Fail everything from here on at the network: no answer at all. */
  disconnect(): void;
  /** Answer from the fixtures again. */
  recover(): void;
  /**
   * Hold every request that arrives from here on, recorded but unanswered,
   * until the returned function is called (FRONTEND-064: a pending write).
   * A request arriving after the release is answered at once.
   */
  hold(): () => void;
}

const DEFAULT_DETAIL: Record<number, string> = {
  404: "Game not found",
  409: "pick_locked",
  429: "pick rate limit exceeded",
};

async function record(
  request: Request,
  nbaGameId: number | null,
): Promise<PredictionsRequest> {
  const url = new URL(request.url);
  const text = await request.clone().text();
  let body: unknown = null;
  if (text !== "") {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  return {
    method: request.method,
    path: url.pathname,
    nbaGameId,
    query: url.searchParams,
    body,
    headers: request.headers,
    authorization: request.headers.get("authorization"),
  };
}

type Answer = (request: PredictionsRequest) => Response;

/**
 * The shared recorder and refusal switch every stub below is built on, and
 * `./my-picks`'s (FRONTEND-067).
 */
export function predictionsStub(
  method: "get" | "put" | "delete",
  path: string,
  answer: Answer,
): PredictionsStub {
  const requests: PredictionsRequest[] = [];
  let refusal: { status: number; detail: unknown } | "network" | null = null;
  let gate: Promise<void> | null = null;
  return {
    handler: http[method](path, async ({ request, params }) => {
      const id =
        typeof params.nba_game_id === "string"
          ? Number(params.nba_game_id)
          : null;
      const seen = await record(request, id);
      requests.push(seen);
      const held = gate;
      if (held !== null) await held;
      if (refusal === "network") return HttpResponse.error();
      if (refusal !== null) {
        return HttpResponse.json(
          { detail: refusal.detail },
          { status: refusal.status },
        );
      }
      return answer(seen);
    }),
    requests,
    refuse(status: number, detail?: unknown): void {
      refusal = {
        status,
        detail: detail ?? DEFAULT_DETAIL[status] ?? "Internal Server Error",
      };
    },
    disconnect(): void {
      refusal = "network";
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

function gameNotFound(): Response {
  return HttpResponse.json({ detail: "Game not found" }, { status: 404 });
}

/** The days from `from` to `to`, both included. */
function daysBetween(from: string, to: string): string[] {
  const days: string[] = [];
  for (let at = Date.parse(from); at <= Date.parse(to); at += 86_400_000)
    days.push(new Date(at).toISOString().slice(0, 10));
  return days;
}

/**
 * `GET /predictions/games`: the games of the days from `date_from` to
 * `date_to` (a record by day, or a function of it), in day order; a day it has
 * none of adds no games.
 */
export function predictionDayStub(
  days:
    | Record<string, PredictionGameOut[]>
    | ((day: string) => PredictionGameOut[]) = {
    [PREDICTIONS_DAY]: NOV_7_PREDICTIONS,
  },
): PredictionsStub {
  const gamesOf =
    typeof days === "function" ? days : (day: string) => days[day] ?? [];
  return predictionsStub("get", "*/predictions/games", (request) =>
    HttpResponse.json<PredictionGamesOut>({
      games: daysBetween(
        request.query.get("date_from") ?? "",
        request.query.get("date_to") ?? "",
      ).flatMap(gamesOf),
    }),
  );
}

/** Each fixture game by id, for the game read's default. */
export const PREDICTION_GAMES_BY_ID: Record<number, PredictionGameOut> = {
  [PREDICTION_OPEN_NO_PICK.nba_game_id]: PREDICTION_OPEN_NO_PICK,
  [PREDICTION_LOCKED_WITH_COMMUNITY.nba_game_id]:
    PREDICTION_LOCKED_WITH_COMMUNITY,
  [PREDICTION_SETTLED_WON.nba_game_id]: PREDICTION_SETTLED_WON,
  [PREDICTION_NO_FORECAST.nba_game_id]: PREDICTION_NO_FORECAST,
  [PREDICTION_VOID_PICK_OPEN.nba_game_id]: PREDICTION_VOID_PICK_OPEN,
  [PREDICTION_GAME_PAGE.nba_game_id]: PREDICTION_GAME_PAGE,
};

/**
 * `GET /predictions/games/{nba_game_id}`: the game from `games` (a record by
 * id, or a function of it), 404 "Game not found" for one it has none of.
 */
export function predictionGameStub(
  games:
    | Record<number, PredictionGameOut>
    | ((
        nbaGameId: number,
      ) => PredictionGameOut | null) = PREDICTION_GAMES_BY_ID,
): PredictionsStub {
  const gameOf =
    typeof games === "function" ? games : (id: number) => games[id] ?? null;
  return predictionsStub(
    "get",
    "*/predictions/games/:nba_game_id",
    (request) => {
      const game = gameOf(request.nbaGameId ?? Number.NaN);
      return game === null
        ? gameNotFound()
        : HttpResponse.json<PredictionGameOut>(game);
    },
  );
}

/** `GET /predictions/model`: `record`, by default the record with both sections. */
export function modelRecordStub(
  record: PredictionModelOut = MODEL_RECORD,
): PredictionsStub {
  return predictionsStub("get", "*/predictions/model", () =>
    HttpResponse.json<PredictionModelOut>(record),
  );
}

/** The pick a `PUT` writes: open, on the side asked, for the game asked. */
export function pickFor(nbaGameId: number, side: PickIn["side"]): PickOut {
  return testPick({
    id: 7100,
    nba_game_id: nbaGameId,
    side,
    picked_team_id: side === "home" ? CELTICS_REF.id : RAPTORS.id,
    model_prob: side === "home" ? 0.6449 : 0.3551,
    points_if_correct: side === "home" ? 10 : 13,
    created_at: "2026-11-07T17:00:00Z",
    updated_at: "2026-11-07T17:00:00Z",
  });
}

/**
 * `PUT /predictions/picks/{nba_game_id}`: 200 with `pick(id, side)` (by
 * default `pickFor`), the side read from the request's body.
 */
export function pickPutStub(
  pick: (nbaGameId: number, side: PickIn["side"]) => PickOut = pickFor,
): PredictionsStub {
  return predictionsStub(
    "put",
    "*/predictions/picks/:nba_game_id",
    (request) => {
      const side = (request.body as Partial<PickIn> | null)?.side ?? "home";
      return HttpResponse.json<PickOut>(
        pick(request.nbaGameId ?? Number.NaN, side),
      );
    },
  );
}

/** `DELETE /predictions/picks/{nba_game_id}`: 204, no body. */
export function pickDeleteStub(): PredictionsStub {
  return predictionsStub(
    "delete",
    "*/predictions/picks/:nba_game_id",
    () => new HttpResponse(null, { status: 204 }),
  );
}

// --- FRONTEND-062: reading what the forecast renders ----------------------------

/**
 * Every element under `root` whose text, whitespace collapsed (a no-break
 * space is whitespace), is `text` (or matches it, for a pattern), innermost
 * only: an ancestor that holds the same text and nothing else is left out.
 */
export function elementsWithText(
  root: ParentNode,
  text: string | RegExp,
): HTMLElement[] {
  const collapse = (element: Element) =>
    (element.textContent ?? "").replace(/\s+/g, " ").trim();
  const matches = (element: Element) =>
    typeof text === "string"
      ? collapse(element) === text
      : text.test(collapse(element));
  const matching = [...root.querySelectorAll<HTMLElement>("*")].filter(matches);
  return matching.filter(
    (element) =>
      !matching.some((other) => other !== element && element.contains(other)),
  );
}

/** The one element `elementsWithText` finds; throws on none or several. */
export function elementWithText(
  root: ParentNode,
  text: string | RegExp,
): HTMLElement {
  const found = elementsWithText(root, text);
  if (found.length !== 1)
    throw new Error(`${found.length} elements read ${String(text)}`);
  return found[0];
}

/**
 * The words no forecast copy uses (ADR 0039 item 5): tip, lock, odds, bet, in
 * any of their forms ("tips", "locked", "betting"), never inside another
 * word ("Block", "between").
 */
export const FORBIDDEN_FORECAST_WORDS =
  /\b(tip|lock|odds|bet)(s|ed|ped|ted|ping|ting|ing)?\b/i;

/**
 * Wait until `answered()` has reached `count` (the stub recorded its requests)
 * and no query is fetching, then let React render what the queries settled
 * on, so a test asserting that nothing is shown is not just early.
 */
export async function predictionsSettled(
  queryClient: QueryClient,
  answered: () => number,
  count = 1,
): Promise<void> {
  await waitFor(() => expect(answered()).toBeGreaterThanOrEqual(count));
  await waitFor(() => expect(queryClient.isFetching()).toBe(0));
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

export interface HeldPredictions {
  handler: RequestHandler;
  /** The path of every request held, in order. */
  readonly requests: string[];
  /** Answer every held request (and every later one) 404, as the switch does. */
  release(): void;
}

/**
 * Every predictions request (`* /predictions/ *`) held open, unanswered, until `release()`:
 * a read that stays pending. Release it after the test, so msw has nothing
 * left in flight.
 */
export function heldPredictions(): HeldPredictions {
  const requests: string[] = [];
  let release: () => void = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  return {
    handler: http.all("*/predictions/*", async ({ request }) => {
      requests.push(new URL(request.url).pathname);
      await released;
      return HttpResponse.json({ detail: "Not Found" }, { status: 404 });
    }),
    requests,
    release: () => release(),
  };
}

// --- FRONTEND-064: a server that remembers picks --------------------------------

/**
 * One Eastern day's games on a server that keeps the viewer's picks: a `PUT`
 * sets the game's `my_pick` (open, on the side asked, worth the game's
 * `points_if_correct` for it), a `DELETE` clears it, and the day read answers
 * the games as they now stand, so the refetch after a write reads the write.
 * A refused write (`refuse`, `disconnect`) changes nothing. `change` moves a
 * game behind the screen's back (say, to `locked` at tip-off).
 */
export interface PickServer {
  /** The day read, the PUT and the DELETE stubs, in that order. */
  handlers: RequestHandler[];
  day: PredictionsStub;
  put: PredictionsStub;
  remove: PredictionsStub;
  /** The game `nbaGameId` as the server now holds it. */
  game(nbaGameId: number): PredictionGameOut;
  change(nbaGameId: number, change: Partial<PredictionGameOut>): void;
}

export function pickServer(
  games: PredictionGameOut[],
  day: string = PREDICTIONS_DAY,
): PickServer {
  let state = games.map((game) => ({ ...game }));
  const change = (nbaGameId: number, patch: Partial<PredictionGameOut>) => {
    state = state.map((game) =>
      game.nba_game_id === nbaGameId ? { ...game, ...patch } : game,
    );
  };
  const game = (nbaGameId: number) => {
    const found = state.find((each) => each.nba_game_id === nbaGameId);
    if (found === undefined) throw new Error(`no game ${nbaGameId}`);
    return found;
  };
  const dayStub = predictionDayStub((asked) => (asked === day ? state : []));
  const put = predictionsStub(
    "put",
    "*/predictions/picks/:nba_game_id",
    (request) => {
      const id = request.nbaGameId ?? Number.NaN;
      const side = (request.body as Partial<PickIn> | null)?.side ?? "home";
      const pick: PickOut = {
        ...pickFor(id, side),
        points_if_correct: game(id).points_if_correct[side],
      };
      change(id, { my_pick: pick });
      return HttpResponse.json<PickOut>(pick);
    },
  );
  const remove = predictionsStub(
    "delete",
    "*/predictions/picks/:nba_game_id",
    (request) => {
      change(request.nbaGameId ?? Number.NaN, { my_pick: null });
      return new HttpResponse(null, { status: 204 });
    },
  );
  return {
    handlers: [dayStub.handler, put.handler, remove.handler],
    day: dayStub,
    put,
    remove,
    game,
    change,
  };
}

// --- FRONTEND-065: the shell's availability read ------------------------------

/**
 * Predictions on, as the shell sees them: `GET /predictions/model` answers 200
 * with `record` (by default `MODEL_RECORD`). The shell's availability read and
 * `FRONTEND-063`'s record page read the same route under the same key
 * (`["predictions", "model"]`), so this one stub serves both, and its
 * `requests` count both. Every other predictions route keeps the default 404.
 */
export function predictionsOn(
  record: PredictionModelOut = MODEL_RECORD,
): PredictionsStub {
  return modelRecordStub(record);
}

/**
 * Wait for the available-state shell: the Primary nav's Rankings link, which
 * renders once the availability read has answered 200 (`ADR 0048` item 3: the
 * whole navigation change appears with it).
 */
export async function rankingsShown(): Promise<HTMLElement> {
  const nav = await screen.findByRole("navigation", { name: "Primary" });
  return within(nav).findByRole("link", { name: "Rankings" });
}

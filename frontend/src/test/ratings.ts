import type { components } from "../api/schema";

import { stub, type Stub } from "./stats";

/**
 * The Fanwire Rating's network kit (FRONTEND-083): fixtures and msw stubs for
 * `GET /ratings/players`, `/ratings/players/{id}` and `/ratings/method`
 * (RATINGS-004), typed against the generated schema. The team read
 * (`GET /ratings/teams`) is `ratingsStub` in `test/stats.ts`.
 */

export type PlayerRatingRowOut = components["schemas"]["PlayerRatingRowOut"];
export type PlayerRatingsOut = components["schemas"]["PlayerRatingsOut"];
export type PlayerRatingDetailOut =
  components["schemas"]["PlayerRatingDetailOut"];
export type MethodOut = components["schemas"]["MethodOut"];

export const RATINGS_SEASON = "2025-26";

/** One ranked row; every field overridable. */
export function ratingRow(
  rank: number,
  overrides: Partial<PlayerRatingRowOut> = {},
): PlayerRatingRowOut {
  return {
    rank,
    player_id: 100 + rank,
    name: `Player ${rank}`,
    rating: 1800 - rank * 10,
    team_id: 3,
    team_abbreviation: "BOS",
    season: RATINGS_SEASON,
    seconds: 90_000,
    provisional: false,
    ...overrides,
  };
}

/** A page of `count` rows from rank `first`. */
export function ratingRows(first: number, count: number): PlayerRatingRowOut[] {
  return Array.from({ length: count }, (_, index) => ratingRow(first + index));
}

/**
 * `GET /ratings/players` → `answer` for the request's query (`scope`,
 * `season`, `include_provisional`, `limit`, `offset`).
 */
export function playerRatingsStub(
  answer: (query: URLSearchParams) => PlayerRatingsOut,
): Stub {
  return stub("*/ratings/players", ({ query }) => answer(query));
}

/** A player's rating read: a body, or `null` for the real route's 404. */
export function playerRatingStub(
  answer: (playerId: number) => PlayerRatingDetailOut | null,
): Stub {
  return stub("*/ratings/players/:playerId", ({ path }) =>
    answer(Number(path.playerId)),
  );
}

export function testPlayerRating(
  overrides: Partial<PlayerRatingDetailOut> = {},
): PlayerRatingDetailOut {
  return {
    player_id: 1,
    name: "Nikola Jokic",
    rating: 1842,
    provisional: false,
    rank: 1,
    peak: 1868,
    peak_season: "2022-23",
    seconds: 400_000,
    seasons: [
      {
        season: "2025-26",
        team_id: 5,
        team_abbreviation: "DEN",
        end_rating: 1842,
        peak_rating: 1851,
        seconds: 2800,
        provisional: false,
      },
      {
        season: "2024-25",
        team_id: 5,
        team_abbreviation: "DEN",
        end_rating: 1830,
        peak_rating: 1860,
        seconds: 2900,
        provisional: false,
      },
    ],
    ...overrides,
  };
}

export function testMethod(overrides: Partial<MethodOut> = {}): MethodOut {
  return {
    version: 1,
    fitted: true,
    inputs: [
      "Box-score counting stats of every player's played minutes, per 100 possessions",
      "Plus-minus, from 1996-97, only as a fitting target; never an input to a rating",
    ],
    params: {
      weights: { pts: 0.31, reb: 0.12, ast: 0.2, tov: -0.4 },
      k: 0.25,
      home_edge: 96,
      r0: 1450,
      carryover: 0.75,
      uncertainty_b: 1,
      uncertainty_h: 20000,
      provisional_seconds: 36000,
      margin_cap: null,
      spread_rescale: false,
      projection_games: 10,
      anchor: 0.9,
      deviation_scale: 3,
      reliability_minutes: 0,
      forecast_temperature: 0.9,
    },
    fit: {
      fit_window: ["1981-82", "2004-05"],
      validation_window: ["2000-01", "2004-05"],
      report_window: ["2005-06", "2025-26"],
      fitted_on: "2026-12-21",
      dataset_downloaded: "2026-12-19",
      plus_minus_weight: 0.01,
    },
    scores: {
      games: 25000,
      lineup: { log_loss: 0.59, brier: 0.2, accuracy: 0.68 },
      elo_mov_1: { log_loss: 0.6, brier: 0.205, accuracy: 0.67 },
      delta_brier: -0.005,
      ci_low: -0.007,
      ci_high: -0.003,
    },
    ...overrides,
  };
}

export function methodStub(answer: () => MethodOut | null = testMethod): Stub {
  return stub("*/ratings/method", () => answer());
}

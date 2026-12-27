/**
 * FRONTEND-061: the predictions data layer, `features/predictions/api.ts`, in
 * the pattern of `api/schedule.ts` and `features/games/api.ts` (every type an
 * alias of the generated schema, all HTTP through `api/client.ts`).
 *
 * The interface this file pins:
 *
 * - `PredictionGame`, `PredictionPick`, `PickSide`, `ModelRecord`: aliases of
 *   the generated schema (the typecheck's to pin; used below).
 * - `PREDICTIONS_KEY_ROOT` and `predictionKeys.{games, day, game, model}`,
 *   literally. No key carries the viewer.
 * - `fetchPredictionDay(day)`: one `GET /predictions/games` with `season` (the
 *   US Eastern season of `day`, starting 1 August), `date_from` and `date_to`
 *   both `day`, and nothing else; the day's games. Days asked for in the same
 *   go share one request per season, from the first to the last, and its
 *   answer.
 * - `fetchPredictionGame(nbaGameId)`, `fetchModelRecord()`.
 * - The 404 switch: each read is `null` on a 404 and rejects on any other
 *   failure.
 * - `predictionDayQuery`, `predictionGameQuery`, `modelRecordQuery`:
 *   `queryOptions` with those keys; `staleTime` 0, 0 and 300000.
 * - `savePick(nbaGameId, side)`, `removePick(nbaGameId)`, rejecting with
 *   `PickRefused` (`reason` "started", "rate_limited", "unknown_game" or
 *   "failed"), which never carries the server's text.
 * - `invalidateAfterPick(queryClient)`: every `games()` entry, never `model()`.
 *
 * The network is mocked with msw, never the client (`src/test/server.ts`).
 */
import { HttpResponse, http } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { setTokenProvider } from "../../api/client";
import { createTestQueryClient } from "../../test/render";
import { server } from "../../test/server";
import {
  GAME_PAGE_GAME_ID,
  MODEL_RECORD,
  MODEL_RECORD_EMPTY,
  MODEL_RECORD_LIVE_99,
  NOV_7_PREDICTIONS,
  PREDICTION_GAME_PAGE,
  PREDICTION_NO_FORECAST,
  PREDICTION_OPEN_NO_PICK,
  PREDICTION_VOID_PICK_OPEN,
  PREDICTIONS_DAY,
  PREDICTIONS_SEASON,
  modelRecordStub,
  pickDeleteStub,
  pickFor,
  pickPutStub,
  predictionDayStub,
  predictionGameStub,
  type PredictionsStub,
} from "../../test/predictions";
import {
  PREDICTIONS_KEY_ROOT,
  PickRefused,
  fetchModelRecord,
  fetchPredictionDay,
  fetchPredictionGame,
  invalidateAfterPick,
  modelRecordQuery,
  predictionDayQuery,
  predictionGameQuery,
  predictionKeys,
  removePick,
  savePick,
  type ModelRecord,
  type PickSide,
  type PredictionGame,
  type PredictionPick,
} from "./api";

const EVENING_ID = PREDICTION_OPEN_NO_PICK.nba_game_id;

afterEach(() => {
  setTokenProvider(() => null);
  vi.unstubAllEnvs();
});

/** Settle a promise expected to reject, and hand back what it rejected with. */
async function refusal(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("expected the write to reject, and it resolved");
}

describe("the predictions keys", () => {
  it("roots every key at ['predictions']", () => {
    expect(PREDICTIONS_KEY_ROOT).toEqual(["predictions"]);
  });

  it("spells each key literally", () => {
    expect(predictionKeys.games()).toEqual(["predictions", "games"]);
    expect(predictionKeys.day("2026-11-07")).toEqual([
      "predictions",
      "games",
      "day",
      "2026-11-07",
    ]);
    expect(predictionKeys.game(22600152)).toEqual([
      "predictions",
      "games",
      "one",
      22600152,
    ]);
    expect(predictionKeys.model()).toEqual(["predictions", "model"]);
  });
});

describe("fetchPredictionDay", () => {
  it("sends one GET /predictions/games for exactly that day and returns its games", async () => {
    const stub = predictionDayStub();
    server.use(stub.handler);

    const games: PredictionGame[] | null =
      await fetchPredictionDay(PREDICTIONS_DAY);

    expect(games).toEqual(NOV_7_PREDICTIONS);
    expect(stub.requests).toHaveLength(1);
    const [request] = stub.requests;
    expect(request.method).toBe("GET");
    expect(request.path).toMatch(/\/predictions\/games$/);
    expect([...request.query.keys()].sort()).toEqual([
      "date_from",
      "date_to",
      "season",
    ]);
    expect(request.query.get("season")).toBe(PREDICTIONS_SEASON);
    expect(request.query.get("date_from")).toBe(PREDICTIONS_DAY);
    expect(request.query.get("date_to")).toBe(PREDICTIONS_DAY);
  });

  it("answers a day with no games as an empty list", async () => {
    server.use(predictionDayStub({}).handler);

    await expect(fetchPredictionDay("2026-11-08")).resolves.toEqual([]);
  });

  it.each([
    ["2026-07-31", "2025-26"],
    ["2026-08-01", "2026-27"],
    ["2026-11-07", "2026-27"],
    ["2026-12-31", "2026-27"],
    ["2027-01-01", "2026-27"],
    ["2027-07-31", "2026-27"],
    ["2027-08-01", "2027-28"],
    ["2000-03-01", "1999-00"],
    ["2009-10-15", "2009-10"],
  ])(
    "asks for %s in season %s (a season starts 1 August)",
    async (day, season) => {
      const stub = predictionDayStub({});
      server.use(stub.handler);

      await fetchPredictionDay(day);

      expect(stub.requests[0].query.get("season")).toBe(season);
      expect(stub.requests[0].query.get("date_from")).toBe(day);
      expect(stub.requests[0].query.get("date_to")).toBe(day);
    },
  );

  it.each([
    // West of UTC: 1 August read as UTC midnight is 31 July in local time.
    "Pacific/Honolulu",
    "America/Los_Angeles",
    // East of UTC: 1 August read as local midnight is 31 July in UTC.
    "Asia/Tokyo",
    "Pacific/Kiritimati",
  ])(
    "takes the season from the Eastern day itself, not the zone it runs in (%s)",
    async (zone) => {
      vi.stubEnv("TZ", zone);
      // Guards against a runtime that ignores the zone change: the case would
      // then pass in UTC and prove nothing.
      expect(new Date(2026, 7, 1).getTimezoneOffset()).not.toBe(0);
      const stub = predictionDayStub({});
      server.use(stub.handler);

      await fetchPredictionDay("2026-08-01");

      expect(stub.requests[0].query.get("season")).toBe("2026-27");
    },
  );
});

describe("fetchPredictionDay, several days in the same go", () => {
  const ranges = (stub: PredictionsStub) =>
    stub.requests.map(({ query }) => [
      query.get("season"),
      query.get("date_from"),
      query.get("date_to"),
    ]);

  it("sends one request for the days, whatever their order, and each gets its answer", async () => {
    const stub = predictionDayStub({
      "2026-11-07": NOV_7_PREDICTIONS,
      "2026-11-09": [PREDICTION_NO_FORECAST],
    });
    server.use(stub.handler);

    const answer = [...NOV_7_PREDICTIONS, PREDICTION_NO_FORECAST];
    await expect(
      Promise.all(
        ["2026-11-09", "2026-11-07", "2026-11-08"].map(fetchPredictionDay),
      ),
    ).resolves.toEqual([answer, answer, answer]);
    expect(ranges(stub)).toEqual([["2026-27", "2026-11-07", "2026-11-09"]]);
  });

  it("sends one request per season, from its first day asked for to its last", async () => {
    const stub = predictionDayStub({});
    server.use(stub.handler);

    await Promise.all(
      ["2026-07-31", "2026-08-01", "2026-08-02", "2026-08-05"].map(
        fetchPredictionDay,
      ),
    );

    expect(ranges(stub).sort()).toEqual([
      ["2025-26", "2026-07-31", "2026-07-31"],
      ["2026-27", "2026-08-01", "2026-08-05"],
    ]);
  });

  it("is null for every day on a 404", async () => {
    const stub = predictionDayStub();
    stub.refuse(404, "Not Found");
    server.use(stub.handler);

    await expect(
      Promise.all(["2026-11-07", "2026-11-08"].map(fetchPredictionDay)),
    ).resolves.toEqual([null, null]);
  });

  it("after a failure each day is tried again on its own, so one bad day costs only itself", async () => {
    const asked: string[] = [];
    server.use(
      http.get("*/predictions/games", ({ request }) => {
        const query = new URL(request.url).searchParams;
        const from = query.get("date_from") ?? "";
        const to = query.get("date_to") ?? "";
        asked.push(`${from}..${to}`);
        return from <= "2026-11-08" && "2026-11-08" <= to
          ? HttpResponse.json({ detail: "boom" }, { status: 500 })
          : HttpResponse.json({
              games: from === PREDICTIONS_DAY ? NOV_7_PREDICTIONS : [],
            });
      }),
    );
    const queries = createTestQueryClient();
    const read = (day: string) =>
      queries.fetchQuery({
        ...predictionDayQuery(day),
        retry: 1,
        retryDelay: 5,
      });

    const [seventh, eighth, ninth] = await Promise.allSettled(
      ["2026-11-07", "2026-11-08", "2026-11-09"].map(read),
    );

    expect(seventh).toEqual({ status: "fulfilled", value: NOV_7_PREDICTIONS });
    expect(eighth.status).toBe("rejected");
    expect(ninth).toEqual({ status: "fulfilled", value: [] });
    expect(asked[0]).toBe("2026-11-07..2026-11-09");
    expect(asked.slice(1).sort()).toEqual([
      "2026-11-07..2026-11-07",
      "2026-11-08..2026-11-08",
      "2026-11-09..2026-11-09",
    ]);
  });
});

describe("fetchPredictionGame", () => {
  it("sends GET /predictions/games/{nba_game_id} and returns the one game", async () => {
    const stub = predictionGameStub();
    server.use(stub.handler);

    const game: PredictionGame | null = await fetchPredictionGame(EVENING_ID);

    expect(game).toEqual(PREDICTION_OPEN_NO_PICK);
    expect(stub.requests).toHaveLength(1);
    expect(stub.requests[0].method).toBe("GET");
    expect(stub.requests[0].nbaGameId).toBe(EVENING_ID);
    expect(stub.requests[0].path).toMatch(
      new RegExp(`/predictions/games/${EVENING_ID}$`),
    );
    expect([...stub.requests[0].query.keys()]).toEqual([]);
  });

  it("returns a void-state game whose pick is still open as sent", async () => {
    server.use(predictionGameStub().handler);

    const game = await fetchPredictionGame(
      PREDICTION_VOID_PICK_OPEN.nba_game_id,
    );
    const pick: PredictionPick | null | undefined = game?.my_pick;

    expect(game).toEqual(PREDICTION_VOID_PICK_OPEN);
    expect(pick?.status).toBe("open");
  });

  it("reads the game page's game by its nba_game_id", async () => {
    const stub = predictionGameStub();
    server.use(stub.handler);

    await expect(fetchPredictionGame(GAME_PAGE_GAME_ID)).resolves.toEqual(
      PREDICTION_GAME_PAGE,
    );
    expect(stub.requests[0].nbaGameId).toBe(GAME_PAGE_GAME_ID);
  });
});

describe("fetchModelRecord", () => {
  it.each([
    ["both sections", MODEL_RECORD],
    ["the all-null stub record", MODEL_RECORD_EMPTY],
    ["a live record of 99 games", MODEL_RECORD_LIVE_99],
  ])("sends GET /predictions/model and returns %s", async (_name, record) => {
    const stub = modelRecordStub(record);
    server.use(stub.handler);

    const answer: ModelRecord | null = await fetchModelRecord();

    expect(answer).toEqual(record);
    expect(stub.requests).toHaveLength(1);
    expect(stub.requests[0].method).toBe("GET");
    expect(stub.requests[0].path).toMatch(/\/predictions\/model$/);
  });
});

describe("the 404 switch", () => {
  const reads: [string, () => PredictionsStub, () => Promise<unknown>][] = [
    [
      "fetchPredictionDay",
      () => predictionDayStub(),
      () => fetchPredictionDay(PREDICTIONS_DAY),
    ],
    [
      "fetchPredictionGame",
      () => predictionGameStub(),
      () => fetchPredictionGame(EVENING_ID),
    ],
    ["fetchModelRecord", () => modelRecordStub(), () => fetchModelRecord()],
  ];

  it.each(reads)("%s is null on a 404", async (_name, makeStub, read) => {
    const stub = makeStub();
    stub.refuse(404, "Not Found");
    server.use(stub.handler);

    await expect(read()).resolves.toBeNull();
    expect(stub.requests).toHaveLength(1);
  });

  it.each(reads)("%s rejects on a 500", async (_name, makeStub, read) => {
    const stub = makeStub();
    stub.refuse(500);
    server.use(stub.handler);

    await expect(read()).rejects.toThrow();
  });

  it.each(reads)("%s rejects on a 422", async (_name, makeStub, read) => {
    const stub = makeStub();
    stub.refuse(422, [{ msg: "invalid" }]);
    server.use(stub.handler);

    await expect(read()).rejects.toThrow();
  });

  it("a game the API does not know (404 Game not found) is null", async () => {
    server.use(predictionGameStub({}).handler);

    await expect(fetchPredictionGame(99999999)).resolves.toBeNull();
  });

  it("with no stub installed, every read meets the flag-off 404 and is null", async () => {
    await expect(fetchPredictionDay(PREDICTIONS_DAY)).resolves.toBeNull();
    await expect(fetchPredictionGame(EVENING_ID)).resolves.toBeNull();
    await expect(fetchModelRecord()).resolves.toBeNull();
  });

  it("the default handler answers any predictions request 404 {detail: Not Found}", async () => {
    const response = await fetch(
      new URL(
        "/api/predictions/leaderboards?period=month&key=2026-11",
        window.location.origin,
      ),
    );

    expect(response.status).toBe(404);
    expect(await response.json()).toEqual({ detail: "Not Found" });
  });
});

describe("the query options", () => {
  it("predictionDayQuery reads the day under its key, stale at once", async () => {
    server.use(predictionDayStub().handler);
    const options = predictionDayQuery(PREDICTIONS_DAY);

    expect(options.queryKey).toEqual(predictionKeys.day(PREDICTIONS_DAY));
    expect(options.staleTime).toBe(0);
    await expect(createTestQueryClient().fetchQuery(options)).resolves.toEqual(
      NOV_7_PREDICTIONS,
    );
  });

  it("predictionGameQuery reads the game under its key, stale at once", async () => {
    server.use(predictionGameStub().handler);
    const options = predictionGameQuery(EVENING_ID);

    expect(options.queryKey).toEqual(predictionKeys.game(EVENING_ID));
    expect(options.staleTime).toBe(0);
    await expect(createTestQueryClient().fetchQuery(options)).resolves.toEqual(
      PREDICTION_OPEN_NO_PICK,
    );
  });

  it("modelRecordQuery reads the model under its key, fresh for five minutes", async () => {
    server.use(modelRecordStub().handler);
    const options = modelRecordQuery();

    expect(options.queryKey).toEqual(predictionKeys.model());
    expect(options.staleTime).toBe(300_000);
    await expect(createTestQueryClient().fetchQuery(options)).resolves.toEqual(
      MODEL_RECORD,
    );
  });

  it("a 404 through the query is null data, not an error", async () => {
    const queries = createTestQueryClient();

    await expect(
      queries.fetchQuery(predictionGameQuery(EVENING_ID)),
    ).resolves.toBeNull();
    expect(queries.getQueryState(predictionKeys.game(EVENING_ID))?.status).toBe(
      "success",
    );
  });
});

describe("savePick", () => {
  it("sends PUT /predictions/picks/{nba_game_id} with {side} and resolves to the pick", async () => {
    const stub = pickPutStub();
    server.use(stub.handler);
    const side: PickSide = "home";

    const pick: PredictionPick = await savePick(EVENING_ID, side);

    expect(pick).toEqual(pickFor(EVENING_ID, "home"));
    expect(stub.requests).toHaveLength(1);
    const [request] = stub.requests;
    expect(request.method).toBe("PUT");
    expect(request.nbaGameId).toBe(EVENING_ID);
    expect(request.path).toMatch(
      new RegExp(`/predictions/picks/${EVENING_ID}$`),
    );
    expect(request.body).toEqual({ side: "home" });
    expect(request.headers.get("content-type")).toMatch(/application\/json/);
  });

  it("sends the away side as asked", async () => {
    const stub = pickPutStub();
    server.use(stub.handler);

    await expect(savePick(EVENING_ID, "away")).resolves.toEqual(
      pickFor(EVENING_ID, "away"),
    );
    expect(stub.requests[0].body).toEqual({ side: "away" });
  });

  it("sends the viewer's Authorization header from the token provider", async () => {
    const stub = pickPutStub();
    server.use(stub.handler);
    setTokenProvider(() => "viewer-id-token");

    await savePick(EVENING_ID, "home");

    expect(stub.requests[0].authorization).toBe("Bearer viewer-id-token");
  });
});

describe("removePick", () => {
  it("sends DELETE /predictions/picks/{nba_game_id} and resolves on 204", async () => {
    const stub = pickDeleteStub();
    server.use(stub.handler);
    setTokenProvider(() => "viewer-id-token");

    await expect(removePick(EVENING_ID)).resolves.toBeUndefined();
    expect(stub.requests).toHaveLength(1);
    const [request] = stub.requests;
    expect(request.method).toBe("DELETE");
    expect(request.nbaGameId).toBe(EVENING_ID);
    expect(request.path).toMatch(
      new RegExp(`/predictions/picks/${EVENING_ID}$`),
    );
    expect(request.authorization).toBe("Bearer viewer-id-token");
  });

  it("a 409 pick_locked is refused as started", async () => {
    const stub = pickDeleteStub();
    stub.refuse(409, "pick_locked");
    server.use(stub.handler);

    const error = await refusal(removePick(EVENING_ID));

    expect(error).toBeInstanceOf(PickRefused);
    expect((error as PickRefused).reason).toBe("started");
  });
});

describe("the write refusals", () => {
  const SERVER_TEXT = "server-text-the-viewer-must-never-see";

  const writes: [string, () => PredictionsStub, () => Promise<unknown>][] = [
    ["savePick", () => pickPutStub(), () => savePick(EVENING_ID, "home")],
    ["removePick", () => pickDeleteStub(), () => removePick(EVENING_ID)],
  ];

  const statuses: [string, number, unknown, string][] = [
    ["409 pick_locked", 409, "pick_locked", "started"],
    ["409 teams_not_decided", 409, "teams_not_decided", "failed"],
    ["429", 429, "pick rate limit exceeded", "rate_limited"],
    ["404", 404, "Game not found", "unknown_game"],
    ["401", 401, "Not authenticated", "failed"],
    ["422", 422, [{ loc: ["body", "side"], msg: "bad side" }], "failed"],
    ["500", 500, "Internal Server Error", "failed"],
    ["503", 503, "Service Unavailable", "failed"],
  ];

  for (const [write, makeStub, call] of writes) {
    it.each(statuses)(
      `${write}: %s is refused as the right reason`,
      async (_name, status, detail, reason) => {
        const stub = makeStub();
        stub.refuse(status, detail);
        server.use(stub.handler);

        const error = await refusal(call());

        expect(error).toBeInstanceOf(PickRefused);
        expect(error).toBeInstanceOf(Error);
        expect((error as PickRefused).reason).toBe(reason);
      },
    );

    it(`${write}: a network failure is refused as failed`, async () => {
      const stub = makeStub();
      stub.disconnect();
      server.use(stub.handler);

      const error = await refusal(call());

      expect(error).toBeInstanceOf(PickRefused);
      expect((error as PickRefused).reason).toBe("failed");
    });

    it.each([409, 429, 404, 500])(
      `${write}: a %i refusal never carries the server's text`,
      async (status) => {
        const stub = makeStub();
        stub.refuse(status, SERVER_TEXT);
        server.use(stub.handler);

        const error = (await refusal(call())) as PickRefused;
        const carried = [
          error.message,
          String(error),
          JSON.stringify(error),
          JSON.stringify(Object.entries(error)),
          String((error as { cause?: unknown }).cause ?? ""),
          JSON.stringify((error as { cause?: unknown }).cause ?? null),
        ].join("\n");

        expect(carried).not.toContain(SERVER_TEXT);
      },
    );
  }

  it("a pick_locked refusal does not carry the detail either", async () => {
    const stub = pickPutStub();
    stub.refuse(409, "pick_locked");
    server.use(stub.handler);

    const error = (await refusal(savePick(EVENING_ID, "home"))) as PickRefused;

    expect(error.message).not.toContain("pick_locked");
    expect(error.reason).toBe("started");
  });

  it("with no stub installed, a write meets the flag-off 404: unknown_game", async () => {
    const error = await refusal(savePick(EVENING_ID, "home"));

    expect(error).toBeInstanceOf(PickRefused);
    expect((error as PickRefused).reason).toBe("unknown_game");
  });
});

describe("invalidateAfterPick", () => {
  it("invalidates every day and game entry and leaves the model valid", async () => {
    const queries = createTestQueryClient();
    const otherDay = "2026-11-09";
    queries.setQueryData(
      predictionKeys.day(PREDICTIONS_DAY),
      NOV_7_PREDICTIONS,
    );
    queries.setQueryData(predictionKeys.day(otherDay), []);
    queries.setQueryData(
      predictionKeys.game(EVENING_ID),
      PREDICTION_OPEN_NO_PICK,
    );
    queries.setQueryData(predictionKeys.model(), MODEL_RECORD);
    queries.setQueryData(["events", "games", EVENING_ID], { untouched: true });

    await invalidateAfterPick(queries);

    expect(
      queries.getQueryState(predictionKeys.day(PREDICTIONS_DAY))?.isInvalidated,
    ).toBe(true);
    expect(
      queries.getQueryState(predictionKeys.day(otherDay))?.isInvalidated,
    ).toBe(true);
    expect(
      queries.getQueryState(predictionKeys.game(EVENING_ID))?.isInvalidated,
    ).toBe(true);
    expect(queries.getQueryState(predictionKeys.model())?.isInvalidated).toBe(
      false,
    );
    expect(
      queries.getQueryState(["events", "games", EVENING_ID])?.isInvalidated,
    ).toBe(false);
  });
});

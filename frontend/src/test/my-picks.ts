import { vi } from "vitest";
import { HttpResponse, http, type RequestHandler } from "msw";

import type { components } from "../api/schema";
import {
  predictionsStub,
  testPick,
  testPredictionGame,
  type PredictionsStub,
} from "./predictions";

/**
 * FRONTEND-067: the profile's picks kit. Fixtures for `GET /predictions/me/picks`
 * and `GET /predictions/users/{user_id}/record` ([[0x09-predictions]] Routes),
 * typed by the generated schema, and stubs that record every request before
 * answering (`./predictions`' recorder, so `refuse`, `disconnect`, `recover`
 * and `hold` work here too).
 *
 * The picks are US Eastern games late in November 2026 (EST, UTC-5), and one
 * in October (EDT, UTC-4). `lock_at` is UTC, as the route sends it, so a
 * screen that formats it in the process's zone, or reads `game_date` as a UTC
 * midnight, shows the wrong time or the day before.
 *
 * At `NOV_28_NOON` (noon Eastern, Saturday 28 November):
 *
 * - `OPEN_BOS_AT_MIA` (Celtics at Heat, the viewer picked Boston, away, +14)
 *   locks at 7:30 PM: "Locks 7:30 PM ET".
 * - `OPEN_PHX_AT_NYK_TBD` (Suns at Knicks, time TBD, the viewer picked New
 *   York, home, +11) locks at 00:00 Eastern on 30 November: "Locks 12:00 AM ET".
 * - `LOCKED_NYK_AT_MIA` (locked at 7:00 PM on 27 November, unsettled):
 *   "Locked".
 *
 * Settled: `WON_BOS_AT_MIA` "Won +14", `LOST_PHX_AT_NYK` "Lost",
 * `VOID_PHX_AT_NYK` "Postponed, not counted", and `GONE_GAME`, whose game is
 * gone: both team refs null, its lock at 00:00 Eastern on its `game_date`.
 */

export type MyPickOut = components["schemas"]["MyPickOut"];
export type MyPicksOut = components["schemas"]["MyPicksOut"];
export type PickRecordOut = components["schemas"]["PickRecordOut"];
type TeamRefOut = components["schemas"]["TeamRefOut"];

/** The season every fixture is in, and the one the clocks below fall in. */
export const MY_PICKS_SEASON = "2026-27";

/** Noon EST, Saturday 28 November 2026. */
export const NOV_28_NOON = "2026-11-28T17:00:00Z";
/** 8:00 PM EST on 28 November: half an hour past `OPEN_BOS_AT_MIA`'s lock. */
export const NOV_28_AFTER_LOCK = "2026-11-29T01:00:00Z";

/** 7:30 PM EST on 28 November 2026. */
export const BOS_AT_MIA_LOCK = "2026-11-29T00:30:00Z";
/** 00:00 EST on 30 November 2026: a time-TBD game locks at midnight Eastern. */
export const PHX_AT_NYK_TBD_LOCK = "2026-11-30T05:00:00Z";
/** 7:30 PM EDT on 24 October 2026 (daylight time, UTC-4). */
export const OCT_24_LOCK = "2026-10-24T23:30:00Z";

export const BOS: TeamRefOut = {
  id: 2,
  name: "Boston Celtics",
  abbreviation: "BOS",
};
export const MIA: TeamRefOut = {
  id: 16,
  name: "Miami Heat",
  abbreviation: "MIA",
};
export const NYK: TeamRefOut = {
  id: 20,
  name: "New York Knicks",
  abbreviation: "NYK",
};
export const PHX: TeamRefOut = {
  id: 24,
  name: "Phoenix Suns",
  abbreviation: "PHX",
};

/** A pick of `GET /me/picks`: open, unsettled, unless overridden. */
export function testMyPick(overrides: Partial<MyPickOut> = {}): MyPickOut {
  return {
    id: 9000,
    nba_game_id: 22600300,
    season: MY_PICKS_SEASON,
    game_date: "2026-11-28",
    lock_at: BOS_AT_MIA_LOCK,
    side: "away",
    picked_team: BOS,
    opponent: MIA,
    points_if_correct: 14,
    model_prob: 0.2917,
    status: "open",
    settled_at: null,
    ...overrides,
  };
}

/** Celtics (away) at Heat, Sat 28 November, 7:30 PM: Boston picked, +14. */
export const OPEN_BOS_AT_MIA = testMyPick({ id: 9105, nba_game_id: 22600301 });

/** Suns at Knicks (home), Mon 30 November, time TBD: New York picked, +11. */
export const OPEN_PHX_AT_NYK_TBD = testMyPick({
  id: 9104,
  nba_game_id: 22600322,
  game_date: "2026-11-30",
  lock_at: PHX_AT_NYK_TBD_LOCK,
  side: "home",
  picked_team: NYK,
  opponent: PHX,
  points_if_correct: 11,
  model_prob: 0.5512,
});

/** Knicks at Heat (home), Fri 27 November, locked at 7:00 PM, unsettled: +12. */
export const LOCKED_NYK_AT_MIA = testMyPick({
  id: 9103,
  nba_game_id: 22600288,
  game_date: "2026-11-27",
  lock_at: "2026-11-28T00:00:00Z",
  side: "home",
  picked_team: MIA,
  opponent: NYK,
  points_if_correct: 12,
  model_prob: 0.4381,
});

/** The open tab's second page: Suns (away) at Celtics, Thu 26 November, +17. */
export const LOCKED_PHX_AT_BOS = testMyPick({
  id: 9090,
  nba_game_id: 22600270,
  game_date: "2026-11-26",
  lock_at: "2026-11-27T00:00:00Z",
  side: "away",
  picked_team: PHX,
  opponent: BOS,
  points_if_correct: 17,
  model_prob: 0.3102,
});

/** Celtics (away) at Heat, Sat 21 November: won, +14. */
export const WON_BOS_AT_MIA = testMyPick({
  id: 9080,
  nba_game_id: 22600231,
  game_date: "2026-11-21",
  lock_at: "2026-11-22T00:30:00Z",
  status: "won",
  settled_at: "2026-11-22T04:10:00Z",
});

/** Suns at Knicks (home), Fri 20 November: New York picked, lost, +9. */
export const LOST_PHX_AT_NYK = testMyPick({
  id: 9079,
  nba_game_id: 22600219,
  game_date: "2026-11-20",
  lock_at: "2026-11-21T00:30:00Z",
  side: "home",
  picked_team: NYK,
  opponent: PHX,
  points_if_correct: 9,
  model_prob: 0.6449,
  status: "lost",
  settled_at: "2026-11-21T04:05:00Z",
});

/** Suns (away) at Knicks, Sat 24 October, never played: void, +10. */
export const VOID_PHX_AT_NYK = testMyPick({
  id: 9078,
  nba_game_id: 22600012,
  game_date: "2026-10-24",
  lock_at: OCT_24_LOCK,
  side: "away",
  picked_team: PHX,
  opponent: NYK,
  points_if_correct: 10,
  model_prob: 0.5619,
  status: "void",
  settled_at: "2026-10-28T23:30:00Z",
});

/** A pick whose game is gone: null refs, its lock at 00:00 EDT on 22 October. */
export const GONE_GAME = testMyPick({
  id: 9077,
  nba_game_id: 22600004,
  game_date: "2026-10-22",
  lock_at: "2026-10-22T04:00:00Z",
  side: "home",
  picked_team: null,
  opponent: null,
  points_if_correct: 10,
  model_prob: null,
  status: "void",
  settled_at: "2026-10-26T04:00:00Z",
});

/** One page of `GET /me/picks`. */
export function picksPage(
  picks: MyPickOut[],
  nextBeforeId: number | null = null,
): MyPicksOut {
  return { picks, next_before_id: nextBeforeId };
}

/** No picks at all. */
export const NO_PICKS: MyPicksOut = picksPage([]);

/**
 * The pages a `GET /me/picks` stub answers, by `state` (`"open"`), or by
 * `state` and `before_id` (`"open:9103"`). A query it has no page for answers
 * `NO_PICKS`.
 */
export type MyPicksPages = Record<string, MyPicksOut>;

/** The open tab's two pages and the settled tab's one, newest id first. */
export const MY_PICKS_PAGES: MyPicksPages = {
  open: picksPage(
    [OPEN_BOS_AT_MIA, OPEN_PHX_AT_NYK_TBD, LOCKED_NYK_AT_MIA],
    LOCKED_NYK_AT_MIA.id,
  ),
  [`open:${LOCKED_NYK_AT_MIA.id}`]: picksPage([LOCKED_PHX_AT_BOS]),
  settled: picksPage([WON_BOS_AT_MIA, LOST_PHX_AT_NYK, VOID_PHX_AT_NYK]),
};

/**
 * `GET /predictions/me/picks`: the page `pages` holds for the request's
 * `state` and `before_id`. Like the route (active only), a request without an
 * `Authorization` header answers 401, so a screen that reads it unsigned
 * shows no picks.
 */
export function myPicksAre(
  pages: MyPicksPages = MY_PICKS_PAGES,
): PredictionsStub {
  return predictionsStub("get", "*/predictions/me/picks", (request) => {
    if (request.authorization === null)
      return HttpResponse.json(
        { detail: "Not authenticated" },
        { status: 401 },
      );
    const state = request.query.get("state") ?? "";
    const beforeId = request.query.get("before_id");
    const key = beforeId === null ? state : `${state}:${beforeId}`;
    return HttpResponse.json<MyPicksOut>(pages[key] ?? NO_PICKS);
  });
}

/** A season's record: settled picks only (0x09 "Reads"). */
export function testRecord(
  overrides: Partial<PickRecordOut> = {},
): PickRecordOut {
  return {
    won: 38,
    lost: 21,
    voided: 2,
    points: 412,
    accuracy: 0.6441,
    vs_model: { won: 38, lost: 21, model_won: 35, model_lost: 24 },
    ...overrides,
  };
}

/** `GET /predictions/users/{user_id}/record`: `record` for every user. */
export function recordIs(
  record: PickRecordOut = testRecord(),
): PredictionsStub {
  return predictionsStub("get", "*/predictions/users/:user_id/record", () =>
    HttpResponse.json<PickRecordOut>(record),
  );
}

/** The `{user_id}` of a recorded record read, from its path. */
export function recordUserId(path: string): number {
  const match = /\/predictions\/users\/(\d+)\/record$/.exec(path);
  if (match === null) throw new Error(`not a record read: ${path}`);
  return Number(match[1]);
}

export interface TeamsReads {
  handler: RequestHandler;
  /** One entry per `GET /events/teams`. */
  readonly requests: string[];
}

/** `GET /events/teams`, counted, answering no teams: the picks list makes none. */
export function teamsReads(): TeamsReads {
  const requests: string[] = [];
  return {
    handler: http.get("*/events/teams", ({ request }) => {
      requests.push(request.url);
      return HttpResponse.json([]);
    }),
    requests,
  };
}

/**
 * The text a reader hears: `aria-hidden` subtrees (a `TeamIcon` beside its
 * abbreviation) left out, whitespace collapsed.
 */
export function spokenText(element: Element): string {
  const clone = element.cloneNode(true) as Element;
  clone
    .querySelectorAll('[aria-hidden="true"]')
    .forEach((hidden) => hidden.remove());
  return (clone.textContent ?? "").replace(/\s+/g, " ").trim();
}

/**
 * Every element under `root` whose `spokenText` is `text`, innermost only: an
 * ancestor that says the same and nothing else is left out.
 */
export function elementsSaying(root: ParentNode, text: string): HTMLElement[] {
  const matching = [...root.querySelectorAll<HTMLElement>("*")].filter(
    (element) => spokenText(element) === text,
  );
  return matching.filter(
    (element) =>
      !matching.some((other) => other !== element && element.contains(other)),
  );
}

/**
 * The text a sighted reader sees: `.visually-hidden` subtrees
 * (`components/ui/VisuallyHidden`) left out, whitespace collapsed.
 */
export function visibleText(element: Element): string {
  const clone = element.cloneNode(true) as Element;
  clone
    .querySelectorAll(".visually-hidden")
    .forEach((hidden) => hidden.remove());
  return (clone.textContent ?? "").replace(/\s+/g, " ").trim();
}

/** Fix `Date` at `iso`, timers still running (undo with `vi.useRealTimers()`). */
export function clockAt(iso: string): void {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(iso));
}

/**
 * Run the process in `zone` until the returned function is called, so a date
 * read in the process's zone (west of Greenwich: the day before) shows.
 */
export function processZone(zone: string): () => void {
  const before = process.env.TZ;
  process.env.TZ = zone;
  return () => {
    if (before === undefined) delete process.env.TZ;
    else process.env.TZ = before;
  };
}

// --- FRONTEND-068: a pick as compose's address check reads it ---------------

type TeamOut = components["schemas"]["TeamOut"];
type PredictionGameOut = components["schemas"]["PredictionGameOut"];

/**
 * The kit's four teams as `GET /events/teams` answers them, so a summary that
 * names the picked team by `my_pick.picked_team_id` finds "Boston Celtics"
 * under id 2. (`./auth`'s `testTeams()` gives id 2 to the Suns: a summary
 * read from the wrong list says the wrong team.)
 */
export function pickTeams(): TeamOut[] {
  const of = (
    team: TeamRefOut,
    conference: string,
    division: string,
  ): TeamOut => ({
    ...team,
    nba_team_id: 1610612700 + team.id,
    conference,
    division,
    logo_url: null,
  });
  return [
    of(BOS, "Eastern", "Atlantic"),
    of(MIA, "Eastern", "Southeast"),
    of(NYK, "Eastern", "Atlantic"),
    of(PHX, "Western", "Pacific"),
  ];
}

/**
 * `GET /predictions/games/{nba_game_id}` for `pick`'s game: its `my_pick` the
 * same pick (its id, side, team, value and status), the game's state following
 * the pick's (open, settled, or void). The read carries no teams (ADR 0049
 * item 6), only `picked_team_id`.
 */
export function pickGameOf(
  pick: MyPickOut,
  overrides: Partial<PredictionGameOut> = {},
): PredictionGameOut {
  const other = pick.side === "home" ? "away" : "home";
  return testPredictionGame({
    nba_game_id: pick.nba_game_id,
    season: pick.season,
    lock_at: pick.lock_at,
    state:
      pick.status === "open"
        ? "open"
        : pick.status === "void"
          ? "void"
          : "settled",
    points_if_correct: {
      [pick.side]: pick.points_if_correct,
      [other]: 10,
    } as PredictionGameOut["points_if_correct"],
    my_pick: testPick({
      id: pick.id,
      nba_game_id: pick.nba_game_id,
      season: pick.season,
      game_date: pick.game_date,
      side: pick.side,
      picked_team_id: pick.picked_team?.id ?? 0,
      status: pick.status,
      model_prob: pick.model_prob,
      points_if_correct: pick.points_if_correct,
      settled_at: pick.settled_at,
    }),
    ...overrides,
  });
}

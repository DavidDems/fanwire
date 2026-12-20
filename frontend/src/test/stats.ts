import { HttpResponse, http, type RequestHandler } from "msw";

import type { components } from "../api/schema";

import type { GetResponseBody } from "./server";

/**
 * The stats unit's network kit (`FRONTEND-009`): fixtures and msw handler
 * factories for the seasons API (`EVENTS-007`), the players API (`EVENTS-006`)
 * and the season's game list (`GET /events/games?season=`, `EVENTS-005`), as
 * [[0x02c-events-routes]] "Players" and "Seasons" describe them.
 *
 * Everything is typed against the generated schema, so a fixture that drifts
 * from `backend/openapi.json` is a typecheck failure. Nothing here mocks
 * `apiClient` or `fetch`.
 *
 * **Paging.** `GET /events/games`, `GET /events/players` and
 * `GET /events/players/{id}/games` answer bare lists, with no `next_offset`.
 * The stubs here slice a fixed list by `offset` and `limit`, defaulting
 * `limit` to the API's own default (50, 20 and 50), so a page that comes back
 * full is the only sign that another may follow. Every stub records the path
 * parameters and the query string of every request it answered, so a test can
 * read exactly what was asked.
 *
 * The teams are six, in name order as `GET /events/teams` might send them.
 * Their ids keep `testTeams()`'s two (1 Toronto Raptors, 2 Phoenix Suns), so
 * a component that also reads the shared teams fixture sees the same names.
 */

export type TeamOut = components["schemas"]["TeamOut"];
export type TeamRefOut = components["schemas"]["TeamRefOut"];
export type GameOut = components["schemas"]["GameOut"];
export type ChampionOut = components["schemas"]["ChampionOut"];
export type StandingsOut = components["schemas"]["StandingsOut"];
export type StandingRowOut = components["schemas"]["StandingRowOut"];
export type LeadersOut = components["schemas"]["LeadersOut"];
export type LeaderOut = components["schemas"]["LeaderOut"];
export type TeamSeasonOut = components["schemas"]["TeamSeasonOut"];
export type TeamSeasonGameOut = components["schemas"]["TeamSeasonGameOut"];
export type PlayerListItemOut = components["schemas"]["PlayerListItemOut"];
export type PlayerDetailOut = components["schemas"]["PlayerDetailOut"];
export type PlayerGameOut = components["schemas"]["PlayerGameOut"];
export type StatLineOut = components["schemas"]["StatLineOut"];
export type SeasonLineOut = components["schemas"]["SeasonLineOut"];
export type LeaderStat = LeadersOut["stat"];

// ---------------------------------------------------------------- teams

function team(
  id: number,
  name: string,
  abbreviation: string,
  conference: string,
  division: string,
): TeamOut {
  return {
    id,
    nba_team_id: 1610612700 + id,
    name,
    abbreviation,
    conference,
    division,
    logo_url: null,
  };
}

export const RAPTORS = team(1, "Toronto Raptors", "TOR", "Eastern", "Atlantic");
export const SUNS = team(2, "Phoenix Suns", "PHX", "Western", "Pacific");
export const CELTICS = team(3, "Boston Celtics", "BOS", "Eastern", "Atlantic");
export const MAVERICKS = team(
  4,
  "Dallas Mavericks",
  "DAL",
  "Western",
  "Southwest",
);
export const NUGGETS = team(5, "Denver Nuggets", "DEN", "Western", "Northwest");
export const NETS = team(6, "Brooklyn Nets", "BKN", "Eastern", "Atlantic");

/** Six teams, in name order. */
export function statsTeams(): TeamOut[] {
  return [CELTICS, NETS, MAVERICKS, NUGGETS, SUNS, RAPTORS];
}

export function ref(t: TeamOut): TeamRefOut {
  return { id: t.id, name: t.name, abbreviation: t.abbreviation };
}

export function teamById(id: number): TeamOut {
  const found = statsTeams().find((t) => t.id === id);
  if (found === undefined) throw new Error(`no stats team ${id}`);
  return found;
}

// -------------------------------------------------------------- seasons

/** Newest first, as the API sends them. */
export const TEST_SEASON_LIST = ["2024-25", "2023-24", "2022-23"];
export const NEWEST_SEASON = TEST_SEASON_LIST[0];

/** 2023-24: Boston over Dallas, 4-1. */
export function testChampion(season = "2023-24"): ChampionOut {
  return {
    season,
    champion: ref(CELTICS),
    runner_up: ref(MAVERICKS),
    result: "4-1",
  };
}

/** A season without a champion yet: the same shape, nulls, in a 200. */
export function noChampion(season: string): ChampionOut {
  return { season, champion: null, runner_up: null, result: null };
}

export const TIE_BREAK =
  "Win percentage, then wins, then team name (NBA tie-breakers not applied)";

function row(
  t: TeamOut,
  wins: number,
  losses: number,
  gamesBehind: number,
  home: [number, number],
  away: [number, number],
): StandingRowOut {
  return {
    team: ref(t),
    wins,
    losses,
    win_pct: Math.round((wins / (wins + losses)) * 1000) / 1000,
    games_behind: gamesBehind,
    home_wins: home[0],
    home_losses: home[1],
    away_wins: away[0],
    away_losses: away[1],
  };
}

/**
 * Two conferences, by name, then divisions by name, as the API sends them.
 *
 * The West's three divisions, in division order, hold Denver (57-25), Phoenix
 * (49-33) and Dallas (50-32): **not** the conference order, which is Denver,
 * Dallas, Phoenix. One table per conference must list its teams in the
 * conference's order (the tie-break rule), so a table that just concatenated
 * the divisions shows Phoenix above Dallas.
 */
export function testStandings(season = "2023-24"): StandingsOut {
  return {
    season,
    tie_break: TIE_BREAK,
    conferences: [
      {
        conference: "Eastern",
        divisions: [
          {
            division: "Atlantic",
            teams: [
              row(CELTICS, 64, 18, 0, [37, 4], [27, 14]),
              row(NETS, 32, 50, 32, [18, 23], [14, 27]),
              row(RAPTORS, 25, 57, 39, [16, 25], [9, 32]),
            ],
          },
        ],
      },
      {
        conference: "Western",
        divisions: [
          {
            division: "Northwest",
            teams: [row(NUGGETS, 57, 25, 0, [33, 8], [24, 17])],
          },
          {
            division: "Pacific",
            teams: [row(SUNS, 49, 33, 8, [25, 16], [24, 17])],
          },
          {
            division: "Southwest",
            teams: [row(MAVERICKS, 50, 32, 7, [25, 16], [25, 16])],
          },
        ],
      },
    ],
  };
}

export const RULE_65 = "65 games (NBA rule from 2023-24)";
export const RULE_70 = "70% of 82 team games, rounded up: 58";

function leader(
  player_id: number,
  first_name: string,
  last_name: string,
  teams: string[],
  games_played: number,
  average: number,
): LeaderOut {
  return { player_id, first_name, last_name, teams, games_played, average };
}

/** The three boards the Seasons tab shows, each with a distinct leader. */
export const TEST_LEADERS: Record<
  "points" | "rebounds" | "assists",
  LeaderOut[]
> = {
  points: [
    leader(1629029, "Luka", "Doncic", ["DAL"], 70, 33.9),
    leader(203507, "Giannis", "Antetokounmpo", ["MIL"], 73, 30.4),
    leader(1628983, "Shai", "Gilgeous-Alexander", ["OKC"], 75, 30.1),
  ],
  rebounds: [
    leader(1627734, "Domantas", "Sabonis", ["SAC"], 82, 13.7),
    leader(203999, "Nikola", "Jokic", ["DEN"], 79, 12.4),
  ],
  assists: [
    leader(1630169, "Tyrese", "Haliburton", ["IND"], 69, 10.9),
    leader(1627732, "Ben", "Simmons", ["BKN", "PHX"], 66, 6.1),
  ],
};

export function testLeaders(
  season: string,
  stat: LeaderStat,
  rule = RULE_65,
): LeadersOut {
  const board =
    stat === "points" || stat === "rebounds" || stat === "assists"
      ? TEST_LEADERS[stat]
      : [];
  return {
    season,
    stat,
    game_type: "regular",
    rule,
    minimum_games: rule === RULE_65 ? 65 : 58,
    leaders: board,
  };
}

// ---------------------------------------------------------------- games

/**
 * The `index`-th game of a season, newest first: ids 7000 + index, one day
 * apart going back from 15 April, teams rotating through `statsTeams()`.
 */
export function seasonGame(season: string, index: number): GameOut {
  const teams = statsTeams();
  const home = teams[index % teams.length];
  const away = teams[(index + 1) % teams.length];
  const date = new Date(Date.UTC(2025, 3, 15) - index * 86_400_000);
  return {
    id: 7000 + index,
    nba_game_id: 22400000 + index,
    game_type: "regular",
    season,
    date: date.toISOString().slice(0, 19),
    home_team_id: home.id,
    away_team_id: away.id,
    home_score: 100 + (index % 30),
    away_score: 131 - (index % 30),
    venue: null,
  };
}

export function seasonGames(season: string, count: number): GameOut[] {
  return Array.from({ length: count }, (_, index) => seasonGame(season, index));
}

/** One team's 2023-24, from its own side, newest first. */
export function testTeamSeason(
  t: TeamOut = CELTICS,
  season = "2023-24",
): TeamSeasonOut {
  return {
    season,
    team: t,
    record: {
      wins: 64,
      losses: 18,
      home_wins: 37,
      home_losses: 4,
      away_wins: 27,
      away_losses: 14,
    },
    games: [
      {
        game_id: 9101,
        date: "2024-06-17T20:30:00",
        game_type: "playoffs",
        label: "NBA Finals",
        sub_label: "Game 5",
        opponent: ref(MAVERICKS),
        is_home: true,
        team_score: 106,
        opponent_score: 88,
        won: true,
      },
      {
        game_id: 9102,
        date: "2024-03-20T19:30:00",
        game_type: "regular",
        label: null,
        sub_label: null,
        opponent: ref(SUNS),
        is_home: false,
        team_score: 111,
        opponent_score: 117,
        won: false,
      },
      {
        game_id: 9103,
        date: "2024-01-15T19:00:00",
        game_type: "regular",
        label: null,
        sub_label: null,
        opponent: ref(RAPTORS),
        is_home: true,
        team_score: 126,
        opponent_score: 104,
        won: true,
      },
    ],
  };
}

/** An opponent for `t`'s `index`-th game: the other five teams in turn. */
function opponentFor(t: TeamOut, index: number): TeamRefOut {
  const others = statsTeams().filter((other) => other.id !== t.id);
  return ref(others[index % others.length]);
}

/** A local, naive date-time `days` days before `from` (a `YYYY-MM-DD`). */
function daysBefore(from: string, days: number): string {
  const [year, month, day] = from.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day) - days * 86_400_000);
  return `${date.toISOString().slice(0, 10)}T19:30:00`;
}

/** A played regular-season game: won when `index` is even, 110–100 or 100–110. */
function playedGame(
  t: TeamOut,
  index: number,
  game_id: number,
  date: string,
): TeamSeasonGameOut {
  const won = index % 2 === 0;
  return {
    game_id,
    date,
    game_type: "regular",
    label: null,
    sub_label: null,
    opponent: opponentFor(t, index),
    is_home: index % 2 === 1,
    team_score: won ? 110 : 100,
    opponent_score: won ? 100 : 110,
    won,
  };
}

/**
 * FRONTEND-070 (F6): a season in progress, 24 games, newest first as the API
 * sends them (ids 9300 + index):
 *
 * - 0 and 1 are scheduled (0–0, `won: false`), on 9 and 6 December 2024;
 * - 2 is an Emirates NBA Cup group game, Tuesday 3 December, lost 98–107: a
 *   regular game **with** a label ("Emirates NBA Cup", "East Group B");
 * - 3 is Sunday 1 December, regular, no label;
 * - 4 is Friday 29 November, `game_type` "playoffs" with **no** label (it is
 *   there for the label rule: a type other than regular is named);
 * - 5 and 6 are 27 and 25 November, regular, no label;
 * - 7 to 23 are regular, every other day back from 23 November.
 *
 * So the five most recent played games are 2 to 6, and "Show all" lists 24.
 */
export function inProgressTeamSeason(
  t: TeamOut = CELTICS,
  season = "2024-25",
): TeamSeasonOut {
  const unplayed = (index: number, date: string): TeamSeasonGameOut => ({
    ...playedGame(t, index, 9300 + index, date),
    team_score: 0,
    opponent_score: 0,
    won: false,
  });
  const games: TeamSeasonGameOut[] = [
    unplayed(0, "2024-12-09T19:30:00"),
    unplayed(1, "2024-12-06T19:30:00"),
    {
      ...playedGame(t, 2, 9302, "2024-12-03T19:30:00"),
      label: "Emirates NBA Cup",
      sub_label: "East Group B",
      team_score: 98,
      opponent_score: 107,
      won: false,
    },
    playedGame(t, 3, 9303, "2024-12-01T19:30:00"),
    {
      ...playedGame(t, 4, 9304, "2024-11-29T19:30:00"),
      game_type: "playoffs",
    },
    playedGame(t, 5, 9305, "2024-11-27T19:30:00"),
    playedGame(t, 6, 9306, "2024-11-25T19:30:00"),
    ...Array.from({ length: 17 }, (_, offset) =>
      playedGame(
        t,
        7 + offset,
        9307 + offset,
        daysBefore("2024-11-23", offset * 2),
      ),
    ),
  ];
  return {
    season,
    team: t,
    record: {
      wins: 11,
      losses: 11,
      home_wins: 6,
      home_losses: 5,
      away_wins: 5,
      away_losses: 6,
    },
    games,
  };
}

/**
 * FRONTEND-070 (F5): a full 82-game regular season, newest first (ids
 * 9400 + index), one game every other day back from 3 April 2024 to
 * 24 October 2023. Its seven months (October to April) start unevenly: October
 * holds only four games, so November's first game is under 5 % of the way
 * along, and a chart that names every month's first game would crowd them.
 */
export function fullTeamSeason(
  t: TeamOut = CELTICS,
  season = "2023-24",
): TeamSeasonOut {
  const games = Array.from({ length: 82 }, (_, index) =>
    playedGame(t, index, 9400 + index, daysBefore("2024-04-03", index * 2)),
  );
  const wins = games.filter((game) => game.won).length;
  return {
    season,
    team: t,
    record: {
      wins,
      losses: games.length - wins,
      home_wins: 21,
      home_losses: 20,
      away_wins: wins - 21,
      away_losses: games.length - wins - 20,
    },
    games,
  };
}

// -------------------------------------------------------------- players

export function testPlayerListItem(
  overrides: Partial<PlayerListItemOut> = {},
): PlayerListItemOut {
  return {
    id: 2544,
    first_name: "LeBron",
    last_name: "James",
    position: "F",
    jersey: "23",
    first_season: "2003-04",
    last_season: "2024-25",
    latest_team_abbreviation: "LAL",
    ...overrides,
  };
}

/** Every counting stat zero and every average and percentage null. */
export function testStatLine(
  overrides: Partial<StatLineOut> = {},
): StatLineOut {
  return {
    games_played: 0,
    games_started: 0,
    seconds_played: 0,
    points: 0,
    rebounds: 0,
    offensive_rebounds: 0,
    defensive_rebounds: 0,
    assists: 0,
    steals: 0,
    blocks: 0,
    turnovers: 0,
    personal_fouls: 0,
    field_goals_made: 0,
    field_goals_attempted: 0,
    field_goal_pct: null,
    three_pointers_made: 0,
    three_pointers_attempted: 0,
    three_point_pct: null,
    free_throws_made: 0,
    free_throws_attempted: 0,
    free_throw_pct: null,
    points_per_game: null,
    rebounds_per_game: null,
    assists_per_game: null,
    steals_per_game: null,
    blocks_per_game: null,
    turnovers_per_game: null,
    three_pointers_made_per_game: null,
    minutes_per_game: null,
    plus_minus: null,
    plus_minus_games: 0,
    ...overrides,
  };
}

export function testSeasonLine(
  overrides: Partial<SeasonLineOut> = {},
): SeasonLineOut {
  return {
    ...testStatLine(),
    season: "2023-24",
    game_type: "regular",
    teams: ["LAL"],
    ...overrides,
  };
}

/**
 * LeBron James, 6'9" (81 inches). Three season lines: 2023-24 regular and
 * playoffs (two rows of one season, told apart by their figures), and a
 * two-team 2003-04 whose teams are in the order first played, MIA then CLE.
 */
export function testPlayerDetail(
  overrides: Partial<PlayerDetailOut> = {},
): PlayerDetailOut {
  return {
    id: 2544,
    first_name: "LeBron",
    last_name: "James",
    position: "F",
    jersey: "23",
    height_inches: 81,
    weight_lbs: 250,
    birth_date: "1984-12-30",
    country: "USA",
    school: "St. Vincent-St. Mary HS",
    draft_year: 2003,
    draft_round: 1,
    draft_number: 1,
    first_season: "2003-04",
    last_season: "2024-25",
    career_regular: testStatLine({
      games_played: 1492,
      games_started: 1491,
      points_per_game: 27.1,
      rebounds_per_game: 7.5,
      assists_per_game: 7.4,
      minutes_per_game: 37.9,
      field_goal_pct: 0.506,
      three_point_pct: 0.348,
      free_throw_pct: 0.736,
    }),
    career_playoffs: testStatLine({
      games_played: 287,
      games_started: 287,
      points_per_game: 28.4,
      rebounds_per_game: 9.0,
      assists_per_game: 7.2,
      minutes_per_game: 41.9,
      field_goal_pct: 0.495,
      three_point_pct: 0.331,
      free_throw_pct: 0.741,
    }),
    seasons: [
      testSeasonLine({
        season: "2023-24",
        game_type: "regular",
        teams: ["LAL"],
        games_played: 71,
        games_started: 71,
        minutes_per_game: 35.3,
        points_per_game: 25.7,
        rebounds_per_game: 7.3,
        assists_per_game: 8.3,
        steals_per_game: 1.3,
        blocks_per_game: 0.5,
        field_goal_pct: 0.54,
        three_point_pct: 0.41,
        free_throw_pct: 0.75,
      }),
      testSeasonLine({
        season: "2023-24",
        game_type: "playoffs",
        teams: ["LAL"],
        games_played: 5,
        games_started: 5,
        minutes_per_game: 40.8,
        points_per_game: 27.8,
        rebounds_per_game: 6.6,
        assists_per_game: 8.8,
        steals_per_game: 1.2,
        blocks_per_game: 1.0,
        field_goal_pct: 0.566,
        three_point_pct: 0.385,
        free_throw_pct: 0.739,
      }),
      testSeasonLine({
        season: "2003-04",
        game_type: "regular",
        teams: ["MIA", "CLE"],
        games_played: 79,
        games_started: 79,
        minutes_per_game: 39.5,
        points_per_game: 20.9,
        rebounds_per_game: 5.5,
        assists_per_game: 5.9,
        steals_per_game: 1.6,
        blocks_per_game: 0.7,
        field_goal_pct: 0.417,
        three_point_pct: 0.29,
        free_throw_pct: 0.754,
      }),
    ],
    ...overrides,
  };
}

/**
 * A player the API knows almost nothing about: every attribute null, 6'0"
 * (72 inches) the one exception, no seasons and two zero career lines.
 */
export function sparsePlayerDetail(): PlayerDetailOut {
  return testPlayerDetail({
    id: 77,
    first_name: "Test",
    last_name: "Rookie",
    position: null,
    jersey: null,
    height_inches: 72,
    weight_lbs: null,
    birth_date: null,
    country: null,
    school: null,
    draft_year: null,
    draft_round: null,
    draft_number: null,
    first_season: null,
    last_season: null,
    career_regular: testStatLine(),
    career_playoffs: testStatLine(),
    seasons: [],
  });
}

/** One row of a game log: the `index`-th newest game, ids 8000 + index. */
export function playerGame(
  index: number,
  overrides: Partial<PlayerGameOut> = {},
): PlayerGameOut {
  const date = new Date(Date.UTC(2025, 3, 13) - index * 2 * 86_400_000);
  return {
    game_id: 8000 + index,
    date: date.toISOString().slice(0, 19),
    season: "2024-25",
    game_type: "regular",
    label: null,
    team: { id: 14, name: "Los Angeles Lakers", abbreviation: "LAL" },
    opponent: ref(SUNS),
    is_home: index % 2 === 0,
    team_score: 110 + (index % 9),
    opponent_score: 100 + (index % 13),
    starter: true,
    starting_position: "F",
    seconds_played: 2100 + index,
    points: 20 + (index % 15),
    rebounds: 7,
    offensive_rebounds: 1,
    defensive_rebounds: 6,
    assists: 8,
    steals: 1,
    blocks: 1,
    turnovers: 3,
    personal_fouls: 2,
    plus_minus: 5,
    field_goals_made: 9,
    field_goals_attempted: 17,
    field_goal_pct: 0.529,
    three_pointers_made: 2,
    three_pointers_attempted: 6,
    three_point_pct: 0.333,
    free_throws_made: 4,
    free_throws_attempted: 5,
    free_throw_pct: 0.8,
    dnp_reason: null,
    ...overrides,
  };
}

/** A did-not-play row: no minutes, every count zero, a reason. */
export function dnpGame(index: number, reason: string | null): PlayerGameOut {
  return playerGame(index, {
    starter: false,
    starting_position: null,
    seconds_played: null,
    points: 0,
    rebounds: 0,
    offensive_rebounds: 0,
    defensive_rebounds: 0,
    assists: 0,
    steals: 0,
    blocks: 0,
    turnovers: 0,
    personal_fouls: 0,
    plus_minus: 0,
    field_goals_made: 0,
    field_goals_attempted: 0,
    field_goal_pct: null,
    three_pointers_made: 0,
    three_pointers_attempted: 0,
    three_point_pct: null,
    free_throws_made: 0,
    free_throws_attempted: 0,
    free_throw_pct: null,
    dnp_reason: reason,
  });
}

export function playerGames(count: number): PlayerGameOut[] {
  return Array.from({ length: count }, (_, index) => playerGame(index));
}

// ---------------------------------------------------------------- stubs

export interface RecordedRequest {
  /** The route's named path parameters, as strings (msw's wildcard "0" left out). */
  path: Record<string, string>;
  query: URLSearchParams;
}

export interface Stub {
  handler: RequestHandler;
  /** Every request answered, in order. */
  readonly requests: RecordedRequest[];
  /** Answer everything from here on with a 500. */
  fail(): void;
}

/**
 * A GET stub: `answer` returns the body, or `null` for a 404. Requests are
 * recorded before answering, so a failed one is still observable as sent.
 * Exported for the other stats kits (`test/records.ts`, `FRONTEND-019`).
 */
export function stub(
  path: string,
  answer: (request: RecordedRequest) => unknown,
): Stub {
  const requests: RecordedRequest[] = [];
  let failing = false;
  return {
    handler: http.get(path, ({ request, params }) => {
      const recorded: RecordedRequest = {
        // The leading `*` of every stub's path is a wildcard msw also reports,
        // as the numbered parameter "0" (the origin and `/api`): not a path
        // parameter of the route, so it is left out.
        path: Object.fromEntries(
          Object.entries(params)
            .filter(([key]) => !/^\d+$/.test(key))
            .map(([key, value]) => [key, String(value)]),
        ),
        query: new URL(request.url).searchParams,
      };
      requests.push(recorded);
      if (failing)
        return HttpResponse.json(
          { detail: "Internal Server Error" },
          { status: 500 },
        );
      const body = answer(recorded);
      if (body === null)
        return HttpResponse.json({ detail: "Not Found" }, { status: 404 });
      return HttpResponse.json(body as object);
    }),
    requests,
    fail(): void {
      failing = true;
    },
  };
}

/** The offset a request asked for: absent is 0. */
export function offsetOf(query: URLSearchParams): number {
  const raw = query.get("offset");
  return raw === null ? 0 : Number(raw);
}

/** The limit a request asked for, or the API's default when absent. */
export function limitOf(query: URLSearchParams, fallback: number): number {
  const raw = query.get("limit");
  return raw === null ? fallback : Number(raw);
}

function page<T>(items: T[], query: URLSearchParams, fallback: number): T[] {
  const offset = offsetOf(query);
  return items.slice(offset, offset + limitOf(query, fallback));
}

/** `GET /events/seasons` → the list, newest first. */
export function seasonsStub(seasons: string[] = TEST_SEASON_LIST): Stub {
  return stub("*/events/seasons", () => seasons);
}

/** `GET /events/seasons/{season}/champion` → by season; no champion for any other known one. */
export function championStub(
  bySeason: Record<string, ChampionOut> = { "2023-24": testChampion() },
): Stub {
  return stub("*/events/seasons/:season/champion", ({ path }) => {
    return bySeason[path.season] ?? noChampion(path.season);
  });
}

/** `GET /events/seasons/{season}/standings` → `testStandings` for any season. */
export function standingsStub(
  answer: (season: string) => StandingsOut | null = (season) =>
    testStandings(season),
): Stub {
  return stub("*/events/seasons/:season/standings", ({ path }) =>
    answer(path.season),
  );
}

/** `GET /events/seasons/{season}/leaders?stat=` → `testLeaders`, with `rules[season]` when given. */
export function leadersStub(rules: Record<string, string> = {}): Stub {
  return stub("*/events/seasons/:season/leaders", ({ path, query }) => {
    const stat = (query.get("stat") ?? "points") as LeaderStat;
    return testLeaders(path.season, stat, rules[path.season] ?? RULE_65);
  });
}

/**
 * `GET /events/games` → that season's games, sliced by `offset` and `limit`
 * (default 50). A request with no `season` gets `[]`.
 */
export function seasonGamesStub(
  bySeason: Record<string, GameOut[]> = {},
): Stub {
  return stub("*/events/games", ({ query }) => {
    const season = query.get("season");
    return season === null ? [] : page(bySeason[season] ?? [], query, 50);
  });
}

/** `GET /events/teams/{team_id}/seasons/{season}` → `testTeamSeason`, for a known team. */
export function teamSeasonStub(
  answer: (teamId: number, season: string) => TeamSeasonOut | null = (
    teamId,
    season,
  ) => {
    const found = statsTeams().find((t) => t.id === teamId);
    return found === undefined ? null : testTeamSeason(found, season);
  },
): Stub {
  return stub("*/events/teams/:team_id/seasons/:season", ({ path }) =>
    answer(Number(path.team_id), path.season),
  );
}

/**
 * `GET /events/players?q=` → `answer(q)`, sliced by `offset` and `limit`
 * (default 20).
 */
export function playersStub(
  answer: (q: string | null) => PlayerListItemOut[] = () => [],
): Stub {
  return stub("*/events/players", ({ query }) =>
    page(answer(query.get("q")), query, 20),
  );
}

/** `GET /events/players/{player_id}` → the player of that id; 404 for any other. */
export function playerDetailStub(
  players: PlayerDetailOut[] = [testPlayerDetail()],
): Stub {
  const byId = new Map(players.map((p) => [p.id, p]));
  return stub(
    "*/events/players/:player_id",
    ({ path }) => byId.get(Number(path.player_id)) ?? null,
  );
}

/**
 * `GET /events/players/{player_id}/games` → that player's log, sliced by
 * `offset` and `limit` (default 50); 404 for a player not given.
 */
export function playerGamesStub(
  byPlayer: Record<number, PlayerGameOut[]> = { 2544: [] },
): Stub {
  return stub("*/events/players/:player_id/games", ({ path, query }) => {
    const log = byPlayer[Number(path.player_id)];
    return log === undefined ? null : page(log, query, 50);
  });
}

// ------------------------------------- the player page's season (FRONTEND-073)

/**
 * `GET /events/players/{player_id}/seasons/{season}/ranks`'s body: the
 * player's regular-season PTS, REB and AST per game and FG% (a 0-1 fraction),
 * each with its competition rank among the season's qualified players, or a
 * null rank when the player does not qualify ([[0x02c-events-routes]]).
 */
export type PlayerSeasonRanksOut =
  components["schemas"]["PlayerSeasonRanksOut"];
export type StatRankOut = components["schemas"]["StatRankOut"];

/** Wednesday 9 December 2026, the player page tests' Eastern day. */
export const PLAYER_TODAY = "2026-12-09";
/** Noon Eastern on `PLAYER_TODAY` (EST, UTC-5). */
export const PLAYER_NOON = "2026-12-09T17:00:00Z";
/** `seasonKey(PLAYER_TODAY)`: the season an active player's newest line is. */
export const CURRENT_SEASON = "2026-27";
/** The Lakers as a games row's `team` (`playerGame`'s). */
export const PLAYER_TEAM: TeamRefOut = {
  id: 14,
  name: "Los Angeles Lakers",
  abbreviation: "LAL",
};

/** LeBron's career regular line with every column the Stats table shows. */
export function fullCareerRegular(): StatLineOut {
  return testStatLine({
    games_played: 1492,
    games_started: 1491,
    personal_fouls: 2686, // 1.8 a game
    points_per_game: 27.1,
    rebounds_per_game: 7.5,
    assists_per_game: 7.4,
    steals_per_game: 1.5,
    blocks_per_game: 0.7,
    turnovers_per_game: 3.5,
    minutes_per_game: 37.9,
    field_goal_pct: 0.506,
    three_point_pct: 0.348,
    free_throw_pct: 0.736,
  });
}

/** The active player's 2026-27 regular line: 20 games. */
export function currentRegularLine(
  overrides: Partial<SeasonLineOut> = {},
): SeasonLineOut {
  return testSeasonLine({
    season: CURRENT_SEASON,
    game_type: "regular",
    teams: ["LAL"],
    games_played: 20,
    games_started: 20,
    personal_fouls: 34, // 1.7 a game
    minutes_per_game: 34.6,
    points_per_game: 24.4,
    rebounds_per_game: 8.1,
    assists_per_game: 9.2,
    steals_per_game: 1.1,
    blocks_per_game: 0.6,
    turnovers_per_game: 3.4,
    field_goal_pct: 0.536,
    three_point_pct: 0.391,
    free_throw_pct: 0.836,
    ...overrides,
  });
}

/**
 * LeBron, active: his newest regular line is `CURRENT_SEASON`'s (listed
 * last, so a page that takes the first line as the newest is wrong), after
 * the 2023-24 and 2003-04 lines of `testPlayerDetail`.
 */
export function activePlayerDetail(
  overrides: Partial<PlayerDetailOut> = {},
): PlayerDetailOut {
  const base = testPlayerDetail();
  return testPlayerDetail({
    last_season: CURRENT_SEASON,
    career_regular: fullCareerRegular(),
    seasons: [...base.seasons, currentRegularLine()],
    ...overrides,
  });
}

/**
 * The active player's first page, newest first: eight 2026-27 games two days
 * apart from Tue 8 Dec, the third (index 2, Fri 4 Dec) a did-not-play. The
 * six newest played are indices 0, 1, 3, 4, 5 and 6; index 7 (Tue 24 Nov)
 * is the seventh. Index 0 is a home win with 33 PTS, 10 REB and 3 AST; index
 * 1 an away loss.
 */
export function activePlayerGames(): PlayerGameOut[] {
  return Array.from({ length: 8 }, (_, index) => {
    const date = new Date(Date.UTC(2026, 11, 8) - index * 2 * 86_400_000);
    const common = {
      game_id: 8100 + index,
      date: `${date.toISOString().slice(0, 10)}T19:30:00`,
      season: CURRENT_SEASON,
      team: PLAYER_TEAM,
    };
    if (index === 2) return { ...dnpGame(index, "Rest"), ...common };
    if (index === 0)
      return playerGame(index, {
        ...common,
        is_home: true,
        team_score: 118,
        opponent_score: 104,
        points: 33,
        rebounds: 10,
        assists: 3,
      });
    if (index === 1)
      return playerGame(index, {
        ...common,
        is_home: false,
        team_score: 99,
        opponent_score: 107,
      });
    return playerGame(index, common);
  });
}

/** The season card's ranks: PTS 6th, REB 22nd, AST 13th, FG% unranked. */
export function testPlayerRanks(
  overrides: Partial<PlayerSeasonRanksOut> = {},
): PlayerSeasonRanksOut {
  return {
    season: CURRENT_SEASON,
    points: { value: 24.4, rank: 6 },
    rebounds: { value: 8.1, rank: 22 },
    assists: { value: 9.2, rank: 13 },
    field_goal_pct: { value: 0.536, rank: null },
    ...overrides,
  };
}

/**
 * `GET /events/players/{player_id}/seasons/{season}/ranks` → `answer`, or a
 * 404 for `null`. The default answers 404 for everyone, so a page that asks
 * no test about ranks meets no unhandled request.
 */
export function playerRanksStub(
  answer: (
    playerId: number,
    season: string,
  ) => PlayerSeasonRanksOut | null = () => null,
): Stub {
  return stub("*/events/players/:player_id/seasons/:season/ranks", ({ path }) =>
    answer(Number(path.player_id), path.season),
  );
}

/**
 * Every read the stats and player routes make on mount, answered quietly,
 * for the shell's own sweeps (`arrangeVisitor`). A test that asserts on any
 * of them passes its own stubs to `renderAppAt`, which installs them after
 * these, so they win.
 */
export function statsDefaults(): RequestHandler[] {
  return [
    seasonsStub().handler,
    championStub().handler,
    standingsStub().handler,
    leadersStub().handler,
    seasonGamesStub().handler,
    teamSeasonStub().handler,
    playersStub().handler,
    playerDetailStub().handler,
    playerGamesStub().handler,
    playerRanksStub().handler,
  ];
}

// ------------------------------------------------------- ratings (FRONTEND-080, 083)

/**
 * `GET /ratings/teams?season=`'s body (RATINGS-004): each team's Fanwire
 * Rating after the season, whole numbers, ranked.
 */
export type SeasonRatingsOut = GetResponseBody<"/ratings/teams">;

/**
 * Each team's rating in the fixture seasons, by team id. Toronto has none: a
 * team with no rating in the season, whose rating cell reads "–".
 */
export const TEST_RATINGS: Record<number, number> = {
  [CELTICS.id]: 1712,
  [NETS.id]: 1438,
  [NUGGETS.id]: 1655,
  [MAVERICKS.id]: 1590,
  [SUNS.id]: 1547,
};

/** The ratings body for `season`, from `ratings` (by team id), best first. */
export function testRatings(
  season = "2023-24",
  ratings: Record<number, number> = TEST_RATINGS,
): SeasonRatingsOut {
  const teams = new Map(statsTeams().map((t) => [t.id, t]));
  return {
    season,
    items: Object.entries(ratings)
      .map(([teamId, rating]) => ({ teamId: Number(teamId), rating }))
      .sort((a, b) => b.rating - a.rating)
      .map(({ teamId, rating }, index) => ({
        rank: index + 1,
        team_id: teamId,
        name: teams.get(teamId)?.name ?? `Team ${teamId}`,
        abbreviation: teams.get(teamId)?.abbreviation ?? "TBD",
        rating,
        games: 82,
      })),
  };
}

/**
 * `GET /ratings/teams?season=` → `testRatings` for any season. Its recorded
 * requests carry the season as `path.season`, as the old route's did, so a
 * test reads which season was asked. An unknown season is the real route's
 * 422, which the app reads as "no ratings": return `null` for a 404.
 */
export function ratingsStub(
  answer: (season: string) => SeasonRatingsOut | null = (season) =>
    testRatings(season),
): Stub {
  return stub("*/ratings/teams", (request) => {
    const season = request.query.get("season") ?? "";
    request.path = { season };
    return answer(season);
  });
}

// ------------------------------------ the player's stats page (FRONTEND-081)

/**
 * A line's counting totals. `statLineFromTotals` derives everything else from
 * them as the API does: points (`2 × FGM + 3PM + FTM`), rebounds (`OR + DR`),
 * each per-game figure rounded to one place, and each percentage a 0-1
 * fraction to three places (null with no attempt). So a page that reads the
 * API's averages and one that divides the totals by `games_played` show the
 * same figures.
 */
export interface LineTotals {
  games_played: number;
  games_started: number;
  seconds_played: number;
  field_goals_made: number;
  field_goals_attempted: number;
  three_pointers_made: number;
  three_pointers_attempted: number;
  free_throws_made: number;
  free_throws_attempted: number;
  offensive_rebounds: number;
  defensive_rebounds: number;
  assists: number;
  steals: number;
  blocks: number;
  turnovers: number;
  personal_fouls: number;
}

function perGame(total: number, games: number): number | null {
  return games === 0 ? null : Number((total / games).toFixed(1));
}

function fraction(made: number, attempted: number): number | null {
  return attempted === 0 ? null : Number((made / attempted).toFixed(3));
}

export function statLineFromTotals(totals: LineTotals): StatLineOut {
  const games = totals.games_played;
  const points =
    2 * totals.field_goals_made +
    totals.three_pointers_made +
    totals.free_throws_made;
  const rebounds = totals.offensive_rebounds + totals.defensive_rebounds;
  return testStatLine({
    ...totals,
    points,
    rebounds,
    field_goal_pct: fraction(
      totals.field_goals_made,
      totals.field_goals_attempted,
    ),
    three_point_pct: fraction(
      totals.three_pointers_made,
      totals.three_pointers_attempted,
    ),
    free_throw_pct: fraction(
      totals.free_throws_made,
      totals.free_throws_attempted,
    ),
    points_per_game: perGame(points, games),
    rebounds_per_game: perGame(rebounds, games),
    assists_per_game: perGame(totals.assists, games),
    steals_per_game: perGame(totals.steals, games),
    blocks_per_game: perGame(totals.blocks, games),
    turnovers_per_game: perGame(totals.turnovers, games),
    three_pointers_made_per_game: perGame(totals.three_pointers_made, games),
    minutes_per_game: perGame(totals.seconds_played / 60, games),
  });
}

/** The sum of `lines`, field by field. */
function sumTotals(lines: LineTotals[]): LineTotals {
  const keys = Object.keys(lines[0]) as (keyof LineTotals)[];
  return Object.fromEntries(
    keys.map((key) => [key, lines.reduce((sum, line) => sum + line[key], 0)]),
  ) as unknown as LineTotals;
}

/**
 * 2023-24 regular, LAL, 71 games: FG 604–1406 (8.5–19.8 a game, 43.0), 3PT
 * 152–371 (2.1–5.2, 41.0), FT 307–410 (4.3–5.8, 74.9), MIN 35.3, OR 0.9,
 * DR 6.4, REB 7.3, AST 8.3, BLK 0.5, STL 1.3, PF 1.1, TO 3.2, PTS 23.5.
 */
export const STATS_PAGE_2023_24: LineTotals = {
  games_played: 71,
  games_started: 71,
  seconds_played: 150_378,
  field_goals_made: 604,
  field_goals_attempted: 1406,
  three_pointers_made: 152,
  three_pointers_attempted: 371,
  free_throws_made: 307,
  free_throws_attempted: 410,
  offensive_rebounds: 61,
  defensive_rebounds: 457,
  assists: 589,
  steals: 89,
  blocks: 37,
  turnovers: 230,
  personal_fouls: 78,
};

/**
 * 2004-05 regular, CLE, 47 games, no three attempted (a null 3P%): totals
 * FG 397–835 (47.5), 3PT 0–0, FT 150–200 (75.0), OR 47, DR 235, REB 282,
 * AST 282, BLK 33, STL 94, PF 94, TO 141, PTS 944; a game FG 8.4–17.8,
 * 3PT 0.0–0.0, FT 3.2–4.3, MIN 40.0, PTS 20.1.
 */
export const STATS_PAGE_2004_05: LineTotals = {
  games_played: 47,
  games_started: 47,
  seconds_played: 112_800,
  field_goals_made: 397,
  field_goals_attempted: 835,
  three_pointers_made: 0,
  three_pointers_attempted: 0,
  free_throws_made: 150,
  free_throws_attempted: 200,
  offensive_rebounds: 47,
  defensive_rebounds: 235,
  assists: 282,
  steals: 94,
  blocks: 33,
  turnovers: 141,
  personal_fouls: 94,
};

/** 2003-04 regular, 79 games for MIA then CLE (in the order played). */
export const STATS_PAGE_2003_04: LineTotals = {
  games_played: 79,
  games_started: 79,
  seconds_played: 187_230,
  field_goals_made: 622,
  field_goals_attempted: 1492,
  three_pointers_made: 63,
  three_pointers_attempted: 217,
  free_throws_made: 347,
  free_throws_attempted: 460,
  offensive_rebounds: 99,
  defensive_rebounds: 333,
  assists: 465,
  steals: 130,
  blocks: 58,
  turnovers: 273,
  personal_fouls: 149,
};

/** 2023-24 playoffs, LAL, 5 games: totals FG 47–83, PTS 129. */
export const STATS_PAGE_2023_24_PLAYOFFS: LineTotals = {
  games_played: 5,
  games_started: 5,
  seconds_played: 12_240,
  field_goals_made: 47,
  field_goals_attempted: 83,
  three_pointers_made: 10,
  three_pointers_attempted: 26,
  free_throws_made: 25,
  free_throws_attempted: 34,
  offensive_rebounds: 3,
  defensive_rebounds: 30,
  assists: 44,
  steals: 6,
  blocks: 5,
  turnovers: 17,
  personal_fouls: 9,
};

/** 2005-06 playoffs, CLE, 13 games: a game FG 10.2–21.5, PTS 31.5. */
export const STATS_PAGE_2005_06_PLAYOFFS: LineTotals = {
  games_played: 13,
  games_started: 13,
  seconds_played: 36_270,
  field_goals_made: 133,
  field_goals_attempted: 279,
  three_pointers_made: 26,
  three_pointers_attempted: 78,
  free_throws_made: 118,
  free_throws_attempted: 159,
  offensive_rebounds: 18,
  defensive_rebounds: 99,
  assists: 76,
  steals: 18,
  blocks: 9,
  turnovers: 43,
  personal_fouls: 39,
};

/**
 * LeBron for the stats page: three regular lines and two playoff lines, sent
 * as the API sends them, newest season first (a season's regular line before
 * its playoff line), with careers that are the sums of their lines. Career
 * regular: 197 games, a game FG 8.2–18.9 (43.5), 3PT 1.1–3.0 (36.6), FT
 * 4.1–5.4 (75.1), MIN 38.1, PTS 21.6; totals 3PT 215–588, OR 207, BLK 128,
 * STL 313, PF 321, TO 644. Career playoffs: 18 games, a game FG 10.0–20.1;
 * totals FG 180–362, PTS 539.
 */
export function statsPagePlayerDetail(
  overrides: Partial<PlayerDetailOut> = {},
): PlayerDetailOut {
  return testPlayerDetail({
    career_regular: statLineFromTotals(
      sumTotals([STATS_PAGE_2023_24, STATS_PAGE_2004_05, STATS_PAGE_2003_04]),
    ),
    career_playoffs: statLineFromTotals(
      sumTotals([STATS_PAGE_2023_24_PLAYOFFS, STATS_PAGE_2005_06_PLAYOFFS]),
    ),
    seasons: [
      {
        ...statLineFromTotals(STATS_PAGE_2023_24),
        season: "2023-24",
        game_type: "regular",
        teams: ["LAL"],
      },
      {
        ...statLineFromTotals(STATS_PAGE_2023_24_PLAYOFFS),
        season: "2023-24",
        game_type: "playoffs",
        teams: ["LAL"],
      },
      {
        ...statLineFromTotals(STATS_PAGE_2005_06_PLAYOFFS),
        season: "2005-06",
        game_type: "playoffs",
        teams: ["CLE"],
      },
      {
        ...statLineFromTotals(STATS_PAGE_2004_05),
        season: "2004-05",
        game_type: "regular",
        teams: ["CLE"],
      },
      {
        ...statLineFromTotals(STATS_PAGE_2003_04),
        season: "2003-04",
        game_type: "regular",
        teams: ["MIA", "CLE"],
      },
    ],
    ...overrides,
  });
}

/** `statsPagePlayerDetail` with no playoff line and a zero playoff career. */
export function noPlayoffsPlayerDetail(): PlayerDetailOut {
  const base = statsPagePlayerDetail();
  return {
    ...base,
    career_playoffs: testStatLine(),
    seasons: base.seasons.filter((line) => line.game_type === "regular"),
  };
}

// ------------------------------------------- an older season (FRONTEND-082)

/** The era's names, as the API returns them for 1985-86 (ADR 0058). */
export const ERA_SEASON = "1985-86";
export const SEATTLE = team(
  7,
  "Seattle SuperSonics",
  "SEA",
  "Western",
  "Midwest",
);
export const ERA_LAKERS = team(
  8,
  "Los Angeles Lakers",
  "LAL",
  "Western",
  "Pacific",
);

/** The 1985-86 teams: Seattle and the Lakers. */
export function eraTeams(): TeamOut[] {
  return [ERA_LAKERS, SEATTLE];
}

/** 1985-86 standings: the Lakers 62-20, Seattle 31-51, both West. */
export function eraStandings(): StandingsOut {
  return {
    season: ERA_SEASON,
    tie_break: TIE_BREAK,
    conferences: [
      {
        conference: "Western",
        divisions: [
          {
            division: "Pacific",
            teams: [row(ERA_LAKERS, 62, 20, 0, [36, 5], [26, 15])],
          },
          {
            division: "Midwest",
            teams: [row(SEATTLE, 31, 51, 31, [21, 20], [10, 31])],
          },
        ],
      },
    ],
  };
}

/** Seattle's 1985-86: two games against the Lakers, newest first. */
export function eraTeamSeason(): TeamSeasonOut {
  return {
    season: ERA_SEASON,
    team: SEATTLE,
    record: {
      wins: 31,
      losses: 51,
      home_wins: 21,
      home_losses: 20,
      away_wins: 10,
      away_losses: 31,
    },
    games: [
      {
        game_id: 8501,
        date: "1986-03-02T19:30:00",
        game_type: "regular",
        label: null,
        sub_label: null,
        opponent: ref(ERA_LAKERS),
        is_home: true,
        team_score: 104,
        opponent_score: 99,
        won: true,
      },
      {
        game_id: 8502,
        date: "1986-01-10T19:30:00",
        game_type: "regular",
        label: null,
        sub_label: null,
        opponent: ref(ERA_LAKERS),
        is_home: false,
        team_score: 95,
        opponent_score: 110,
        won: false,
      },
    ],
  };
}

/** A season with no team rated: the ratings read answers 200 with no team. */
export function emptyRatings(season = ERA_SEASON): SeasonRatingsOut {
  return { season, items: [] };
}

/**
 * FRONTEND-082: one team id with two identities. Today's teams list
 * (`GET /events/teams`) names id 18 "Oklahoma City Thunder" (OKC); the
 * 1985-86 team season for the same id says "Seattle SuperSonics" (SEA).
 */
export const OKC_TODAY = team(
  18,
  "Oklahoma City Thunder",
  "OKC",
  "Western",
  "Northwest",
);
export const SEATTLE_ERA_ID18 = team(
  18,
  "Seattle SuperSonics",
  "SEA",
  "Western",
  "Midwest",
);

/** The teams list as it stands today: id 18 is the Thunder, with the era's Lakers. */
export function eraTeamsToday(): TeamOut[] {
  return [ERA_LAKERS, OKC_TODAY];
}

/** `eraTeamSeason()` for id 18: its `team` is the era identity, not today's. */
export function eraTeamSeasonId18(): TeamSeasonOut {
  return { ...eraTeamSeason(), team: SEATTLE_ERA_ID18 };
}

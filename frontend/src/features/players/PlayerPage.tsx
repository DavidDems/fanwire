import { useQuery } from "@tanstack/react-query";
import { format, parseISO } from "date-fns";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";

import type { ScheduleGameOut } from "../../api/schedule";
import { offersMemberLinks, useAccount } from "../../auth/account";
import { Card } from "../../components/ui/Card";
import { SquarePenIcon } from "../../components/ui/icons";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { StatusLine } from "../../components/ui/StatusLine";
import { TeamIcon } from "../../components/ui/TeamIcon";
import { VisuallyHidden } from "../../components/ui/VisuallyHidden";
import { formatAverage, formatHeight, teamShortName } from "../../lib/format";
import { easternInstant, easternToday, seasonKey } from "../../lib/season";
import {
  useComposeLinkState,
  useInFlowLinkState,
} from "../../routes/modal-flow";
import {
  fetchPlayer,
  fetchPlayerGames,
  fetchPlayerRanks,
  fetchTeamSchedule,
  playerGamesKey,
  playerKey,
  playerRanksKey,
  teamScheduleKey,
  type PlayerDetailOut,
  type PlayerGameOut,
  type SeasonLineOut,
  type StatLineOut,
} from "./api";
import styles from "./Players.module.css";
import { postAboutCareerHref } from "./postLinks";

/**
 * `/players/:playerId`: one player from `GET /events/players/{id}`, in the
 * human's order (FRONTEND-073, item 7) and nothing else:
 *
 * 1. the name and the facts;
 * 2. for an active player, the season card: this season's PTS, REB, AST and
 *    FG%, each with its league rank (`GET .../seasons/{season}/ranks`);
 * 3. for an active player, the next-game card: the first scheduled game of
 *    the player's current team from today (`GET /events/seasons/{season}/
 *    schedule`);
 * 4. the Stats table: this season's regular line (active only) and the
 *    career regular line;
 * 5. for an active player, the six newest played games as cards, from the
 *    first page of `GET /events/players/{id}/games`.
 *
 * Active (on a roster now) means the newest regular-season line is today's
 * season. The player and games reads run together; the ranks read needs only
 * the season, and the schedule read the games read's team.
 *
 * Public, and reached by address only. An id the backend does not know is a
 * not-found page, not an error. A signed-in viewer also gets a "Post about
 * this" link on the Career row (`FRONTEND-017`), to the composer's pre-filled
 * address (`postLinks.ts`); a guest sees none.
 */
export function PlayerPage() {
  const { playerId: raw } = useParams();
  const playerId = Number(raw);
  const valid = Number.isSafeInteger(playerId) && playerId > 0;

  const player = useQuery({
    queryKey: playerKey(playerId),
    queryFn: () => fetchPlayer(playerId),
    enabled: valid,
  });
  const games = useQuery({
    queryKey: playerGamesKey(playerId),
    queryFn: () => fetchPlayerGames(playerId),
    enabled: valid,
  });

  if (!valid || player.data === null) return <PlayerNotFound />;

  if (player.isError) {
    return (
      <section className={styles.page}>
        <InlineAlert>
          We could not load this player just now. Please try again.
        </InlineAlert>
      </section>
    );
  }

  if (player.data === undefined) {
    return (
      <section className={styles.page}>
        <StatusLine>Loading the player…</StatusLine>
      </section>
    );
  }

  return <Player player={player.data} games={games.data} />;
}

function PlayerNotFound() {
  return (
    <section className={styles.page}>
      <h1>Player not found</h1>
      <p>
        We could not find that player. The link may be mistyped or out of date.
      </p>
      <p>
        <Link to="/stats/players">
          Search for a player
          <LinkChevron />
        </Link>
      </p>
    </section>
  );
}

function fullName(player: PlayerDetailOut): string {
  const name = [player.first_name, player.last_name]
    .filter((part): part is string => part !== null && part !== "")
    .join(" ");
  return name === "" ? `Player ${player.id}` : name;
}

function formatBirthDate(value: string): string {
  const parsed = parseISO(value);
  return Number.isNaN(parsed.getTime()) ? value : format(parsed, "d MMMM yyyy");
}

function formatDraft(player: PlayerDetailOut): string | null {
  if (player.draft_year === null) return null;
  const parts = [String(player.draft_year)];
  if (player.draft_round !== null) parts.push(`round ${player.draft_round}`);
  if (player.draft_number !== null) parts.push(`pick ${player.draft_number}`);
  return parts.join(", ");
}

/** The newest of `lines` by season, or null. */
function newestLine(lines: SeasonLineOut[]): SeasonLineOut | null {
  return lines.reduce<SeasonLineOut | null>(
    (latest, line) =>
      latest === null || line.season > latest.season ? line : latest,
    null,
  );
}

/**
 * The player's current team: the last one played for in the newest season
 * line (each line lists its teams in the order first played), or null.
 */
function latestTeam(player: PlayerDetailOut): string | null {
  const line = newestLine(player.seasons);
  return line?.teams[line.teams.length - 1] ?? null;
}

/** A 0-1 fraction as a percentage to one place: 0.536 → "53.6". */
function formatPercent(value: number | null): string {
  return value === null ? formatAverage(null) : (value * 100).toFixed(1);
}

/** 1 → "1st", 22 → "22nd", 13 → "13th", 101 → "101st". */
function ordinal(n: number): string {
  const lastTwo = n % 100;
  if (lastTwo >= 11 && lastTwo <= 13) return `${n}th`;
  return `${n}${["th", "st", "nd", "rd"][n % 10] ?? "th"}`;
}

/** "Tue 8 Dec": a stored game date's own (Eastern) day. */
function shortDate(value: string): string {
  return format(parseISO(value), "EEE d MMM");
}

function Player({
  player,
  games,
}: {
  player: PlayerDetailOut;
  games: PlayerGameOut[] | undefined;
}) {
  // Every attribute the API may not know is left out rather than printed.
  const facts: [string, string | null][] = [
    ["Position", player.position],
    ["Jersey", player.jersey === null ? null : `#${player.jersey}`],
    [
      "Height",
      player.height_inches === null ? null : formatHeight(player.height_inches),
    ],
    ["Weight", player.weight_lbs === null ? null : `${player.weight_lbs} lb`],
    [
      "Born",
      player.birth_date === null ? null : formatBirthDate(player.birth_date),
    ],
    ["Country", player.country],
    ["School", player.school],
    ["Draft", formatDraft(player)],
    [
      "Seasons",
      player.first_season === null || player.last_season === null
        ? null
        : `${player.first_season} to ${player.last_season}`,
    ],
  ];
  const known = facts.filter(
    (fact): fact is [string, string] => fact[1] !== null && fact[1] !== "",
  );
  const name = fullName(player);
  const team = latestTeam(player);
  const today = easternToday();
  const regular = newestLine(
    player.seasons.filter((line) => line.game_type === "regular"),
  );
  // On a roster now: the newest regular-season line is today's season.
  const current =
    regular !== null && regular.season === seasonKey(today) ? regular : null;

  return (
    <section className={styles.page}>
      <h1 className={styles.heading}>{name}</h1>

      {known.length === 0 && team === null ? null : (
        <dl className={styles.facts}>
          {team === null ? null : (
            <div>
              <dt>Team</dt>
              <dd>
                <TeamIcon abbreviation={team} size="sm" /> {team}
              </dd>
            </div>
          )}
          {known.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}

      {current === null ? null : (
        <>
          <SeasonCard playerId={player.id} line={current} />
          {games?.[0] === undefined ? null : (
            <NextGameCard
              season={current.season}
              today={today}
              teamId={games[0].team.id}
            />
          )}
        </>
      )}

      <StatsTable player={player} name={name} current={current} />

      {current === null || games === undefined ? null : (
        <RecentGames games={games} />
      )}
    </section>
  );
}

/**
 * This season's regular-season PTS, REB, AST and FG%, from the player read,
 * each with its league rank from the ranks read once it answers: nothing
 * under a figure while it loads, when it fails or when the player does not
 * qualify for that stat.
 */
function SeasonCard({
  playerId,
  line,
}: {
  playerId: number;
  line: SeasonLineOut;
}) {
  const ranks = useQuery({
    queryKey: playerRanksKey(playerId, line.season),
    queryFn: () => fetchPlayerRanks(playerId, line.season),
  });
  const figures: [string, string, string, number | null][] = [
    [
      "PTS",
      "Points per game",
      formatAverage(line.points_per_game),
      ranks.data?.points.rank ?? null,
    ],
    [
      "REB",
      "Rebounds per game",
      formatAverage(line.rebounds_per_game),
      ranks.data?.rebounds.rank ?? null,
    ],
    [
      "AST",
      "Assists per game",
      formatAverage(line.assists_per_game),
      ranks.data?.assists.rank ?? null,
    ],
    [
      "FG%",
      "Field goal percentage",
      formatPercent(line.field_goal_pct),
      ranks.data?.field_goal_pct.rank ?? null,
    ],
  ];

  return (
    <Card as="section" className={styles.card} aria-labelledby="player-season">
      <h2 id="player-season">{line.season} Regular Season Stats</h2>
      <dl className={styles.seasonStats}>
        {figures.map(([label, title, value, rank]) => (
          <div key={label}>
            <dt>
              <abbr title={title}>{label}</abbr>
            </dt>
            <dd>
              <span className={styles.seasonFigure}>{value}</span>
              <span className={styles.seasonRank}>
                {rank === null ? null : ordinal(rank)}
              </span>
              {rank === null ? null : (
                <VisuallyHidden> in the league</VisuallyHidden>
              )}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

/**
 * The first scheduled game of the player's team from today: its label, the
 * away team, the date and start time in the viewer's zone (or "Time TBD"),
 * then the home team. Absent with no scheduled game, or when the read fails.
 */
function NextGameCard({
  season,
  today,
  teamId,
}: {
  season: string;
  today: string;
  teamId: number;
}) {
  const schedule = useQuery({
    queryKey: teamScheduleKey(season, teamId, today),
    queryFn: () => fetchTeamSchedule(season, teamId, today),
  });
  const game = schedule.data?.games.find(
    (candidate) => candidate.status === "scheduled",
  );
  if (game === undefined) return null;

  const label = [game.label, game.sub_label]
    .filter((part): part is string => part !== null && part !== "")
    .join(", ");
  const instant = easternInstant(game.date);

  return (
    <Card as="section" className={styles.card} aria-labelledby="player-next">
      <h2 id="player-next">Next Game</h2>
      {label === "" ? null : <p className={styles.nextLabel}>{label}</p>}
      <div className={styles.nextMatchup}>
        <NextTeam team={game.away_team} />
        <p className={styles.nextWhen}>
          {game.time_tbd ? (
            <>
              <span>{shortDate(game.date)}</span>
              <span>Time TBD</span>
            </>
          ) : (
            <>
              <span>{format(instant, "EEE d MMM")}</span>
              <span>{format(instant, "h:mm a")}</span>
            </>
          )}
        </p>
        <NextTeam team={game.home_team} />
      </div>
    </Card>
  );
}

function NextTeam({ team }: { team: ScheduleGameOut["home_team"] }) {
  return (
    <span className={styles.nextTeam}>
      <TeamIcon abbreviation={team?.abbreviation} size="lg" />
      <span>{team === null ? "To be decided" : teamShortName(team.name)}</span>
    </span>
  );
}

/** One Stats column: its header, full name, figure and whether it is wide-only. */
interface StatsColumn {
  label: string;
  title: string;
  wide: boolean;
  value: (line: StatLineOut) => string;
}

/** Fouls per game: the API sends the total only. */
function foulsPerGame(line: StatLineOut): string {
  return formatAverage(
    line.games_played === 0 ? null : line.personal_fouls / line.games_played,
  );
}

/**
 * The human's column order. Below 40rem only GP, REB, AST and PTS show
 * beside the row's name: the others carry the wide-only class.
 */
const STATS_COLUMNS: StatsColumn[] = [
  {
    label: "GP",
    title: "Games played",
    wide: false,
    value: (line) => String(line.games_played),
  },
  {
    label: "MIN",
    title: "Minutes per game",
    wide: true,
    value: (line) => formatAverage(line.minutes_per_game),
  },
  {
    label: "FG%",
    title: "Field goal percentage",
    wide: true,
    value: (line) => formatPercent(line.field_goal_pct),
  },
  {
    label: "3P%",
    title: "Three-point percentage",
    wide: true,
    value: (line) => formatPercent(line.three_point_pct),
  },
  {
    label: "FT%",
    title: "Free throw percentage",
    wide: true,
    value: (line) => formatPercent(line.free_throw_pct),
  },
  {
    label: "REB",
    title: "Rebounds per game",
    wide: false,
    value: (line) => formatAverage(line.rebounds_per_game),
  },
  {
    label: "AST",
    title: "Assists per game",
    wide: false,
    value: (line) => formatAverage(line.assists_per_game),
  },
  {
    label: "BLK",
    title: "Blocks per game",
    wide: true,
    value: (line) => formatAverage(line.blocks_per_game),
  },
  {
    label: "STL",
    title: "Steals per game",
    wide: true,
    value: (line) => formatAverage(line.steals_per_game),
  },
  {
    label: "PF",
    title: "Personal fouls per game",
    wide: true,
    value: foulsPerGame,
  },
  {
    label: "TO",
    title: "Turnovers per game",
    wide: true,
    value: (line) => formatAverage(line.turnovers_per_game),
  },
  {
    label: "PTS",
    title: "Points per game",
    wide: false,
    value: (line) => formatAverage(line.points_per_game),
  },
];

function wideClass(column: StatsColumn): string | undefined {
  return column.wide ? styles.wide : undefined;
}

/**
 * The regular-season Stats table: this season's line (active players only)
 * and the career line, per game. Signed in, the Career row ends with "Post
 * about this" (scope `regular`).
 */
function StatsTable({
  player,
  name,
  current,
}: {
  player: PlayerDetailOut;
  name: string;
  current: SeasonLineOut | null;
}) {
  // A signed-in account that is not deactivated (`FRONTEND-012`): a
  // deactivated one browses as a guest, and a guest is offered none.
  const canPost = offersMemberLinks(useAccount());
  // FRONTEND-020: "Post" opens the composer over this page (or the flow's).
  const composeState = useComposeLinkState();
  const career = player.career_regular;

  return (
    <section className={styles.section} aria-labelledby="player-stats">
      <h2 id="player-stats">Stats</h2>
      {career.games_played === 0 ? (
        <p className={styles.empty}>No regular-season games</p>
      ) : (
        <ScrollTable
          scrollClassName={styles.scroll}
          tableClassName={styles.table}
          captionClassName={styles.caption}
          caption="Regular season, per game"
        >
          <thead>
            <tr>
              <ColumnHeader label="STATS" className={styles.name} />
              {STATS_COLUMNS.map((column) => (
                <ColumnHeader
                  key={column.label}
                  label={column.label}
                  title={column.title}
                  className={wideClass(column)}
                />
              ))}
              {canPost ? (
                <th scope="col" className={styles.postCell}>
                  <VisuallyHidden>Post</VisuallyHidden>
                </th>
              ) : null}
            </tr>
          </thead>
          <tbody>
            {current === null ? null : (
              <StatsRow label="Regular Season" line={current}>
                {canPost ? <td className={styles.postCell} /> : null}
              </StatsRow>
            )}
            <StatsRow label="Career" line={career}>
              {canPost ? (
                <td className={styles.postCell}>
                  <Link
                    to={postAboutCareerHref(player.id, "regular")}
                    state={composeState}
                    className={styles.postLink}
                  >
                    <SquarePenIcon size={16} />
                    Post{" "}
                    <VisuallyHidden>
                      {`about ${name}’s regular-season career`}
                    </VisuallyHidden>
                  </Link>
                </td>
              ) : null}
            </StatsRow>
          </tbody>
        </ScrollTable>
      )}
    </section>
  );
}

function StatsRow({
  label,
  line,
  children,
}: {
  label: string;
  line: StatLineOut;
  children: ReactNode;
}) {
  return (
    <tr>
      <th scope="row" className={styles.name}>
        {label}
      </th>
      {STATS_COLUMNS.map((column) => (
        <td key={column.label} className={wideClass(column)}>
          {column.value(line)}
        </td>
      ))}
      {children}
    </tr>
  );
}

/** How many played games the recent-games grid shows. */
const RECENT_GAMES = 6;

/** The six newest played games of the first games page, as cards. */
function RecentGames({ games }: { games: PlayerGameOut[] }) {
  const played = games
    .filter((game) => game.seconds_played !== null)
    .slice(0, RECENT_GAMES);
  if (played.length === 0) return null;

  return (
    <section className={styles.section} aria-labelledby="player-recent">
      <h2 id="player-recent">Recent Games</h2>
      <ul className={styles.recentGames}>
        {played.map((game) => (
          <li key={game.game_id}>
            <RecentGameCard game={game} />
          </li>
        ))}
      </ul>
    </section>
  );
}

/**
 * One game, shaped as a team level's result card from the player's side:
 * "vs" or "@" and the opponent, the W or L chip (its word in hidden text, so
 * the result is never the chip's look alone), the date, and the player's
 * line at the bottom. No score. The whole card is one link to the game.
 */
function RecentGameCard({ game }: { game: PlayerGameOut }) {
  const won = game.team_score > game.opponent_score;
  // Inside the modal, a game is the flow's next detail; on the page, a plain
  // link to the game's page.
  const state = useInFlowLinkState();

  return (
    <Link to={`/games/${game.game_id}`} state={state}>
      <span className={styles.recentOpponent}>
        {game.is_home ? "vs" : "@"}{" "}
        <TeamIcon abbreviation={game.opponent.abbreviation} size="sm" />{" "}
        {teamShortName(game.opponent.name)}
      </span>
      <span className={won ? styles.win : styles.loss} aria-hidden="true">
        {won ? "W" : "L"}
      </span>
      <VisuallyHidden>, {won ? "Won" : "Lost"}, </VisuallyHidden>
      <span className={styles.recentDate}>{shortDate(game.date)}</span>
      <span className={styles.recentLine}>
        {`${game.points} PTS · ${game.rebounds} REB · ${game.assists} AST`}
      </span>
    </Link>
  );
}

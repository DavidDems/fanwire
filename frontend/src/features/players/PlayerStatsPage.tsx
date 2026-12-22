import { Fragment, useId } from "react";
import { Link, useParams } from "react-router-dom";

import { LinkChevron } from "../../components/ui/LinkChevron";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { TeamIcon } from "../../components/ui/TeamIcon";
import { formatAverage, formatPlusMinusAverage } from "../../lib/format";
import type { PlayerDetailOut, SeasonLineOut, StatLineOut } from "./api";
import {
  formatPercent,
  fullName,
  PlayerGate,
  playerIdParam,
} from "./PlayerShared";
import styles from "./PlayerStatsPage.module.css";

/**
 * `/players/:playerId/stats`: the player page's "See all" (FRONTEND-081, the
 * human's item 7, "nothing more, nothing less"). From the player page's own
 * read (`playerQuery`, so arriving from it asks nothing again): a link back
 * to the player, the h1 "<name>: Stats", then Regular Season Averages and
 * Regular Season Totals, and Playoff Averages and Playoff Totals only when
 * the player has a playoff line. Each table lists that game type's season
 * lines oldest first, then the Career row in its `tfoot`, in its own
 * `ScrollTable`: every column at every width, the region scrolling sideways
 * on a phone and the page never.
 */
export function PlayerStatsPage() {
  const { playerId: raw } = useParams();

  return (
    <PlayerGate playerId={playerIdParam(raw)} className={styles.page}>
      {(player) => <PlayerStats player={player} />}
    </PlayerGate>
  );
}

const EN_DASH = "–";

/** One figure column: its header, the header's full name and its text. */
interface Column {
  label: string;
  title: string;
  value: (line: StatLineOut) => string;
}

/**
 * A counting stat: its total, and the API's per-game figure where it sends
 * one (the rest are the total over games played).
 */
interface Counting {
  label: string;
  title: string;
  total: (line: StatLineOut) => number;
  perGame?: (line: StatLineOut) => number | null;
}

/** A shooting stat: made and attempted, then its percentage column. */
interface Shooting {
  label: string;
  title: string;
  pctLabel: string;
  pctTitle: string;
  made: (line: StatLineOut) => number;
  attempted: (line: StatLineOut) => number;
  pct: (line: StatLineOut) => number | null;
}

const SHOOTING: Shooting[] = [
  {
    label: "FG",
    title: "Field goals made–attempted",
    pctLabel: "FG%",
    pctTitle: "Field goal percentage",
    made: (line) => line.field_goals_made,
    attempted: (line) => line.field_goals_attempted,
    pct: (line) => line.field_goal_pct,
  },
  {
    label: "3PT",
    title: "Three-pointers made–attempted",
    pctLabel: "3P%",
    pctTitle: "Three-point percentage",
    made: (line) => line.three_pointers_made,
    attempted: (line) => line.three_pointers_attempted,
    pct: (line) => line.three_point_pct,
  },
  {
    label: "FT",
    title: "Free throws made–attempted",
    pctLabel: "FT%",
    pctTitle: "Free throw percentage",
    made: (line) => line.free_throws_made,
    attempted: (line) => line.free_throws_attempted,
    pct: (line) => line.free_throw_pct,
  },
];

const COUNTING: Counting[] = [
  {
    label: "OR",
    title: "Offensive rebounds",
    total: (line) => line.offensive_rebounds,
  },
  {
    label: "DR",
    title: "Defensive rebounds",
    total: (line) => line.defensive_rebounds,
  },
  {
    label: "REB",
    title: "Rebounds",
    total: (line) => line.rebounds,
    perGame: (line) => line.rebounds_per_game,
  },
  {
    label: "AST",
    title: "Assists",
    total: (line) => line.assists,
    perGame: (line) => line.assists_per_game,
  },
  {
    label: "BLK",
    title: "Blocks",
    total: (line) => line.blocks,
    perGame: (line) => line.blocks_per_game,
  },
  {
    label: "STL",
    title: "Steals",
    total: (line) => line.steals,
    perGame: (line) => line.steals_per_game,
  },
  {
    label: "PF",
    title: "Personal fouls",
    total: (line) => line.personal_fouls,
  },
  {
    label: "TO",
    title: "Turnovers",
    total: (line) => line.turnovers,
    perGame: (line) => line.turnovers_per_game,
  },
  {
    label: "PTS",
    title: "Points",
    total: (line) => line.points,
    perGame: (line) => line.points_per_game,
  },
];

/** A total over the line's games, to one place; "–" with no game played. */
function perGame(total: number, line: StatLineOut): string {
  return formatAverage(
    line.games_played === 0 ? null : total / line.games_played,
  );
}

/**
 * The figure columns after SEASON and TEAM, in the human's order: per game
 * ("8.5–19.8", after GP, GS and MIN) or totals ("397–835", no GP, GS or MIN).
 */
function figureColumns(averages: boolean): Column[] {
  const figure = averages ? perGame : (total: number) => String(total);
  const per = averages ? " per game" : "";
  const shooting = SHOOTING.flatMap((stat): Column[] => [
    {
      label: stat.label,
      title: `${stat.title}${per}`,
      value: (line) =>
        `${figure(stat.made(line), line)}${EN_DASH}${figure(stat.attempted(line), line)}`,
    },
    {
      label: stat.pctLabel,
      title: stat.pctTitle,
      value: (line) => formatPercent(stat.pct(line)),
    },
  ]);
  const counting = COUNTING.map((stat): Column => ({
    label: stat.label,
    title: `${stat.title}${per}`,
    value: (line) =>
      averages && stat.perGame !== undefined
        ? formatAverage(stat.perGame(line))
        : figure(stat.total(line), line),
  }));
  const games: Column[] = averages
    ? [
        {
          label: "GP",
          title: "Games played",
          value: (line) => String(line.games_played),
        },
        {
          label: "GS",
          title: "Games started",
          value: (line) => String(line.games_started),
        },
        {
          label: "MIN",
          title: "Minutes per game",
          value: (line) => formatAverage(line.minutes_per_game),
        },
      ]
    : [];
  // Plus-minus is a fact, not a ranking: an averages-only column, last.
  const plusMinus: Column[] = averages
    ? [
        {
          label: "+/-",
          title: "Plus-minus per game, over the games that recorded it",
          value: (line) =>
            formatPlusMinusAverage(line.plus_minus, line.plus_minus_games),
        },
      ]
    : [];
  return [...games, ...shooting, ...counting, ...plusMinus];
}

const AVERAGES_COLUMNS = figureColumns(true);
const TOTALS_COLUMNS = figureColumns(false);

/** `lines` oldest season first (the API sends newest first). */
function oldestFirst(lines: SeasonLineOut[]): SeasonLineOut[] {
  return [...lines].sort((a, b) => a.season.localeCompare(b.season));
}

function PlayerStats({ player }: { player: PlayerDetailOut }) {
  const name = fullName(player);
  const regular = oldestFirst(
    player.seasons.filter((line) => line.game_type === "regular"),
  );
  const playoffs = oldestFirst(
    player.seasons.filter((line) => line.game_type === "playoffs"),
  );

  return (
    <section className={styles.page}>
      <Link to={`/players/${player.id}`} className={styles.back}>
        {name}
        <LinkChevron />
      </Link>
      <h1 className={styles.heading}>{name}: Stats</h1>

      <StatsSection
        title="Regular Season Averages"
        columns={AVERAGES_COLUMNS}
        lines={regular}
        career={player.career_regular}
      />
      <StatsSection
        title="Regular Season Totals"
        columns={TOTALS_COLUMNS}
        lines={regular}
        career={player.career_regular}
      />
      {playoffs.length === 0 ? null : (
        <>
          <StatsSection
            title="Playoff Averages"
            columns={AVERAGES_COLUMNS}
            lines={playoffs}
            career={player.career_playoffs}
          />
          <StatsSection
            title="Playoff Totals"
            columns={TOTALS_COLUMNS}
            lines={playoffs}
            career={player.career_playoffs}
          />
        </>
      )}
    </section>
  );
}

/**
 * One section: its h2, then its table captioned the same, the season lines
 * in the `tbody` and the Career row in the `tfoot`. With no line (a player
 * who never played a regular-season game), a muted line instead.
 */
function StatsSection({
  title,
  columns,
  lines,
  career,
}: {
  title: string;
  columns: Column[];
  lines: SeasonLineOut[];
  career: StatLineOut;
}) {
  const headingId = useId();

  return (
    <section className={styles.section} aria-labelledby={headingId}>
      <h2 id={headingId}>{title}</h2>
      {lines.length === 0 ? (
        <p className={styles.empty}>No games</p>
      ) : (
        <ScrollTable
          scrollClassName={styles.scroll}
          tableClassName={styles.table}
          captionClassName={styles.caption}
          caption={title}
        >
          <thead>
            <tr>
              <ColumnHeader label="SEASON" className={styles.name} />
              <ColumnHeader label="TEAM" className={styles.name} />
              {columns.map((column) => (
                <ColumnHeader
                  key={column.label}
                  label={column.label}
                  title={column.title}
                />
              ))}
            </tr>
          </thead>
          <tbody>
            {lines.map((line) => (
              <StatsRow
                key={line.season}
                label={line.season}
                teams={line.teams}
                line={line}
                columns={columns}
              />
            ))}
          </tbody>
          <tfoot>
            <StatsRow
              label="Career"
              teams={[]}
              line={career}
              columns={columns}
            />
          </tfoot>
        </ScrollTable>
      )}
    </section>
  );
}

function StatsRow({
  label,
  teams,
  line,
  columns,
}: {
  label: string;
  teams: string[];
  line: StatLineOut;
  columns: Column[];
}) {
  return (
    <tr>
      <th scope="row" className={styles.name}>
        {label}
      </th>
      <td className={styles.name}>
        {teams.length === 0 ? null : (
          <span className={styles.teams}>
            {teams.map((team, index) => (
              <Fragment key={team}>
                {/* A space between teams, so they are not read as one word. */}
                {index === 0 ? null : " "}
                <span className={styles.team}>
                  <TeamIcon abbreviation={team} size="sm" />
                  {team}
                </span>
              </Fragment>
            ))}
          </span>
        )}
      </td>
      {columns.map((column) => (
        <td key={column.label}>{column.value(line)}</td>
      ))}
    </tr>
  );
}

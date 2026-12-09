import {
  keepPreviousData,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { format, parseISO } from "date-fns";
import { useId, useState } from "react";

import {
  TEAMS_KEY,
  teamSeasonQuery,
  type TeamOut,
  type TeamSeasonGameOut,
  type TeamSeasonOut,
} from "../../api/stats";
import { EmptyState } from "../ui/EmptyState";
import { ExpandToggle } from "../ui/ExpandToggle";
import { InlineAlert } from "../ui/InlineAlert";
import { Skeleton } from "../ui/Skeleton";
import { StatusLine } from "../ui/StatusLine";
import { TeamIcon } from "../ui/TeamIcon";
import { VisuallyHidden } from "../ui/VisuallyHidden";
import { teamShortName } from "../../lib/format";
import { formatGameType, formatRecord } from "./labels";
import { LevelLink } from "./LevelLink";
import { ColumnHeader, ScrollTable } from "../ui/ScrollTable";
import styles from "./StatsNav.module.css";
import type { StatsLevel, StatsNavAdapter } from "./types";

type TeamLevelData = Extract<StatsLevel, { kind: "team" }>;

/**
 * A team's name for its level: from the teams list when it is already cached
 * (read without asking), else from the team's season (the read its view
 * makes), else "Team".
 */
export function TeamName({
  teamId,
  season,
}: {
  teamId: number;
  season: string;
}) {
  const cached = useQueryClient()
    .getQueryData<TeamOut[]>(TEAMS_KEY)
    ?.find((team) => team.id === teamId)?.name;
  const teamSeason = useQuery(teamSeasonQuery(teamId, season));
  return <>{cached ?? teamSeason.data?.team.name ?? "Team"}</>;
}

/**
 * The team's icon for its level's heading, beside its name (so hidden):
 * the abbreviation from the same reads as `TeamName`, the neutral form
 * until one has it.
 */
export function TeamNameIcon({
  teamId,
  season,
}: {
  teamId: number;
  season: string;
}) {
  const cached = useQueryClient()
    .getQueryData<TeamOut[]>(TEAMS_KEY)
    ?.find((team) => team.id === teamId)?.abbreviation;
  const teamSeason = useQuery(teamSeasonQuery(teamId, season));
  return (
    <TeamIcon
      abbreviation={cached ?? teamSeason.data?.team.abbreviation}
      size="sm"
    />
  );
}

/**
 * The team season level: the team's record and home and away splits, the
 * cumulative record chart, then its five most recent played games as result
 * cards from its own side, newest first (the API's order), and "Show all N
 * games" for the whole list in place. Each card is one control: the game's
 * link, carrying the level's season, or in select mode the game's level.
 */
export function TeamLevel({
  level,
  adapter,
  onGame,
}: {
  level: TeamLevelData;
  adapter: StatsNavAdapter;
  onGame?: (gameId: number) => void;
}) {
  const teamSeason = useQuery({
    ...teamSeasonQuery(level.teamId, level.season),
    placeholderData: keepPreviousData,
  });

  if (teamSeason.isPending)
    return (
      <>
        <StatusLine>Loading the team’s season…</StatusLine>
        <Skeleton variant="line" />
      </>
    );
  if (teamSeason.isError)
    return (
      <InlineAlert>
        We could not load this team’s season just now. Please try again.
      </InlineAlert>
    );
  if (teamSeason.data === null)
    return (
      <EmptyState>There is no {level.season} season for that team.</EmptyState>
    );

  return (
    <>
      {teamSeason.isPlaceholderData ? (
        <StatusLine>Updating the team season...</StatusLine>
      ) : null}
      <TeamSeason data={teamSeason.data} adapter={adapter} onGame={onGame} />
    </>
  );
}

function TeamSeason({
  data,
  adapter,
  onGame,
}: {
  data: TeamSeasonOut;
  adapter: StatsNavAdapter;
  onGame?: (gameId: number) => void;
}) {
  const { team, record, season, games } = data;
  const listId = useId();
  // "Show all": local, so it asks nothing.
  const [all, setAll] = useState(false);
  // The five most recent played games (the API's order is newest first, and
  // an in-progress season's newest are scheduled 0-0 games), unless there
  // are no more games than that: then every game, as there is no "more".
  const shown =
    all || games.length <= RECENT
      ? games
      : games.filter(isPlayed).slice(0, RECENT);

  return (
    <>
      <dl className={styles.facts}>
        <div>
          <dt>Record</dt>
          <dd>{formatRecord(record.wins, record.losses)}</dd>
        </div>
        <div>
          <dt>Home</dt>
          <dd>{formatRecord(record.home_wins, record.home_losses)}</dd>
        </div>
        <div>
          <dt>Away</dt>
          <dd>{formatRecord(record.away_wins, record.away_losses)}</dd>
        </div>
      </dl>

      {games.length === 0 ? (
        <EmptyState>
          {team.name} played no games in {season}.
        </EmptyState>
      ) : (
        <>
          {games.some(isPlayed) ? (
            <RecordChart
              games={games.filter(isPlayed)}
              teamName={team.name}
              season={season}
            />
          ) : null}
          <div id={listId} className={styles.resultsWrap}>
            <ul className={styles.results}>
              {shown.map((game) => {
                const card = <ResultCard game={game} teamName={team.name} />;
                return (
                  <li key={game.game_id}>
                    {onGame ? (
                      <LevelLink
                        level={{ kind: "game", gameId: game.game_id }}
                        adapter={adapter}
                        onGo={() => onGame(game.game_id)}
                      >
                        {card}
                      </LevelLink>
                    ) : (
                      adapter.gameLink(game.game_id, card, season)
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
          {games.length > RECENT ? (
            <div>
              <ExpandToggle
                expanded={all}
                onToggle={() => setAll((current) => !current)}
                controls={listId}
                collapsedLabel={`Show all ${games.length} games`}
                expandedLabel="Show fewer games"
              />
            </div>
          ) : null}
        </>
      )}
    </>
  );
}

/** How many games a team level lists before "Show all". */
const RECENT = 5;

/**
 * Whether a game has been played: 0-0 is a scheduled game (the API sends it
 * as `won: false`), so it has no result and adds nothing to the record.
 */
function isPlayed(game: TeamSeasonGameOut): boolean {
  return game.team_score !== 0 || game.opponent_score !== 0;
}

/**
 * A game's result card, its control's content: the matchup in short names
 * with the selected team first, a W or L chip (its word in hidden text, so
 * the result is never the chip's look alone), then the game's date
 * ("Tue 3 Dec"), the score from the selected team's side, and its label,
 * else its type when it is not a regular-season game.
 */
function ResultCard({
  game,
  teamName,
}: {
  game: TeamSeasonGameOut;
  teamName: string;
}) {
  const label =
    [game.label, game.sub_label]
      .filter((part): part is string => part !== null && part !== "")
      .join(", ") ||
    (game.game_type === "regular" ? "" : formatGameType(game.game_type));

  return (
    <>
      <span className={styles.matchup}>
        {teamShortName(teamName)} {game.is_home ? "vs" : "at"}{" "}
        {teamShortName(game.opponent.name)}
      </span>
      {isPlayed(game) ? (
        <>
          <span
            className={game.won ? styles.win : styles.loss}
            aria-hidden="true"
          >
            {game.won ? "W" : "L"}
          </span>
          <VisuallyHidden>, {game.won ? "Won" : "Lost"}, </VisuallyHidden>
        </>
      ) : (
        <VisuallyHidden>, Not played yet, </VisuallyHidden>
      )}
      <span className={styles.resultLine}>
        <span>{format(parseISO(game.date), "EEE d MMM")}</span>{" "}
        <span className={styles.resultScore}>
          {game.team_score}–{game.opponent_score}
        </span>
        {label === "" ? null : (
          <>
            {" "}
            <span>{label}</span>
          </>
        )}
      </span>
    </>
  );
}

/**
 * The chart's frame, top to bottom, in CSS pixels of its 12.5rem (200 px)
 * height: the plot's top, its baseline, its bottom and the month labels'
 * baseline. The chart has no viewBox, so its labels are drawn at their CSS
 * size at every width; across, everything is in percent of the plot's width.
 */
const CHART = { top: 8, base: 92, bottom: 176, months: 196 };

/** The least room between two month labels, in percent of the plot's width. */
const MONTH_GAP = 15;

/**
 * The team's record after each game, oldest first: a wins bar rising above
 * the baseline and a losses bar falling below it, each as tall as its count
 * on one scale (0 to the larger final count). Position, not colour, carries
 * the meaning, and the axis says which side is which. Its `games` are the
 * played ones only. The x-axis names a month at its first game, when that is
 * at least `MONTH_GAP` from the last name. Its values are the table in the
 * <details> below.
 *
 * Nothing scales (UI review F5): neither svg has a viewBox, so a label is its
 * CSS size; the plot's height is fixed in rem, its bars and month labels are
 * placed across in percent of its width, and "Wins" and "Losses" sit in a
 * fixed column beside it.
 */
function RecordChart({
  games,
  teamName,
  season,
}: {
  games: TeamSeasonGameOut[];
  teamName: string;
  season: string;
}) {
  const { top, base, bottom } = CHART;
  const ordered = [...games].sort(
    (a, b) => a.date.localeCompare(b.date) || a.game_id - b.game_id,
  );
  // Each game with the record after it: a running count, built without
  // reassigning anything once the rows exist.
  const rows = ordered.reduce<
    { game: TeamSeasonGameOut; wins: number; losses: number; month: string }[]
  >((built, game) => {
    const previous = built[built.length - 1];
    const won = game.won ? 1 : 0;
    return [
      ...built,
      {
        game,
        wins: (previous?.wins ?? 0) + won,
        losses: (previous?.losses ?? 0) + 1 - won,
        month: format(parseISO(game.date), "MMM"),
      },
    ];
  }, []);
  const wins = rows[rows.length - 1]?.wins ?? 0;
  const losses = rows[rows.length - 1]?.losses ?? 0;
  const scale = Math.max(wins, losses, 1);
  const slot = 100 / rows.length;
  const width = Math.min(4.5, slot * 0.7);
  const height = (count: number) => (count / scale) * (base - top);
  const pct = (value: number) => `${Math.round(value * 1000) / 1000}%`;

  // A month's name at its first game, unless it would crowd the last one.
  const months: { key: number; x: number; month: string }[] = [];
  rows.forEach((row, index) => {
    const x = slot * index;
    const last = months[months.length - 1];
    if (
      rows[index - 1]?.game.date.slice(0, 7) !== row.game.date.slice(0, 7) &&
      (last === undefined || x - last.x >= MONTH_GAP)
    )
      months.push({ key: row.game.game_id, x, month: row.month });
  });

  return (
    <div className={styles.chart}>
      <div className={styles.chartPlot}>
        <svg className={styles.chartAxes} aria-hidden="true">
          <text className={styles.chartAxis} x={0} y={top + 12}>
            Wins
          </text>
          <text className={styles.chartAxis} x={0} y={bottom}>
            Losses
          </text>
        </svg>
        <svg
          className={styles.chartSvg}
          role="img"
          aria-label={`Wins and losses after each game, ${teamName}, ${season}`}
        >
          {rows.map((row, index) => {
            const x = pct(slot * index + (slot - width) / 2);
            return (
              <g key={row.game.game_id}>
                <rect
                  className={styles.chartWin}
                  x={x}
                  y={base - height(row.wins)}
                  width={pct(width)}
                  height={height(row.wins)}
                />
                <rect
                  className={styles.chartLoss}
                  x={x}
                  y={base}
                  width={pct(width)}
                  height={height(row.losses)}
                />
              </g>
            );
          })}
          <line
            className={styles.chartZero}
            x1="0%"
            x2="100%"
            y1={base}
            y2={base}
          />
          {months.map(({ key, x, month }) => (
            <text
              key={key}
              className={styles.chartAxis}
              x={pct(x)}
              y={CHART.months}
            >
              {month}
            </text>
          ))}
        </svg>
      </div>
      <details className={styles.chartTable}>
        <summary>Record after each game</summary>
        <ScrollTable
          scrollClassName={styles.scroll}
          tableClassName={styles.table}
          caption={`Record after each game, ${teamName}, ${season}`}
        >
          <thead>
            <tr>
              <ColumnHeader label="Game" />
              <ColumnHeader label="Month" className={styles.name} />
              <ColumnHeader label="Result" className={styles.name} />
              <ColumnHeader label="Record" />
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={row.game.game_id}>
                <th scope="row">{index + 1}</th>
                <td className={styles.name}>{row.month}</td>
                <td className={styles.name}>
                  <abbr title={row.game.won ? "Won" : "Lost"}>
                    {row.game.won ? "W" : "L"}
                  </abbr>
                </td>
                <td>{formatRecord(row.wins, row.losses)}</td>
              </tr>
            ))}
          </tbody>
        </ScrollTable>
      </details>
    </div>
  );
}

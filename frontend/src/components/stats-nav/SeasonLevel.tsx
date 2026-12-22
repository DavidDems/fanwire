import { useQuery } from "@tanstack/react-query";
import { useId } from "react";

import { useTeamRatings } from "../../api/ratings";

import {
  championQuery,
  standingsQuery,
  type StandingRowOut,
  type StandingsOut,
} from "../../api/stats";
import { hasRatings } from "./ratings";
import { EmptyState } from "../ui/EmptyState";
import { InlineAlert } from "../ui/InlineAlert";
import { SegmentedTabs } from "../ui/SegmentedTabs";
import { Skeleton } from "../ui/Skeleton";
import { StatRow } from "../ui/StatRow";
import { StatusLine } from "../ui/StatusLine";
import { TeamIcon } from "../ui/TeamIcon";
import { formatPercentage } from "../../lib/format";
import { LevelLink } from "./LevelLink";
import { ColumnHeader, ScrollTable } from "../ui/ScrollTable";
import styles from "./StatsNav.module.css";
import type { Conference, StatsLevel, StatsNavAdapter } from "./types";

type SeasonLevelData = Extract<StatsLevel, { kind: "season" }>;

const CONFERENCES: { id: Conference; label: string }[] = [
  { id: "all", label: "All" },
  { id: "east", label: "East" },
  { id: "west", label: "West" },
];

/**
 * The season level: the champion (a finished season), or one muted "Season in
 * progress" line when the API has no champion; then the standings under an
 * All / East / West bar that filters the one standings read on the client.
 * On All, one table ranks every team; East and West rank within the
 * conference. Each table leads with a # rank column, then holds W, L and PCT on a wide screen and W–L on a narrow one (CSS
 * hides the other set at 40rem), then each team's rating column when the ratings
 * read answers with at least one team (FRONTEND-080, 082); a team missing from
 * that list shows "–".
 * While the champion loads its place holds one line; while the All standings
 * load, theirs is held at full height, so nothing below moves when they land.
 */
export function SeasonLevel({
  level,
  adapter,
  onConference,
  onTeam,
}: {
  level: SeasonLevelData;
  adapter: StatsNavAdapter;
  onConference: (conf: Conference) => void;
  onTeam: (teamId: number) => void;
}) {
  const id = useId();
  const { season, conf } = level;
  const champion = useQuery(championQuery(season));
  const standings = useQuery(standingsQuery(season));
  // Fanwire Rating: filled in when it lands, never holding back the standings.
  const ratings = useTeamRatings(season);

  return (
    <>
      {champion.isPending ? (
        <StatusLine>Loading the champion…</StatusLine>
      ) : champion.isError ? (
        <InlineAlert>
          We could not load this season’s champion just now. Please try again.
        </InlineAlert>
      ) : champion.data.champion === null ? (
        <p className={styles.muted}>Season in progress</p>
      ) : (
        <section className={styles.section} aria-labelledby={`${id}c`}>
          <h3 id={`${id}c`}>Champion</h3>
          <div className={styles.championBody}>
            <p>
              <strong>{champion.data.champion.name}</strong>
              {champion.data.runner_up === null
                ? null
                : ` beat ${champion.data.runner_up.name}`}
              {champion.data.result === null
                ? null
                : ` in the Finals, ${champion.data.result}`}
              .
            </p>
          </div>
        </section>
      )}

      <section className={styles.section} aria-labelledby={`${id}s`}>
        <h3 id={`${id}s`}>Standings</h3>
        <SegmentedTabs
          label="Conference"
          tabs={CONFERENCES}
          value={conf}
          onChange={onConference as (id: string) => void}
        >
          {standings.isPending ? (
            <div className={conf === "all" ? styles.hold : undefined}>
              <StatusLine>Loading the standings…</StatusLine>
              <Skeleton variant="line" />
            </div>
          ) : standings.isError ? (
            <InlineAlert>
              We could not load the standings just now. Please try again.
            </InlineAlert>
          ) : (
            <StandingsTables
              standings={standings.data}
              level={level}
              adapter={adapter}
              onTeam={onTeam}
              ratings={ratings}
            />
          )}
        </SegmentedTabs>
      </section>
    </>
  );
}

/** Win percentage, then wins, then name: the API's conference order. */
function conferenceOrder(a: StandingRowOut, b: StandingRowOut): number {
  return (
    b.win_pct - a.win_pct ||
    b.wins - a.wins ||
    a.team.name.localeCompare(b.team.name)
  );
}

function StandingsTables({
  standings,
  level,
  adapter,
  onTeam,
  ratings,
}: {
  standings: StandingsOut;
  level: SeasonLevelData;
  adapter: StatsNavAdapter;
  onTeam: (teamId: number) => void;
  ratings: Map<number, number> | undefined;
}) {
  if (standings.conferences.length === 0)
    return (
      <EmptyState>
        There are no standings for {standings.season} yet.
      </EmptyState>
    );

  // One table per view: a conference's own teams, or on All every team ranked
  // together. The API groups by division, and a table that concatenated the
  // divisions would rank a division winner above a better record, so each
  // table is sorted by the conference order (win%, wins, name).
  const tables = (
    level.conf === "all"
      ? [
          {
            caption: "All teams",
            teams: standings.conferences.flatMap((conference) =>
              conference.divisions.flatMap((division) => division.teams),
            ),
          },
        ]
      : standings.conferences
          .filter((conference) =>
            conference.conference.toLowerCase().startsWith(level.conf),
          )
          .map((conference) => ({
            caption: `${conference.conference} Conference`,
            teams: conference.divisions.flatMap((division) => division.teams),
          }))
  ).map(({ caption, teams }) => ({
    caption,
    rows: [...teams].sort(conferenceOrder),
  }));

  return (
    <div className={styles.section}>
      {tables.map(({ caption, rows }) => (
        <ScrollTable
          scrollClassName={styles.scroll}
          tableClassName={styles.table}
          key={caption}
          caption={caption}
        >
          <thead>
            <tr>
              <ColumnHeader label="#" title="Rank" />
              <ColumnHeader label="Team" className={styles.name} />
              <ColumnHeader
                label="W"
                title="Wins"
                className={styles.wideOnly}
              />
              <ColumnHeader
                label="L"
                title="Losses"
                className={styles.wideOnly}
              />
              <ColumnHeader
                label="PCT"
                title="Win percentage"
                className={styles.wideOnly}
              />
              <ColumnHeader
                label="W–L"
                title="Wins and losses"
                className={styles.narrowOnly}
              />
              {!hasRatings(ratings) ? null : (
                <ColumnHeader label="FR" title="Fanwire Rating" />
              )}
              <td />
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <StatRow
                key={row.team.id}
                lead={<td>{index + 1}</td>}
                headerClassName={styles.name}
                header={
                  <span className={styles.team}>
                    <TeamIcon abbreviation={row.team.abbreviation} size="sm" />
                    <LevelLink
                      level={{
                        kind: "team",
                        season: level.season,
                        teamId: row.team.id,
                      }}
                      adapter={adapter}
                      onGo={() => onTeam(row.team.id)}
                    >
                      {row.team.name}
                    </LevelLink>
                  </span>
                }
              >
                <td className={styles.wideOnly}>{row.wins}</td>
                <td className={styles.wideOnly}>{row.losses}</td>
                <td className={styles.wideOnly}>
                  {formatPercentage(row.win_pct)}
                </td>
                <td className={styles.narrowOnly}>
                  {`${row.wins}–${row.losses}`}
                </td>
                {!hasRatings(ratings) ? null : (
                  <td>{ratings.get(row.team.id) ?? "–"}</td>
                )}
              </StatRow>
            ))}
          </tbody>
        </ScrollTable>
      ))}
      <p className={styles.muted}>Ties broken by: {standings.tie_break}.</p>
    </div>
  );
}

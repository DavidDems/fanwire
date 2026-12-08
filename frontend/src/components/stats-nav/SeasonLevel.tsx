import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";

import {
  championQuery,
  standingsQuery,
  type StandingRowOut,
  type StandingsOut,
} from "../../api/stats";
import { EmptyState } from "../ui/EmptyState";
import { ExpandToggle } from "../ui/ExpandToggle";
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
  // "More stats": local, so it survives All / East / West and asks nothing.
  const [expanded, setExpanded] = useState(false);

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
              expanded={expanded}
              onToggle={() => setExpanded((current) => !current)}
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
  expanded,
  onToggle,
}: {
  standings: StandingsOut;
  level: SeasonLevelData;
  adapter: StatsNavAdapter;
  onTeam: (teamId: number) => void;
  expanded: boolean;
  onToggle: () => void;
}) {
  const id = useId();
  if (standings.conferences.length === 0)
    return (
      <EmptyState>
        There are no standings for {standings.season} yet.
      </EmptyState>
    );

  const shown = standings.conferences.filter(
    (conference) =>
      level.conf === "all" ||
      conference.conference.toLowerCase().startsWith(level.conf),
  );

  return (
    <div className={styles.section}>
      <div>
        <ExpandToggle
          expanded={expanded}
          onToggle={onToggle}
          controls={id}
          collapsedLabel="More stats"
          expandedLabel="Fewer stats"
        />
      </div>
      <div id={id} className={styles.section}>
        {shown.map((conference) => {
          // One table per conference, in the conference's own order: the API
          // groups by division, and a table that concatenated the divisions
          // would rank a division winner above a better record.
          const rows = conference.divisions
            .flatMap((division) =>
              division.teams.map((row) => ({
                row,
                division: division.division,
              })),
            )
            .sort((a, b) => conferenceOrder(a.row, b.row));
          return (
            <ScrollTable
              scrollClassName={styles.scroll}
              tableClassName={styles.table}
              key={conference.conference}
              caption={`${conference.conference} Conference`}
            >
              <thead>
                <tr>
                  <ColumnHeader label="Team" className={styles.name} />
                  {expanded ? (
                    <>
                      <ColumnHeader label="W" title="Wins" />
                      <ColumnHeader label="L" title="Losses" />
                      <ColumnHeader label="PCT" title="Win percentage" />
                      <ColumnHeader label="GB" title="Games behind" />
                      <ColumnHeader label="Home" />
                      <ColumnHeader label="Away" />
                      <ColumnHeader label="Division" className={styles.name} />
                    </>
                  ) : (
                    <>
                      <ColumnHeader label="W–L" title="Wins and losses" />
                      <ColumnHeader label="GB" title="Games behind" />
                    </>
                  )}
                  <td />
                </tr>
              </thead>
              <tbody>
                {rows.map(({ row, division }) => {
                  const behind =
                    row.games_behind === 0 ? "–" : row.games_behind;
                  return (
                    <StatRow
                      key={row.team.id}
                      headerClassName={styles.name}
                      header={
                        <span className={styles.team}>
                          <TeamIcon
                            abbreviation={row.team.abbreviation}
                            size="sm"
                          />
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
                      {expanded ? (
                        <>
                          <td>{row.wins}</td>
                          <td>{row.losses}</td>
                          <td>{formatPercentage(row.win_pct)}</td>
                          <td>{behind}</td>
                          <td>{`${row.home_wins}-${row.home_losses}`}</td>
                          <td>{`${row.away_wins}-${row.away_losses}`}</td>
                          <td className={styles.name}>{division}</td>
                        </>
                      ) : (
                        <>
                          <td>{`${row.wins}–${row.losses}`}</td>
                          <td>{behind}</td>
                        </>
                      )}
                    </StatRow>
                  );
                })}
              </tbody>
            </ScrollTable>
          );
        })}
      </div>
      <p className={styles.muted}>Ties broken by: {standings.tie_break}.</p>
    </div>
  );
}

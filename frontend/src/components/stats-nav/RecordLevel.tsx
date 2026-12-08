import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import type { ReactNode } from "react";

import {
  RECORDS_KEY,
  recordQuery,
  type RecordEntryOut,
  type RecordListOut,
  type RecordsCatalogOut,
} from "../../api/records";
import { formatGameDate } from "../../lib/format";
import { EmptyState } from "../ui/EmptyState";
import { ExpandToggle } from "../ui/ExpandToggle";
import { InlineAlert } from "../ui/InlineAlert";
import { Skeleton } from "../ui/Skeleton";
import { StatRow } from "../ui/StatRow";
import { StatusLine } from "../ui/StatusLine";
import { TeamIcon } from "../ui/TeamIcon";
import { playerName } from "./recordLabels";
import { RecordValue } from "./RecordValue";
import { ColumnHeader, ScrollTable } from "../ui/ScrollTable";
import styles from "./StatsNav.module.css";
import type { StatsLevel, StatsNavAdapter } from "./types";

type RecordLevelData = Extract<StatsLevel, { kind: "record" }>;

/**
 * A record's title for its level: from the catalog when it is already cached
 * (read without asking), else from the record's list (the read its view
 * makes), so it is never empty once a card opened it.
 */
export function RecordTitle({ id }: { id: string }) {
  const cached = useQueryClient()
    .getQueryData<RecordsCatalogOut>(RECORDS_KEY)
    ?.records.find((record) => record.id === id)?.title;
  const list = useQuery(recordQuery(id));
  return (
    <>
      {cached ??
        (list.data === null ? "Record not found" : list.data?.title) ??
        "Record"}
    </>
  );
}

/**
 * The record level: the record's rule, its data window and its ranked list
 * in one three-column table (rank, holder, value), with the API's ranks as
 * given: the first 10 entries, and "Show all N" for the rest of what the
 * API sent (up to its top 100), with no new read (FRONTEND-071, F9).
 */
export function RecordLevel({
  level,
  adapter,
}: {
  level: RecordLevelData;
  adapter: StatsNavAdapter;
}) {
  const list = useQuery(recordQuery(level.id));

  if (list.isPending)
    return (
      <div className={styles.listHold}>
        <StatusLine>Loading the record…</StatusLine>
        <Skeleton variant="line" />
      </div>
    );
  if (list.isError)
    return (
      <InlineAlert>
        We could not load this record just now. Please try again.
      </InlineAlert>
    );
  if (list.data === null)
    return <EmptyState>Not found: there is no such record.</EmptyState>;

  return <RecordList data={list.data} adapter={adapter} />;
}

/** How many entries a record's level shows before "Show all" (UI review F9). */
const SHOWN = 10;

function RecordList({
  data,
  adapter,
}: {
  data: RecordListOut;
  adapter: StatsNavAdapter;
}) {
  const { entries, group, unit, value_kind } = data;
  const isPlayer = group === "player";
  const hasSeason =
    !entries.some((entry) => entry.game !== null) &&
    entries.some((entry) => entry.season !== null);
  const tableId = useId();
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? entries : entries.slice(0, SHOWN);

  return (
    <>
      <p className={styles.muted}>{data.rule}</p>
      {data.since_season === null ? null : (
        <p className={styles.muted}>Since {data.since_season}</p>
      )}
      {entries.length === 0 ? (
        <EmptyState>Nothing qualifies for this record yet.</EmptyState>
      ) : (
        <div id={tableId}>
          <ScrollTable
            scrollClassName={styles.scroll}
            tableClassName={`${styles.table} ${styles.recordTable}`}
            caption={`${data.title}, top ${data.total}`}
          >
            <thead>
              <tr>
                <ColumnHeader label="#" title="Rank" />
                <ColumnHeader
                  label={isPlayer ? "Player" : "Team"}
                  className={styles.name}
                />
                <ColumnHeader
                  label={unit.charAt(0).toUpperCase() + unit.slice(1)}
                />
                <td />
              </tr>
            </thead>
            <tbody>
              {shown.map((entry, index) => (
                <RecordRow
                  key={index}
                  entry={entry}
                  isPlayer={isPlayer}
                  kind={value_kind}
                  adapter={adapter}
                />
              ))}
            </tbody>
          </ScrollTable>
        </div>
      )}
      {entries.length > SHOWN ? (
        <ExpandToggle
          expanded={expanded}
          onToggle={() => setExpanded(!expanded)}
          controls={tableId}
          collapsedLabel={`Show all ${entries.length}`}
          expandedLabel="Show fewer"
        />
      ) : null}
      {/* A season record ranks the exact fraction, shown to three places. */}
      {value_kind === "win_loss" && hasSeason ? (
        <p className={styles.muted}>
          Ranked by the exact win percentage, so two teams that show the same
          three places can rank apart.
        </p>
      ) : null}
    </>
  );
}

/**
 * The muted second line of an entry's holder cell: what the entry has,
 * joined with " · ": a player's team abbreviation (a team record's holder is
 * the team), then "against <opponent>" and the date for a game, or the
 * season. Null when there is none (a career or title record).
 */
function secondLine(entry: RecordEntryOut, isPlayer: boolean): string | null {
  const parts: string[] = [];
  if (isPlayer && entry.team !== null) parts.push(entry.team.abbreviation);
  if (entry.game !== null)
    parts.push(
      `against ${entry.game.opponent_abbreviation}`,
      formatGameDate(entry.game.date),
    );
  else if (entry.season !== null) parts.push(entry.season);
  return parts.length === 0 ? null : parts.join(" · ");
}

/**
 * One entry (FRONTEND-071, UI review F9): FRONTEND-070's `StatRow`, its rank,
 * the holder (the name, then a muted second line) and the value. The row is
 * one link, its target by the record's kind: a game record's game, else a
 * player's page, else the team's Seasons level (for the entry's season, or
 * none). A team row without `teamLink` leads nowhere: no link, no chevron.
 */
function RecordRow({
  entry,
  isPlayer,
  kind,
  adapter,
}: {
  entry: RecordEntryOut;
  isPlayer: boolean;
  kind: RecordListOut["value_kind"];
  adapter: StatsNavAdapter;
}) {
  const { game, player, team } = entry;
  const name =
    isPlayer && player !== null
      ? playerName(player)
      : !isPlayer && team !== null
        ? team.name
        : "–";
  const link: ReactNode | null =
    game !== null
      ? adapter.gameLink(game.id, name)
      : isPlayer && player !== null
        ? adapter.playerLink(player.id, name)
        : !isPlayer && team !== null && adapter.teamLink !== undefined
          ? adapter.teamLink(team.id, entry.season, name)
          : null;
  const line = secondLine(entry, isPlayer);

  return (
    <StatRow
      lead={<td>{entry.rank}</td>}
      headerClassName={
        entry.rank === 1 ? `${styles.name} ${styles.lead}` : styles.name
      }
      tall={line !== null}
      linked={link !== null}
      header={
        <>
          <span className={styles.team}>
            {!isPlayer && team !== null ? (
              <TeamIcon abbreviation={team.abbreviation} size="sm" />
            ) : null}
            {link ?? name}
          </span>
          {line === null ? null : (
            <>
              {" "}
              <span className={`${styles.muted} ${styles.rowLine}`}>
                {line}
              </span>
            </>
          )}
        </>
      }
    >
      <td className={styles.figure}>
        <RecordValue entry={entry} kind={kind} />
      </td>
    </StatRow>
  );
}

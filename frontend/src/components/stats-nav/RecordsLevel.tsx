import { useQueries, useQuery } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";

import {
  recordHoldersQuery,
  recordsQuery,
  type RecordCatalogItemOut,
  type RecordEntryOut,
  type RecordHolderOut,
  type RecordValueKind,
} from "../../api/records";
import { formatGameDate, teamShortName } from "../../lib/format";
import { CourtScoreboard } from "../visuals/CourtScoreboard";
import { Button } from "../ui/Button";
import { EmptyState } from "../ui/EmptyState";
import { InlineAlert } from "../ui/InlineAlert";
import { LinkChevron } from "../ui/LinkChevron";
import { SearchInput } from "../ui/SearchInput";
import { SegmentedTabs } from "../ui/SegmentedTabs";
import { Skeleton } from "../ui/Skeleton";
import { StatusLine } from "../ui/StatusLine";
import { TeamIcon } from "../ui/TeamIcon";
import { LevelLink } from "./LevelLink";
import { CATEGORY_LABELS, groupTitle, playerName } from "./recordLabels";
import { PAGE_SIZE, barRecords, queryTerms } from "./recordSearch";
import { RecordValue } from "./RecordValue";
import { CardEntry, StatCard } from "./StatCard";
import styles from "./StatsNav.module.css";
import type { RecordsBar, StatsLevel, StatsNavAdapter } from "./types";

type RecordsLevelData = Extract<StatsLevel, { kind: "records" }>;

const BARS: { id: RecordsBar; label: string }[] = [
  { id: "top", label: "Top records" },
  { id: "team", label: "Team" },
  { id: "player", label: "Player" },
];

/**
 * How long the box must rest before the count is announced and a new page of
 * holders is asked for, so typing a word costs one read and one announcement.
 */
const SETTLE_MS = 300;

/** What a card knows of its holder: still loading, failed, or its answer. */
type HolderState =
  | { status: "pending" }
  | { status: "failed" }
  | { status: "done"; holder: RecordHolderOut | null };

/**
 * The records level (FRONTEND-019, FRONTEND-030): a Top records / Team /
 * Player bar on a row of its own, then, in its panel, a search box over the
 * whole library, the data window, and the bar's record cards (FRONTEND-071,
 * UI review F10).
 *
 * **What is shown.** With no query, Top records is the catalog's featured
 * records in `featured_rank` order, and Team or Player that group's whole
 * library in catalog order. A query (every whitespace-separated term found,
 * case-insensitive, in a record's title, category, group, unit or keywords)
 * searches the whole library on Top records and the group's on a group. The
 * filter runs over the cached catalog: typing asks nothing of it.
 *
 * **Pages.** 24 cards, and Load more adds 24. Each page's holders are one
 * read with its ids sorted (`recordHoldersQuery`), cached forever, so a page
 * already read asks nothing; a new page is asked for only once the box has
 * rested. A card's title and category come from the catalog at once, and its
 * holder area keeps its room while it loads. A failed page is one alert, and
 * its cards keep their titles and links.
 *
 * **The address.** The level carries the bar and the query; `onLevel` writes
 * both (the caller replaces the history entry). The box keeps its own text,
 * seeded from the level, so a keystroke never waits on the router.
 */
export function RecordsLevel({
  level,
  adapter,
  onLevel,
  onRecord,
}: {
  level: RecordsLevelData;
  adapter: StatsNavAdapter;
  onLevel: (bar: RecordsBar, q: string) => void;
  onRecord: (id: string) => void;
}) {
  const bar = level.group ?? "top";
  // Top records' cards show the holder alone, so they hold one entry's room.
  const cardsClass =
    bar === "top" ? `${styles.cards} ${styles.cardsOne}` : styles.cards;
  const searchId = useId();
  const list = useRef<HTMLUListElement>(null);
  const focusCard = useRef<number | null>(null);

  const [text, setText] = useState(level.q ?? "");
  const [settled, setSettled] = useState(text);
  useEffect(() => {
    if (text === settled) return;
    const timer = setTimeout(() => setSettled(text), SETTLE_MS);
    return () => clearTimeout(timer);
  }, [text, settled]);

  const catalog = useQuery(recordsQuery());
  const records = catalog.data?.records ?? [];
  const results = barRecords(records, bar, text);

  const pageKey = `${bar} ${queryTerms(text).join(" ")}`;
  const [paging, setPaging] = useState({ key: pageKey, pages: 1 });
  const pages = paging.key === pageKey ? paging.pages : 1;
  const shown = results.slice(0, pages * PAGE_SIZE);
  const pageIds: string[][] = [];
  for (let start = 0; start < shown.length; start += PAGE_SIZE)
    pageIds.push(shown.slice(start, start + PAGE_SIZE).map((r) => r.id));

  const holders = useQueries({
    queries: pageIds.map((ids) => ({
      ...recordHoldersQuery(ids),
      enabled: text === settled,
    })),
  });

  const settledTerms = queryTerms(settled);
  const count =
    catalog.data === undefined || settledTerms.length === 0
      ? null
      : barRecords(records, bar, settled).length;

  useEffect(() => {
    const index = focusCard.current;
    if (index === null) return;
    focusCard.current = null;
    list.current?.querySelectorAll("li")[index]?.querySelector("a")?.focus();
  }, [shown.length]);

  function holderOf(index: number, id: string): HolderState {
    const page = holders[Math.floor(index / PAGE_SIZE)];
    if (page?.data !== undefined)
      return { status: "done", holder: page.data.holders[id] ?? null };
    return page?.isError ? { status: "failed" } : { status: "pending" };
  }

  function clear(): void {
    setText("");
    setSettled("");
    onLevel(bar, "");
    // The button has gone with the empty state: focus returns to the box.
    document.getElementById(searchId)?.focus();
  }

  return (
    <div className={styles.section}>
      <SegmentedTabs
        label="Record group"
        tabs={BARS}
        value={bar}
        onChange={(id) => onLevel(id as RecordsBar, text)}
      >
        <div className={styles.section}>
          <SearchInput
            id={searchId}
            label="Search records"
            value={text}
            autoComplete="off"
            onChange={(event) => {
              setText(event.target.value);
              onLevel(bar, event.target.value);
            }}
          />
          <p aria-live="polite" className="visually-hidden">
            {count === null
              ? ""
              : `${count.toLocaleString("en-US")} ${count === 1 ? "record" : "records"}`}
          </p>
          {catalog.isPending ? (
            <>
              <StatusLine>Loading the records…</StatusLine>
              <div aria-hidden="true" className={cardsClass}>
                {[0, 1, 2, 3].map((index) => (
                  <div
                    key={index}
                    className={`${styles.card} ${styles.cardHold}`}
                  >
                    <Skeleton variant="line" />
                  </div>
                ))}
              </div>
            </>
          ) : catalog.isError ? (
            <InlineAlert>
              We could not load the records just now. Please try again.
            </InlineAlert>
          ) : (
            <>
              {catalog.data.since_season === null ? null : (
                <p className={styles.muted}>
                  Since {catalog.data.since_season}
                  {catalog.data.through_season === null
                    ? null
                    : `, through ${catalog.data.through_season}`}
                </p>
              )}
              {results.length === 0 ? (
                queryTerms(text).length > 0 ? (
                  <EmptyState
                    action={
                      <Button
                        type="button"
                        variant="secondary"
                        size="md"
                        onClick={clear}
                      >
                        Clear search
                      </Button>
                    }
                  >
                    No records match “{text.trim()}”.
                  </EmptyState>
                ) : (
                  <EmptyState>There are no records here yet.</EmptyState>
                )
              ) : (
                <ul
                  ref={list}
                  className={cardsClass}
                  aria-label={groupTitle(bar)}
                >
                  {shown.map((record, index) => (
                    <RecordCard
                      key={record.id}
                      record={record}
                      holder={holderOf(index, record.id)}
                      holderOnly={bar === "top"}
                      adapter={adapter}
                      onOpen={() => onRecord(record.id)}
                    />
                  ))}
                </ul>
              )}
              {holders.map((page, index) =>
                page.isError ? (
                  <InlineAlert key={index}>
                    We could not load the holders of records{" "}
                    {index * PAGE_SIZE + 1}–
                    {index * PAGE_SIZE + pageIds[index].length} just now. Please
                    try again.
                  </InlineAlert>
                ) : null,
              )}
              {shown.length < results.length ? (
                <Button
                  type="button"
                  variant="secondary"
                  size="md"
                  className={styles.more}
                  onClick={() => {
                    focusCard.current = shown.length;
                    setPaging({ key: pageKey, pages: pages + 1 });
                  }}
                >
                  Load more records
                </Button>
              ) : null}
            </>
          )}
        </div>
      </SegmentedTabs>
    </div>
  );
}

/**
 * A record's card: its title, View all (the card's one control, stretched
 * over it), its category, and its entries as plain text in an area that
 * keeps its room while they load: the holder alone on Top records
 * (`holderOnly`, FRONTEND-071), the top three on a group's bar.
 */
function RecordCard({
  record,
  holder: state,
  holderOnly,
  adapter,
  onOpen,
}: {
  record: RecordCatalogItemOut;
  holder: HolderState;
  holderOnly: boolean;
  adapter: StatsNavAdapter;
  onOpen: () => void;
}) {
  return (
    <StatCard
      stretched
      title={record.title}
      action={
        <LevelLink
          level={{ kind: "record", id: record.id }}
          adapter={adapter}
          onGo={onOpen}
          label={`View all: ${record.title}`}
        >
          View all
          <LinkChevron />
        </LevelLink>
      }
    >
      <p className={styles.muted}>{CATEGORY_LABELS[record.category]}</p>
      {/* Keeps the category and the value apart in the card's text; a flex
          container draws no whitespace-only text. */}{" "}
      <div className={styles.holder}>
        {state.status === "pending" ? (
          // One bar per entry the card will show (Skeleton is aria-hidden).
          holderOnly ? (
            <Skeleton variant="line" />
          ) : (
            <>
              <Skeleton variant="line" />
              <Skeleton variant="line" />
              <Skeleton variant="line" />
            </>
          )
        ) : state.status === "failed" ? null : holderOnly ? (
          <HolderEntry record={record} holder={state.holder} />
        ) : (
          <TopEntries record={record} holder={state.holder} />
        )}
      </div>
    </StatCard>
  );
}

/** No holder yet: the empty scoreboard and its line. */
function NothingQualifies() {
  return (
    <div className={styles.recordEmpty}>
      <CourtScoreboard />
      <p className={styles.muted}>Nothing qualifies yet.</p>
    </div>
  );
}

/** An entry's name: a player's full name, a team's short name. */
function entryName({ player, team }: RecordEntryOut): string {
  return player !== null
    ? playerName(player)
    : team !== null
      ? teamShortName(team.name)
      : "–";
}

/** An entry's when: the game's date, else the season (null for a career). */
function entryWhen({ game, season }: RecordEntryOut): string | null {
  return game !== null ? formatGameDate(game.date) : season;
}

/**
 * A Top records card's holder (FRONTEND-071, UI review F8): the value, large
 * and semibold, then one muted line with the holder's name and the season or
 * the game's date; when others share the record, a muted "N more" line
 * (`tied_count` less the holder).
 */
function HolderEntry({
  record,
  holder,
}: {
  record: RecordCatalogItemOut;
  holder: RecordHolderOut | null;
}) {
  if (holder === null) return <NothingQualifies />;
  const [entry] = holder.top;
  if (entry === undefined) return <NothingQualifies />;

  const unitless =
    record.value_kind === "win_loss" || record.value_kind === "shot_pct";
  const when = entryWhen(entry);
  const more = holder.tied_count - 1;

  return (
    <>
      <p className={styles.holderValue}>
        <RecordValue
          entry={entry}
          kind={record.value_kind}
          unit={unitless ? undefined : record.unit}
          strong
        />
      </p>
      <p className={styles.muted}>
        {when === null ? entryName(entry) : `${entryName(entry)} · ${when}`}
      </p>
      {/* Keeps the date and the count apart in the card's text. */}
      {more > 0 ? (
        <>
          {" "}
          <p className={styles.muted}>{more} more</p>
        </>
      ) : null}
    </>
  );
}

/**
 * A card's top entries (FRONTEND-042): the holder's `top`, in the API's
 * order, each in two lines; or nothing yet. An entry whose value equals the
 * holder's holds the record too, so it is set semibold like the holder. When
 * more entries share the record than are shown, a muted line says how many.
 */
function TopEntries({
  record,
  holder,
}: {
  record: RecordCatalogItemOut;
  holder: RecordHolderOut | null;
}) {
  if (holder === null) return <NothingQualifies />;

  const unitless =
    record.value_kind === "win_loss" || record.value_kind === "shot_pct";
  const holds = (entry: RecordEntryOut) => entry.value === holder.value;
  const more = holder.tied_count - holder.top.filter(holds).length;

  return (
    <>
      <ol className={styles.top}>
        {holder.top.map((entry, index) => (
          <TopEntry
            key={index}
            entry={entry}
            kind={record.value_kind}
            unit={unitless ? undefined : record.unit}
            lead={holds(entry)}
          />
        ))}
      </ol>
      {more > 0 ? <p className={styles.muted}>{more} more</p> : null}
    </>
  );
}

/**
 * One entry: line 1 is the team icon (a team record's team; a player's
 * single-game record, the team they played for), the name (a team's short
 * name, a player's full name) and the value, never wrapping (the name is cut
 * with an ellipsis, its whole text still in the page); line 2, muted and
 * small, the season or the game's date.
 */
function TopEntry({
  entry,
  kind,
  unit,
  lead,
}: {
  entry: RecordEntryOut;
  kind: RecordValueKind;
  unit: string | undefined;
  lead: boolean;
}) {
  const { player, team, game } = entry;
  const icon =
    team !== null && (player === null || game !== null) ? team : null;

  return (
    <CardEntry
      lead={lead}
      icon={
        icon === null ? undefined : (
          <TeamIcon abbreviation={icon.abbreviation} size="sm" />
        )
      }
      name={entryName(entry)}
      value={
        <RecordValue entry={entry} kind={kind} unit={unit} strong={lead} />
      }
      detail={entryWhen(entry)}
    />
  );
}

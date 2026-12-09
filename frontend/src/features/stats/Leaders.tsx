import { useQuery } from "@tanstack/react-query";
import { useId, useState, type MouseEvent } from "react";

import {
  leaderBoardsQuery,
  type BoardLeaderOut,
  type BoardStat,
  type LeaderBoardOut,
} from "../../api/stats";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { CardEntry, StatCard } from "../../components/stats-nav/StatCard";
import nav from "../../components/stats-nav/StatsNav.module.css";
import { Dialog } from "../../components/ui/Dialog";
import { ExpandToggle } from "../../components/ui/ExpandToggle";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatRow } from "../../components/ui/StatRow";
import { StatusLine } from "../../components/ui/StatusLine";
import { CourtScoreboard } from "../../components/visuals/CourtScoreboard";
import { formatAverage } from "../../lib/format";
import { DetailLink } from "./DetailLink";
import { playerHref } from "./links";
import styles from "./Stats.module.css";

interface Board {
  stat: BoardStat;
  /** The card's `h3`, and the View all button's and the dialog's name. */
  title: string;
  /** The dialog's value column, abbreviated. */
  abbreviation: string;
  percentage: boolean;
}

function board(
  stat: BoardStat,
  title: string,
  abbreviation: string,
  percentage = false,
): Board {
  return { stat, title, abbreviation, percentage };
}

/** The boards shown by default, in UI review F12's order (FRONTEND-072). */
const DEFAULT_BOARDS: readonly Board[] = [
  board("points", "Points per game", "PPG"),
  board("rebounds", "Rebounds per game", "RPG"),
  board("assists", "Assists per game", "APG"),
  board("steals", "Steals per game", "SPG"),
  board("blocks", "Blocks per game", "BPG"),
  board("three_point_pct", "Three-point %", "3P%", true),
];

/** The rest, behind "More leaders", in EVENTS-017's board order. */
const MORE_BOARDS: readonly Board[] = [
  board("field_goals_made", "Field goals made per game", "FGM"),
  board("threes", "Threes made per game", "3PM"),
  board("field_goal_pct", "Field goal %", "FG%", true),
  board("field_goals_attempted", "Field goals attempted per game", "FGA"),
  board("three_pointers_attempted", "Threes attempted per game", "3PA"),
];

/** How many leaders a card shows; its dialog shows every one read (ten). */
const CARD_TOP = 3;

function nameOf(leader: BoardLeaderOut): string {
  return [leader.first_name, leader.last_name]
    .filter((part) => part !== null && part !== "")
    .join(" ");
}

/** A count board's average to one place; a percentage board's 0-1 as `72.5%`. */
function valueOf(leader: BoardLeaderOut, percentage: boolean): string {
  return percentage
    ? `${(leader.value * 100).toFixed(1)}%`
    : formatAverage(leader.value);
}

/**
 * A leader's muted line: the teams, the games and, on a percentage board
 * with both counts, made–attempted ("WAS, DAL · 74 games · 343–473").
 */
function detailOf(leader: BoardLeaderOut, percentage: boolean): string {
  const games = `${leader.games_played} ${leader.games_played === 1 ? "game" : "games"}`;
  return [
    leader.teams.join(", "),
    games,
    ...(percentage && leader.made !== null && leader.attempted !== null
      ? [`${leader.made}–${leader.attempted}`]
      : []),
  ].join(" · ");
}

/** The boards of `metas` the answer holds, in `metas`' order. */
function present(metas: readonly Board[], boards: LeaderBoardOut[]) {
  return metas.flatMap((meta) => {
    const data = boards.find((b) => b.stat === meta.stat);
    return data === undefined ? [] : [{ meta, data }];
  });
}

/**
 * Records > Seasonal's leaders (FRONTEND-043, FRONTEND-072): the season's
 * leader boards as stretched cards in the Historical cards' style (the shared
 * `StatCard` and `CardEntry`), under one muted line naming the qualifier.
 * Six boards show by default (UI review F12); "More leaders (n)" adds the
 * rest in place. A card shows its top three as plain text; the card is its
 * View all, which opens the board's top ten in a dialog, local state over the
 * page rather than a route. Each dialog row opens the player in the detail
 * modal (FRONTEND-041), closing the dialog first.
 *
 * **One read per season**: `GET .../leader-boards?limit=10`, cached for the
 * season reads' five minutes; the cards and every dialog are drawn from it,
 * so neither More leaders nor a dialog asks anything.
 */
export function Leaders({ season }: { season: string }) {
  const answer = useQuery(leaderBoardsQuery(season));
  const [viewing, setViewing] = useState<BoardStat | null>(null);
  const [expanded, setExpanded] = useState(false);
  const cardsId = useId();

  if (answer.isPending)
    return (
      <div className={styles.section}>
        <StatusLine>Loading the leaders…</StatusLine>
        <div aria-hidden="true" className={nav.cards}>
          {[0, 1, 2, 3].map((index) => (
            <div key={index} className={`${nav.card} ${nav.cardHold}`}>
              <Skeleton variant="line" />
            </div>
          ))}
        </div>
      </div>
    );
  if (answer.isError)
    return (
      <InlineAlert>
        We could not load the leaders just now. Please try again.
      </InlineAlert>
    );

  const { boards, complete, rule } = answer.data;
  const first = present(DEFAULT_BOARDS, boards);
  const more = present(MORE_BOARDS, boards);
  const shown = expanded ? [...first, ...more] : first;
  const open = [...first, ...more].find(({ meta }) => meta.stat === viewing);

  return (
    <div className={styles.section}>
      <p className={styles.muted}>
        {complete ? `Qualifying: ${rule}` : `Season in progress: ${rule}`}
      </p>
      <ul id={cardsId} className={nav.cards} aria-label="Leader boards">
        {shown.map(({ meta, data }) => (
          <LeaderCard
            key={meta.stat}
            meta={meta}
            data={data}
            onViewAll={() => setViewing(meta.stat)}
          />
        ))}
      </ul>
      {more.length === 0 ? null : (
        <div>
          <ExpandToggle
            expanded={expanded}
            onToggle={() => setExpanded(!expanded)}
            controls={cardsId}
            collapsedLabel={`More leaders (${more.length})`}
            expandedLabel="Fewer leaders"
          />
        </div>
      )}
      <Dialog
        open={open !== undefined}
        onClose={() => setViewing(null)}
        title={
          open === undefined ? "" : `${open.meta.title} leaders, ${season}`
        }
      >
        {open === undefined ? null : (
          <LeaderTable
            meta={open.meta}
            data={open.data}
            onFollow={() => setViewing(null)}
          />
        )}
      </Dialog>
    </div>
  );
}

/**
 * A board's card (UI review F11): the record card's stretched `StatCard`,
 * whose one control is its View all button, so the whole card opens the
 * board's dialog. Its top three are plain text, each value at the line's
 * end; the leader's value, and any tied with it, large and semibold. A board
 * no player qualifies for yet says so and has nothing to view.
 */
function LeaderCard({
  meta,
  data,
  onViewAll,
}: {
  meta: Board;
  data: LeaderBoardOut;
  onViewAll: () => void;
}) {
  const { leaders } = data;
  const top = leaders[0]?.value;

  return (
    <StatCard
      stretched
      title={meta.title}
      action={
        leaders.length === 0 ? null : (
          <button
            type="button"
            className={nav.cardButton}
            aria-label={`View all ${meta.title} leaders`}
            onClick={onViewAll}
          >
            View all
            <LinkChevron />
          </button>
        )
      }
    >
      <div className={nav.holder}>
        {leaders.length === 0 ? (
          <div className={nav.recordEmpty}>
            <CourtScoreboard />
            <p className={nav.muted}>No player qualifies yet.</p>
          </div>
        ) : (
          <ol className={nav.top}>
            {leaders.slice(0, CARD_TOP).map((leader) => {
              const lead = leader.value === top;
              const value = valueOf(leader, meta.percentage);
              return (
                <CardEntry
                  key={leader.player_id}
                  lead={lead}
                  name={nameOf(leader)}
                  value={
                    lead ? (
                      <strong className={nav.leadValue}>{value}</strong>
                    ) : (
                      value
                    )
                  }
                  detail={detailOf(leader, meta.percentage)}
                />
              );
            })}
          </ol>
        )}
      </div>
    </StatCard>
  );
}

/**
 * A board's top ten, in the View all dialog, under the board's own rule
 * (UI review F13): three columns, rank, player and value, each row a tall
 * `StatRow` whose one control is the player's `DetailLink`. Following it
 * calls `onFollow` (the dialog closes) once the link has navigated in the
 * app, so the detail modal is the only dialog open; a modified click, which
 * the link leaves to the browser, keeps the dialog.
 */
function LeaderTable({
  meta,
  data,
  onFollow,
}: {
  meta: Board;
  data: LeaderBoardOut;
  onFollow: () => void;
}) {
  const top = data.leaders[0]?.value;
  // The router's Link prevents the default of a click it navigates on.
  const followed = (event: MouseEvent) => {
    if (event.defaultPrevented) onFollow();
  };
  return (
    <div className={styles.section}>
      <p className={styles.muted}>Qualifying: {data.rule}</p>
      <ScrollTable
        scrollClassName={nav.scroll}
        tableClassName={`${nav.table} ${nav.recordTable}`}
        caption={`${meta.title}, top ${data.leaders.length}`}
      >
        <thead>
          <tr>
            <ColumnHeader label="#" title="Rank" />
            <ColumnHeader label="Player" className={nav.name} />
            <ColumnHeader label={meta.abbreviation} title={meta.title} />
            {/* The chevron's column: a header, so every row's cells line up
                with the headers, and empty, as the chevron names nothing. */}
            <th scope="col" />
          </tr>
        </thead>
        <tbody>
          {data.leaders.map((leader) => (
            <StatRow
              key={leader.player_id}
              tall
              // Tied values share a rank (1, 1, 3): the first index holding it.
              lead={
                <td>
                  {data.leaders.findIndex(
                    (other) => other.value === leader.value,
                  ) + 1}
                </td>
              }
              headerClassName={
                leader.value === top ? `${nav.name} ${nav.lead}` : nav.name
              }
              header={
                <>
                  <span onClick={followed}>
                    <DetailLink to={playerHref(leader.player_id)}>
                      {nameOf(leader)}
                    </DetailLink>
                  </span>{" "}
                  <span className={`${nav.muted} ${nav.rowLine}`}>
                    {detailOf(leader, meta.percentage)}
                  </span>
                </>
              }
            >
              <td className={nav.figure}>{valueOf(leader, meta.percentage)}</td>
            </StatRow>
          ))}
        </tbody>
      </ScrollTable>
    </div>
  );
}

import { useEffect, useRef } from "react";
import type { KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState } from "../../components/ui/EmptyState";
import { SquarePenIcon } from "../../components/ui/icons";
import { StatRow } from "../../components/ui/StatRow";
import { TeamIcon } from "../../components/ui/TeamIcon";
import { VisuallyHidden } from "../../components/ui/VisuallyHidden";
import {
  useComposeLinkState,
  useInFlowLinkState,
} from "../../routes/modal-flow";
import type {
  BoxScorePlayerOut,
  DidNotPlayOut,
  TeamBoxScoreOut,
  TeamRefOut,
} from "./api";
import { formatMinutes, formatPlusMinus } from "../../lib/format";
import styles from "./Games.module.css";
import { postAboutLineHref } from "./postLinks";

/** The figures a player's line and the team's totals share. */
type Figures = TeamBoxScoreOut["totals"];

const EN_DASH = "\u2013";

/** Made and attempted with an en dash, as a box score reads: `8–13`. */
function madeAttempted(made: number, attempted: number): string {
  return `${made}${EN_DASH}${attempted}`;
}

/** The API's fraction (0 to 1) as a percent to one place, `47.5`, or `–`. */
function percent(value: number | null): string {
  return value === null ? EN_DASH : (value * 100).toFixed(1);
}

interface Column {
  label: string;
  /** The abbreviation's full name. */
  title: string;
  /** Shown from 40rem up only (`Games.module.css` `.wideOnly`). */
  wide: boolean;
  figure: (line: Figures) => string | number;
  /** The team's percentage for the Percentages row, if the column has one. */
  share?: (totals: Figures) => number | null;
}

/**
 * The figure columns between Player and +/-, in the human's order (UI review
 * F18, item 6). A phone reads MIN, PTS, REB and AST; the rest are wide-only.
 */
const COLUMNS: readonly Column[] = [
  {
    label: "MIN",
    title: "Minutes",
    wide: false,
    figure: (line) => formatMinutes(line.seconds_played),
  },
  {
    label: "PTS",
    title: "Points",
    wide: false,
    figure: (line) => line.points,
  },
  {
    label: "FG",
    title: "Field goals made–attempted",
    wide: true,
    figure: (line) =>
      madeAttempted(line.field_goals_made, line.field_goals_attempted),
    share: (totals) => totals.field_goal_pct,
  },
  {
    label: "3PT",
    title: "Three-pointers made–attempted",
    wide: true,
    figure: (line) =>
      madeAttempted(line.three_pointers_made, line.three_pointers_attempted),
    share: (totals) => totals.three_point_pct,
  },
  {
    label: "FT",
    title: "Free throws made–attempted",
    wide: true,
    figure: (line) =>
      madeAttempted(line.free_throws_made, line.free_throws_attempted),
    share: (totals) => totals.free_throw_pct,
  },
  {
    label: "REB",
    title: "Rebounds",
    wide: false,
    figure: (line) => line.rebounds,
  },
  {
    label: "AST",
    title: "Assists",
    wide: false,
    figure: (line) => line.assists,
  },
  {
    label: "TO",
    title: "Turnovers",
    wide: true,
    figure: (line) => line.turnovers,
  },
  {
    label: "STL",
    title: "Steals",
    wide: true,
    figure: (line) => line.steals,
  },
  {
    label: "BLK",
    title: "Blocks",
    wide: true,
    figure: (line) => line.blocks,
  },
  {
    label: "PF",
    title: "Personal fouls",
    wide: true,
    figure: (line) => line.personal_fouls,
  },
];

function cellClass(column: Column): string | undefined {
  return column.wide ? styles.wideOnly : undefined;
}

function fullName(player: BoxScorePlayerOut | DidNotPlayOut): string {
  return [player.first_name, player.last_name]
    .filter((part): part is string => part !== null && part !== "")
    .join(" ");
}

export interface BoxScoreProps {
  team: TeamRefOut;
  boxScore: TeamBoxScoreOut;
  /** The game the box score belongs to, for each row's post link. */
  gameId: number;
  /**
   * Whether the viewer is signed in: if so, the table gains a trailing
   * "Post" column, a link in each played row (`FRONTEND-017`).
   */
  canPost: boolean;
}

/**
 * One team's box score: its table in a focusable scroll container (so a
 * keyboard user can scroll it sideways between 40rem and the table's width),
 * then who did not play. Starters come first and the bench after, each in the
 * order the API sent.
 *
 * **Columns by width, no toggle** (UI review F18, item 6, the Seasons rule):
 * FG, 3PT, FT, TO, STL, BLK and PF are `.wideOnly`, hidden below 40rem, so a
 * phone reads Player, MIN, PTS, REB, AST and +/-. The foot holds the Totals
 * row, then a wide-only Percentages row (the team's FG%, 3P% and FT%).
 *
 * **Every player row is one link to the player** (the shared `StatRow`); with
 * a signed-in viewer, a "Post" cell is the row's one sanctioned second
 * control, above the stretched link.
 *
 * **`?line=<line_id>`** (`FRONTEND-014`, a player-game link's destination)
 * marks that row as the current one, and scrolls it into view: on the page and
 * in the modal alike. An id no row has marks nothing.
 */
export function BoxScore({ team, boxScore, gameId, canPost }: BoxScoreProps) {
  const { players, did_not_play: didNotPlay, totals } = boxScore;
  const [searchParams] = useSearchParams();
  const line = lineIdFrom(searchParams.get("line"));
  const headingId = `box-score-${team.id}`;
  const starters = players.filter((player) => player.starter);
  const bench = players.filter((player) => !player.starter);
  // The cells after +/-: Post (signed in), then the chevron's.
  const trailing = (
    <>
      {canPost ? <td /> : null}
      <td />
    </>
  );

  return (
    <section className={styles.team} aria-labelledby={headingId}>
      <h2 id={headingId}>
        <TeamIcon abbreviation={team.abbreviation} size="sm" /> {team.name}
      </h2>

      {players.length === 0 ? (
        <EmptyState>No box score is available for {team.name}.</EmptyState>
      ) : (
        <div
          className={styles.scroll}
          role="region"
          aria-label={`${team.name} box score`}
          tabIndex={0}
          onKeyDown={scrollWithKeyboard}
        >
          <table className={styles.table}>
            <caption className={styles.caption}>{team.name} box score</caption>
            <thead>
              <tr>
                <th scope="col" className={styles.name}>
                  Player
                </th>
                {COLUMNS.map((column) => (
                  <th
                    key={column.label}
                    scope="col"
                    className={cellClass(column)}
                  >
                    <abbr title={column.title}>{column.label}</abbr>
                  </th>
                ))}
                <th scope="col">
                  <abbr title="Plus-minus">+/-</abbr>
                </th>
                {canPost ? (
                  <th scope="col" className={styles.postCell}>
                    <VisuallyHidden>Post</VisuallyHidden>
                  </th>
                ) : null}
                <td />
              </tr>
            </thead>
            <tbody>
              {[...starters, ...bench].map((player, index) => (
                <PlayerRow
                  key={player.player_id}
                  player={player}
                  firstOfBench={index === starters.length && index > 0}
                  current={player.line_id === line}
                  postHref={rowPostHref(player, gameId, canPost)}
                />
              ))}
            </tbody>
            <tfoot>
              <tr className={styles.totals}>
                <th scope="row" className={styles.name}>
                  Totals
                </th>
                {COLUMNS.map((column) => (
                  <td key={column.label} className={cellClass(column)}>
                    {column.figure(totals)}
                  </td>
                ))}
                <td />
                {trailing}
              </tr>
              <tr className={styles.wideOnlyRow}>
                <th scope="row" className={styles.name}>
                  Percentages
                </th>
                {COLUMNS.map((column) => (
                  <td key={column.label}>
                    {column.share === undefined
                      ? null
                      : percent(column.share(totals))}
                  </td>
                ))}
                <td />
                {trailing}
              </tr>
            </tfoot>
          </table>
        </div>
      )}

      {didNotPlay.length === 0 ? null : (
        <ul className={styles.dnp} aria-label={`${team.name}: did not play`}>
          {didNotPlay.map((player) => (
            <li key={player.player_id}>
              <span className={styles.dnpName}>{fullName(player)}</span>
              {": "}
              <span className={styles.muted}>
                {player.dnp_reason ?? "Did not play"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** The `line` in the address, or `null` for anything that is not an id. */
function lineIdFrom(raw: string | null): number | null {
  if (raw === null || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

function scrollWithKeyboard(event: KeyboardEvent<HTMLDivElement>) {
  const region = event.currentTarget;
  if (region.scrollWidth <= region.clientWidth) return;

  const maxScroll = region.scrollWidth - region.clientWidth;
  const step = Math.max(80, Math.round(region.clientWidth * 0.8));
  let next: number;
  switch (event.key) {
    case "ArrowLeft":
      next = region.scrollLeft - step;
      break;
    case "ArrowRight":
      next = region.scrollLeft + step;
      break;
    case "Home":
      next = 0;
      break;
    case "End":
      next = maxScroll;
      break;
    default:
      return;
  }

  event.preventDefault();
  region.scrollLeft = Math.min(maxScroll, Math.max(0, next));
}

/**
 * The row's post-link address: `undefined` for a guest (no column), `null`
 * for a row stored as did-not-play (an empty cell), else the line's address.
 */
function rowPostHref(
  player: BoxScorePlayerOut,
  gameId: number,
  canPost: boolean,
): string | null | undefined {
  if (!canPost) return undefined;
  // The schema types it as a number, but a stored DNP row carries null.
  const seconds = player.seconds_played as number | null;
  return seconds === null ? null : postAboutLineHref(player.line_id, gameId);
}

/**
 * Centres `row` in the nearest ancestor that scrolls vertically, or, with
 * none (a full page, where the window scrolls), in the window. Not plain
 * `scrollIntoView` everywhere: that scrolls every scrollable ancestor, and in
 * the modal it scrolled the dialog itself (its header off the top) and the
 * page under the modal (so closing returned to the wrong scroll).
 */
function revealRow(row: HTMLElement) {
  for (
    let el = row.parentElement;
    el !== null && el !== document.body;
    el = el.parentElement
  ) {
    const { overflowY } = getComputedStyle(el);
    const scrolls = overflowY === "auto" || overflowY === "scroll";
    if (scrolls && el.scrollHeight > el.clientHeight) {
      const box = el.getBoundingClientRect();
      const target = row.getBoundingClientRect();
      el.scrollTop +=
        target.top + target.height / 2 - (box.top + box.height / 2);
      return;
    }
  }
  // In the modal with nothing overflowing, the row is already in view:
  // "nearest" leaves every ancestor where it is.
  row.scrollIntoView({
    block: row.closest("dialog") === null ? "center" : "nearest",
  });
}

function PlayerRow({
  player,
  firstOfBench,
  current,
  postHref,
}: {
  player: BoxScorePlayerOut;
  firstOfBench: boolean;
  /** The row `?line=` names: marked, and scrolled into view once. */
  current: boolean;
  postHref: string | null | undefined;
}) {
  const ref = useRef<HTMLTableRowElement>(null);
  // Inside the modal, a player's name is the flow's next detail; on the page,
  // a plain link to the player's page.
  const state = useInFlowLinkState();
  // FRONTEND-020: "Post" opens the composer over this page (or the flow's).
  const composeState = useComposeLinkState();

  useEffect(() => {
    if (current && ref.current !== null) revealRow(ref.current);
  }, [current]);

  const className = [
    firstOfBench ? styles.benchStart : "",
    current ? styles.current : "",
  ]
    .filter((name) => name !== "")
    .join(" ");

  return (
    <StatRow
      ref={ref}
      className={className === "" ? undefined : className}
      aria-current={current ? "true" : undefined}
      tall
      headerClassName={styles.name}
      header={
        <>
          <Link to={`/players/${player.player_id}`} state={state}>
            {fullName(player)}
          </Link>
          {!player.starter || player.starting_position === null ? null : (
            <>
              {" "}
              <span className={styles.position}>
                {player.starting_position}
              </span>
            </>
          )}
        </>
      }
    >
      {COLUMNS.map((column) => (
        <td key={column.label} className={cellClass(column)}>
          {column.figure(player)}
        </td>
      ))}
      <td>{formatPlusMinus(player.plus_minus)}</td>
      {postHref === undefined ? null : (
        <td className={styles.postCell}>
          {postHref === null ? null : (
            <Link
              to={postHref}
              state={composeState}
              className={styles.postLink}
            >
              <SquarePenIcon size={16} />
              Post{" "}
              <VisuallyHidden>
                {`about ${fullName(player)}’s game`}
              </VisuallyHidden>
            </Link>
          )}
        </td>
      )}
    </StatRow>
  );
}

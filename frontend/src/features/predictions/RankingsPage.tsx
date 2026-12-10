import { useInfiniteQuery } from "@tanstack/react-query";
import { useId, useMemo, type ReactNode } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";

import { useAuth } from "../../auth/AuthContext";
import { Button, buttonClass } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { SegmentedTabs } from "../../components/ui/SegmentedTabs";
import { StatusLine } from "../../components/ui/StatusLine";
import { VisuallyHidden } from "../../components/ui/VisuallyHidden";
import { easternToday } from "../../lib/season";
import { NotFoundView } from "../../routes/views";
import {
  leaderboardQuery,
  type BoardChoice,
  type PredictionBoard,
  type PredictionBoardEntry,
  type PredictionBoardMe,
  type PredictionModelRow,
} from "./api";
import { wholePercent } from "./figures";
import { modelLineText, plural } from "./modelLine";
import {
  monthLabel,
  periodOptions,
  seasonLabel,
  type PeriodOption,
} from "./periods";
import { ordinal, rankText } from "./rank";
import styles from "./RankingsPage.module.css";

type Board = BoardChoice["board"];
type Scope = BoardChoice["scope"];

const BOARDS: { id: Board; label: string }[] = [
  { id: "points", label: "Points" },
  { id: "beat_model", label: "Beat the model" },
];

const SCOPES: { id: Scope; label: string }[] = [
  { id: "global", label: "Global" },
  { id: "following", label: "Following" },
];

const DEFAULT_BOARD: Board = "points";
const DEFAULT_SCOPE: Scope = "global";

const EM_DASH = "—";

/**
 * `/rankings` (FRONTEND-066, ADR 0038 item 4, ADR 0040 items 1 and 2): the
 * leaderboards, public. A guest reads the global boards; only Following needs
 * a session, and a following board is never requested for a guest.
 *
 * **The address holds the state**: `?board=`, `?period=` (a key of
 * `periodOptions`) and `?scope=`. A missing or unknown value is the default
 * (Points, this Eastern month, Global; Beat the model is season-only), which
 * is never written, and every control replaces the history entry.
 *
 * Every figure is the response's: the minimum is never the frontend's, and
 * "N more picks to qualify" is `me.picks_to_qualify`. A 404 is the flag off,
 * so the address reads as the app's not-found view.
 */
export function RankingsPage() {
  const { status } = useAuth();
  const [params, setParams] = useSearchParams();
  const today = easternToday();
  const options = useMemo(() => periodOptions(today), [today]);
  const choice = chooseBoard(params, options);
  const guestFollowing = choice.scope === "following" && status === "anonymous";
  const read = useLeaderboard(choice, status !== "loading" && !guestFollowing);

  if (read.data?.pages[0] === null) return <NotFoundView />;

  /** Write one parameter, dropping it at its default, replacing the entry. */
  function write(name: string, value: string, fallback: string): void {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (value === fallback) next.delete(name);
        else next.set(name, value);
        return next;
      },
      { replace: true },
    );
  }

  return (
    <div className={styles.page}>
      <h1>Rankings</h1>
      <SegmentedTabs
        label="Board"
        tabs={BOARDS}
        value={choice.board}
        onChange={(id) => write("board", id, DEFAULT_BOARD)}
      >
        <div className={styles.panel}>
          {choice.board === "points" ? (
            <PeriodSelect
              options={options}
              value={choice.key}
              onChange={(key) => write("period", key, options[0].key)}
            />
          ) : (
            <p className={styles.season}>{seasonLabel(choice.season)}</p>
          )}
          <SegmentedTabs
            label="Scope"
            tabs={SCOPES}
            value={choice.scope}
            onChange={(id) => write("scope", id, DEFAULT_SCOPE)}
          >
            <div className={styles.board}>
              {guestFollowing ? (
                <GuestFollowing />
              ) : (
                <BoardRead choice={choice} read={read} />
              )}
            </div>
          </SegmentedTabs>
        </div>
      </SegmentedTabs>
    </div>
  );
}

interface Chosen extends BoardChoice {
  /** The current season's key, the only Beat the model board. */
  season: string;
}

/** The board the address names, every missing or unknown value its default. */
function chooseBoard(params: URLSearchParams, options: PeriodOption[]): Chosen {
  const board: Board =
    params.get("board") === "beat_model" ? "beat_model" : DEFAULT_BOARD;
  const scope: Scope =
    params.get("scope") === "following" ? "following" : DEFAULT_SCOPE;
  const season = options[options.length - 1];
  const picked =
    board === "beat_model"
      ? season
      : (options.find((option) => option.key === params.get("period")) ??
        options[0]);
  return {
    board,
    period: picked.period,
    key: picked.key,
    scope,
    season: season.key,
  };
}

function PeriodSelect({
  options,
  value,
  onChange,
}: {
  options: PeriodOption[];
  value: string;
  onChange: (key: string) => void;
}) {
  const id = useId();
  return (
    <div className={styles.period}>
      <label htmlFor={id}>Period</label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {options.map((option) => (
          <option key={option.key} value={option.key}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function GuestFollowing() {
  const location = useLocation();
  return (
    <EmptyState
      action={
        <Link
          to="/sign-in"
          state={{ from: location }}
          className={buttonClass("primary", "md")}
        >
          Sign in
        </Link>
      }
    >
      Sign in to see your friends
    </EmptyState>
  );
}

/** The board's read: its pages, appended by Load more. */
function useLeaderboard(choice: BoardChoice, enabled: boolean) {
  return useInfiniteQuery(leaderboardQuery(choice, enabled));
}

type LeaderboardRead = ReturnType<typeof useLeaderboard>;

function Failure({ onRetry }: { onRetry: () => void }) {
  return (
    <div className={styles.failure}>
      <InlineAlert>We could not load the rankings just now.</InlineAlert>
      <Button type="button" variant="secondary" size="sm" onClick={onRetry}>
        Retry
      </Button>
    </div>
  );
}

function BoardRead({
  choice,
  read,
}: {
  choice: Chosen;
  read: LeaderboardRead;
}) {
  const retry = () => void read.refetch();
  const pages = (read.data?.pages ?? []).filter(
    (page): page is PredictionBoard => page !== null,
  );

  if (pages.length === 0) {
    if (read.isError) return <Failure onRetry={retry} />;
    return <StatusLine>Loading rankings…</StatusLine>;
  }

  const first = pages[0];
  const last = pages[pages.length - 1];
  const entries = pages.flatMap((page) => page.entries);
  const points = choice.board === "points";
  const empty = entries.length === 0;
  // With no entries our prediction is a sentence under the empty state, never
  // the board's only ranked-looking row (FRONTEND-076).
  const model =
    points && !empty ? ghostPlace(first.model_row, entries, last) : null;
  const modelLine =
    points &&
    empty &&
    last.next_before_rank === null &&
    first.model_row !== null
      ? modelLineText(first.model_row)
      : null;

  return (
    <>
      <p className={styles.minimum}>{minimumLine(choice, first.minimum)}</p>
      {!empty || first.me !== null ? (
        <BoardTable
          choice={choice}
          entries={entries}
          me={first.me}
          model={model}
        />
      ) : null}
      {empty ? (
        <EmptyState>
          {choice.scope === "global"
            ? "No one has qualified for this board yet."
            : "No settled picks from you or the people you follow yet."}
        </EmptyState>
      ) : null}
      {modelLine === null ? null : (
        <p className={styles.modelLine}>{modelLine}</p>
      )}
      {read.isError ? <Failure onRetry={retry} /> : null}
      {last.next_before_rank !== null ? (
        <Button
          type="button"
          variant="secondary"
          size="md"
          className={styles.loadMore}
          disabled={read.isFetchingNextPage}
          onClick={() => void read.fetchNextPage()}
        >
          Load more
        </Button>
      ) : null}
    </>
  );
}

/** Our prediction's row and the entry index it goes before, or `null`. */
interface GhostPlace {
  row: PredictionModelRow;
  at: number;
}

/**
 * Before the first entry with fewer points; after the last entry only on the
 * last page, since a later page may hold entries above it.
 */
function ghostPlace(
  row: PredictionModelRow | null,
  entries: PredictionBoardEntry[],
  last: PredictionBoard,
): GhostPlace | null {
  if (row === null) return null;
  const below = entries.findIndex((entry) => entry.points < row.points);
  if (below !== -1) return { row, at: below };
  return last.next_before_rank === null ? { row, at: entries.length } : null;
}

/** The minimum line: the response's number, never the frontend's. */
function minimumLine(choice: BoardChoice, minimum: number): string {
  if (choice.scope === "following") return "No minimum on Following.";
  const when = choice.period === "month" ? "this month" : "this season";
  const what =
    choice.board === "beat_model"
      ? `${plural(minimum, "pick")} against our prediction`
      : plural(minimum, "settled pick");
  return `Global rankings list players with at least ${what} ${when}.`;
}

/** "Points · November 2026 · Global". */
function captionOf(choice: BoardChoice): string {
  const board = BOARDS.find((each) => each.id === choice.board)?.label ?? "";
  const scope = SCOPES.find((each) => each.id === choice.scope)?.label ?? "";
  const period =
    choice.period === "month"
      ? monthLabel(
          Number(choice.key.slice(0, 4)),
          Number(choice.key.slice(5, 7)),
        )
      : seasonLabel(choice.key);
  return `${board} · ${period} · ${scope}`;
}

interface Figures {
  points: number;
  won: number;
  lost: number;
  accuracy: number | null;
}

/** Net wins, `won − lost`: "+3", "0" or "−2" (U+2212). */
function netText(won: number, lost: number): string {
  const net = won - lost;
  if (net > 0) return `+${net}`;
  if (net < 0) return `−${-net}`;
  return "0";
}

function FigureCells({ board, figures }: { board: Board; figures: Figures }) {
  return (
    <>
      <td>
        {board === "beat_model"
          ? netText(figures.won, figures.lost)
          : String(figures.points)}
      </td>
      <td>{`${figures.won}–${figures.lost}`}</td>
      <td>
        {figures.accuracy === null
          ? EM_DASH
          : `${wholePercent(figures.accuracy)}%`}
      </td>
    </>
  );
}

/** A rank cell: "4", "T-2" beside hidden "Tied for 2nd", or "—" unranked. */
function RankCell({ rank, tied }: { rank: number | null; tied: boolean }) {
  if (rank === null) {
    return (
      <td>
        <span aria-hidden="true">{EM_DASH}</span>
        <VisuallyHidden>Not ranked</VisuallyHidden>
      </td>
    );
  }
  if (!tied) return <td>{rankText(rank, false)}</td>;
  return (
    <td>
      <span aria-hidden="true">{rankText(rank, true)}</span>
      <VisuallyHidden>{`Tied for ${ordinal(rank)}`}</VisuallyHidden>
    </td>
  );
}

function Note({ children }: { children: ReactNode }) {
  return <span className={styles.note}>{children}</span>;
}

function ProfileLink({ id, username }: { id: number; username: string }) {
  return <Link to={`/profile/${id}`}>{username}</Link>;
}

function BoardTable({
  choice,
  entries,
  me,
  model,
}: {
  choice: BoardChoice;
  entries: PredictionBoardEntry[];
  me: PredictionBoardMe | null;
  model: GhostPlace | null;
}) {
  const counts = new Map<number, number>();
  for (const entry of entries)
    counts.set(entry.rank, (counts.get(entry.rank) ?? 0) + 1);
  const tied = (rank: number) => (counts.get(rank) ?? 0) > 1;

  const rows: ReactNode[] = entries.map((entry) => {
    const current = me !== null && entry.user.id === me.user.id;
    return (
      <tr
        key={`entry-${entry.user.id}`}
        aria-current={current ? "true" : undefined}
        className={current ? styles.current : undefined}
      >
        <RankCell rank={entry.rank} tied={tied(entry.rank)} />
        <th scope="row" className={styles.player}>
          <ProfileLink id={entry.user.id} username={entry.user.username} />
        </th>
        <FigureCells board={choice.board} figures={entry} />
      </tr>
    );
  });
  if (model !== null) {
    rows.splice(
      model.at,
      0,
      <tr key="ghost" className={styles.ghost}>
        <RankCell rank={null} tied={false} />
        <th scope="row" className={styles.player}>
          <span>Our prediction</span>
          <Note>if it picked every game</Note>
        </th>
        <FigureCells board={choice.board} figures={model.row} />
      </tr>,
    );
  }

  return (
    <ScrollTable
      caption={captionOf(choice)}
      scrollClassName={styles.scroll}
      tableClassName={styles.table}
      captionClassName={styles.caption}
    >
      <thead>
        <tr>
          <ColumnHeader label="Rank" />
          <ColumnHeader label="Player" className={styles.player} />
          <ColumnHeader
            label={choice.board === "beat_model" ? "Net" : "Points"}
          />
          <ColumnHeader label="W–L" />
          <ColumnHeader label="Accuracy" />
        </tr>
      </thead>
      {me === null ? null : (
        <tbody className={styles.pinned}>
          <PinnedRow
            choice={choice}
            me={me}
            tied={
              me.rank !== null &&
              entries.some(
                (entry) =>
                  entry.rank === me.rank && entry.user.id !== me.user.id,
              )
            }
          />
        </tbody>
      )}
      {rows.length === 0 ? null : <tbody>{rows}</tbody>}
    </ScrollTable>
  );
}

/** The viewer's own row, pinned above the entries. */
function PinnedRow({
  choice,
  me,
  tied,
}: {
  choice: BoardChoice;
  me: PredictionBoardMe;
  tied: boolean;
}) {
  const global = choice.scope === "global";
  let note: ReactNode = null;
  if (global && me.needs_verified_email) {
    note = (
      <Note>
        <Link to="/settings">
          Verify your email to appear on the leaderboard
        </Link>
      </Note>
    );
  } else if (global && me.rank === null && me.picks_to_qualify > 0) {
    note = (
      <Note>{`${plural(me.picks_to_qualify, "more pick")} to qualify`}</Note>
    );
  }
  return (
    <tr>
      <RankCell rank={me.rank} tied={tied} />
      <th scope="row" className={styles.player}>
        <ProfileLink id={me.user.id} username={me.user.username} />{" "}
        <VisuallyHidden>(you)</VisuallyHidden>
        {note}
      </th>
      <FigureCells board={choice.board} figures={me} />
    </tr>
  );
}

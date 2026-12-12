import {
  infiniteQueryOptions,
  useInfiniteQuery,
  type InfiniteData,
  type QueryKey,
} from "@tanstack/react-query";
import { useId } from "react";

import {
  PLAYERS_PAGE_SIZE,
  fetchPlayersPage,
  nextOffset,
  playerSearchKey,
  type PlayerListItemOut,
} from "../../api/stats";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { EmptyState } from "../ui/EmptyState";
import { InlineAlert } from "../ui/InlineAlert";
import { StatListRow } from "../ui/StatRow";
import { StatusLine } from "../ui/StatusLine";
import styles from "./StatsNav.module.css";
import type { StatsNavAdapter } from "./types";

/**
 * The player search for `q`, one infinite query over offsets: the Stats tab's
 * results and Search's Players section (FRONTEND-079) both read it, so they
 * share one cache entry. `GET /events/players` answers a bare list, so a full
 * page is the only sign another may follow. The key is typed as any key, so a
 * caller may stand a disabled query of its own in for it.
 */
export function playerSearchQuery(q: string) {
  return infiniteQueryOptions<
    PlayerListItemOut[],
    Error,
    InfiniteData<PlayerListItemOut[], number>,
    QueryKey,
    number
  >({
    queryKey: playerSearchKey(q),
    queryFn: ({ pageParam }) => fetchPlayersPage(q, pageParam),
    initialPageParam: 0,
    staleTime: 30_000,
    getNextPageParam: (lastPage, _pages, lastOffset) =>
      nextOffset(lastPage, lastOffset, PLAYERS_PAGE_SIZE),
  });
}

/**
 * The navigator's player-results view: the players matching a non-empty `q`,
 * in the API's order, each one whole-row `StatListRow` (UI review F2) whose
 * control is `adapter.playerLink`, the player's name, with the position, team
 * and seasons as its muted line outside the control. Results page
 * apart with `playerSearchQuery`'s Load more.
 */
export function PlayerResults({
  q,
  adapter,
}: {
  q: string;
  adapter: StatsNavAdapter;
}) {
  const id = useId();
  const players = useInfiniteQuery(playerSearchQuery(q));
  const items = (players.data?.pages ?? []).flat();

  return (
    <section className={styles.section} aria-labelledby={id}>
      <h2 id={id}>Results</h2>
      {players.isPending ? <StatusLine>Searching players…</StatusLine> : null}
      {players.isError ? (
        <InlineAlert>
          We could not search players just now. Please try again.
        </InlineAlert>
      ) : null}
      {players.isSuccess && items.length === 0 ? (
        <EmptyState>No players match “{q}”.</EmptyState>
      ) : null}

      {items.length === 0 ? null : (
        <Card>
          <ul className={styles.list}>
            {items.map((player) => (
              <PlayerRow key={player.id} player={player} adapter={adapter} />
            ))}
          </ul>
        </Card>
      )}

      {!players.hasNextPage ? null : (
        <Button
          type="button"
          variant="secondary"
          size="md"
          className={styles.more}
          onClick={() => void players.fetchNextPage()}
          disabled={players.isFetchingNextPage}
        >
          Load more players
        </Button>
      )}
    </section>
  );
}

/**
 * One player result: a `StatListRow` whose control is `adapter.playerLink`,
 * named by the player's full name, with the position, team and seasons as
 * its muted line outside the control. Search's Players section draws its
 * rows with it too (FRONTEND-079), so both look the same.
 */
export function PlayerRow({
  player,
  adapter,
}: {
  player: PlayerListItemOut;
  adapter: Pick<StatsNavAdapter, "playerLink">;
}) {
  const name = [player.first_name, player.last_name]
    .filter((part) => part !== null && part !== "")
    .join(" ");
  const details = [
    player.position,
    player.latest_team_abbreviation,
    player.first_season === null || player.last_season === null
      ? null
      : player.first_season === player.last_season
        ? player.first_season
        : `${player.first_season} to ${player.last_season}`,
  ].filter((part): part is string => part !== null && part !== "");

  return (
    <StatListRow
      control={adapter.playerLink(player.id, name)}
      detail={details.length === 0 ? undefined : details.join(" · ")}
    />
  );
}

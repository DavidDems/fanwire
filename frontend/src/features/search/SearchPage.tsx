import {
  skipToken,
  useInfiniteQuery,
  type InfiniteData,
  type QueryKey,
} from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";

import type { PlayerListItemOut } from "../../api/stats";
import type { StatsNavAdapter } from "../../components/stats-nav/types";
import { Avatar } from "../../components/ui/Avatar";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { PreparedPostNode } from "../feed/PreparedPostNode";
import { ResultSection, type SectionQuery } from "./ResultSection";
import { SearchBar } from "./SearchBar";
import styles from "./Search.module.css";
import { accountsQuery, postsQuery } from "./api";

/**
 * `/search` — the free-text bar and its result sections (`layout.md` §3).
 *
 * **Players, then accounts and posts.** Sports data (seasons, teams, games,
 * players) lives on the Stats page since `FRONTEND-009`; this page searches
 * people and what they wrote, and, above them (`FRONTEND-079`, UI review F26),
 * a preview of the players the Stats tab's player search finds, linking to
 * Stats › Players for the rest.
 *
 * **Two queries, two paginations.** Accounts and posts are independent requests
 * with their own `next_offset` ("accounts first" is a rendering order, not a
 * combined cursor), so each section is its own infinite query with its own Load
 * more, and paging one never refetches the other.
 */
export function SearchPage() {
  const [params] = useSearchParams();
  // Trimmed the way the bar trims it, so a hand-typed `?q=%20` asks nothing.
  const q = (params.get("q") ?? "").trim();

  return (
    <section className={styles.page}>
      <h1>Search</h1>
      <SearchBar />
      {q === "" ? null : (
        <>
          <PlayerPreview q={q} />
          <AccountResults q={q} />
          <PostResults q={q} />
        </>
      )}
    </section>
  );
}

/** A player's row links to the player's page, as on the Stats tab. */
const PLAYER_LINKS: Pick<StatsNavAdapter, "playerLink"> = {
  playerLink: (playerId, children) => (
    <Link to={`/players/${playerId}`}>{children}</Link>
  ),
};

/** How many players the section previews. */
const PLAYER_PREVIEW = 3;

type PlayerCode = typeof import("../../components/stats-nav/PlayerResults");

/**
 * The player search and its rows: not in the main chunk, which this page is
 * in (`stats-nav-lazy.test.ts`), so loaded with `import()` the first time a
 * query is shown, then kept.
 */
let playerCode: Promise<PlayerCode> | undefined;
function loadPlayerCode(): Promise<PlayerCode> {
  playerCode ??= import("../../components/stats-nav/PlayerResults");
  return playerCode;
}

/** The player code, once it has loaded; `"failed"` if it could not. */
function usePlayerCode(): PlayerCode | "failed" | undefined {
  const [code, setCode] = useState<PlayerCode | "failed">();
  useEffect(() => {
    let live = true;
    loadPlayerCode().then(
      (loaded) => {
        if (live) setCode(loaded);
      },
      () => {
        // Let a later visit try again.
        playerCode = undefined;
        if (live) setCode("failed");
      },
    );
    return () => {
      live = false;
    };
  }, []);
  return code;
}

/**
 * "Players" (`FRONTEND-079`, UI review F26): the first three players of the
 * Stats tab's own player search (`playerSearchQuery`, one cache entry for
 * both), each drawn by the Stats tab's `PlayerRow`, then a link to all of
 * them on Stats › Players, the query carried in `?q=`.
 *
 * Until the player code has loaded, the search waits (disabled, under a key
 * of its own) and the section says it is searching, as it does while the
 * request is out; it is one section throughout, so nothing jumps.
 */
function PlayerPreview({ q }: { q: string }) {
  const code = usePlayerCode();
  const ready = code === undefined || code === "failed" ? null : code;
  const players = useInfiniteQuery<
    PlayerListItemOut[],
    Error,
    InfiniteData<PlayerListItemOut[], number>,
    QueryKey,
    number
  >(
    ready?.playerSearchQuery(q) ?? {
      queryKey: ["search", "players", "code", q],
      queryFn: skipToken,
      initialPageParam: 0,
      getNextPageParam: () => undefined,
    },
  );
  const items =
    ready === null
      ? []
      : (players.data?.pages[0] ?? []).slice(0, PLAYER_PREVIEW);
  const query: SectionQuery =
    code === "failed"
      ? { isPending: false, isError: true, refetch: () => undefined }
      : players;

  return (
    <ResultSection
      title="Players"
      level={2}
      q={q}
      query={query}
      count={items.length}
      footer={
        items.length === 0 ? null : (
          <Link
            to={`/stats/players?q=${encodeURIComponent(q)}`}
            className={styles.all}
          >
            All players matching “{q}”
            <LinkChevron />
          </Link>
        )
      }
    >
      {ready === null ? null : (
        <Card>
          <ul className={styles.players}>
            {items.map((player) => (
              <ready.PlayerRow
                key={player.id}
                player={player}
                adapter={PLAYER_LINKS}
              />
            ))}
          </ul>
        </Card>
      )}
    </ResultSection>
  );
}

/**
 * "Accounts": one list card with dividers, as the notifications list is.
 *
 * The home page's rail (`FRONTEND-036`) shows the same section as a preview,
 * by passing `showAll`: an h3 under its own h2, the first five of the first
 * page only, Retry beside a failure, and its Show all link in place of Load
 * more.
 */
export function AccountResults({
  q,
  showAll,
}: {
  q: string;
  showAll?: ReactNode;
}) {
  const accounts = useInfiniteQuery(accountsQuery(q));
  const pages = accounts.data?.pages ?? [];
  const items = showAll
    ? (pages[0]?.items.slice(0, 5) ?? [])
    : pages.flatMap((page) => page.items);

  return (
    <ResultSection
      title="Accounts"
      level={showAll ? 3 : 2}
      q={q}
      query={accounts}
      count={items.length}
      retry={Boolean(showAll)}
      footer={
        showAll ??
        (!accounts.hasNextPage ? null : (
          <Button
            type="button"
            variant="secondary"
            size="md"
            className={styles.more}
            onClick={() => void accounts.fetchNextPage()}
            disabled={accounts.isFetchingNextPage}
          >
            Load more accounts
          </Button>
        ))
      }
    >
      <Card>
        <ul className={styles.list}>
          {items.map((account) => (
            <li key={account.id} className={styles.row}>
              <Avatar
                username={account.username}
                size="sm"
                avatarInnerColor={account.avatar_inner_color}
                avatarOuterColor={account.avatar_outer_color}
                pictureKey={account.profile_picture_key}
              />
              <div className={styles.body}>
                <Link to={`/profile/${account.id}`} className={styles.username}>
                  {account.username}
                </Link>
                {account.description === null ? null : (
                  <p className={styles.muted}>{account.description}</p>
                )}
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </ResultSection>
  );
}

/**
 * "Posts": a stack of the feed's own `PostNode` cards, so a result is the same
 * post — likes, replies and all — as it is on the feed, not a look-alike.
 * Each is prepared before it is shown, by the feed's `PreparedPostNode`
 * (`FRONTEND-015`).
 */
function PostResults({ q }: { q: string }) {
  const posts = useInfiniteQuery(postsQuery(q));
  const items = (posts.data?.pages ?? []).flatMap((page) => page.items);

  return (
    <ResultSection
      title="Posts"
      level={2}
      q={q}
      query={posts}
      count={items.length}
      footer={
        !posts.hasNextPage ? null : (
          <Button
            type="button"
            variant="secondary"
            size="md"
            className={styles.more}
            onClick={() => void posts.fetchNextPage()}
            disabled={posts.isFetchingNextPage}
          >
            Load more posts
          </Button>
        )
      }
    >
      <ol className={styles.stream}>
        {items.map((post) => (
          <li key={post.id}>
            <PreparedPostNode post={post} />
          </li>
        ))}
      </ol>
    </ResultSection>
  );
}

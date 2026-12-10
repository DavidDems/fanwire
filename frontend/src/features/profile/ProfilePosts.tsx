import { useInfiniteQuery } from "@tanstack/react-query";

import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatusLine } from "../../components/ui/StatusLine";
import { PreparedPostNode } from "../feed/PreparedPostNode";
import { fetchUserPosts, userPostsKey } from "./api";
import styles from "./ProfilePosts.module.css";

export interface ProfilePostsProps {
  userId: number;
}

/**
 * The posts a profile's user made, on either variant of the page.
 *
 * `GET /feed/user/{user_id}` is readable signed out and does not depend on the
 * viewer following the user: the API decides what belongs here, as it does for
 * the feed. Paged by `next_before_id` with an explicit Load more, the feed's own
 * control, and each card is the feed's `PreparedPostNode`.
 */
export function ProfilePosts({ userId }: ProfilePostsProps) {
  const posts = useInfiniteQuery({
    queryKey: userPostsKey(userId),
    queryFn: ({ pageParam }) => fetchUserPosts(userId, pageParam),
    initialPageParam: null as number | null,
    getNextPageParam: (page) => page.next_before_id,
  });
  const items = (posts.data?.pages ?? []).flatMap((page) => page.items);

  return (
    <section
      className={styles.posts}
      aria-labelledby={`profile-posts-${userId}`}
    >
      <h2 id={`profile-posts-${userId}`}>Posts</h2>

      {posts.isPending ? (
        <>
          <StatusLine>Loading posts…</StatusLine>
          <Skeleton variant="post" />
        </>
      ) : null}
      {posts.isError ? (
        <>
          <InlineAlert>
            We could not load these posts just now. Please try again.
          </InlineAlert>
          <Button
            type="button"
            variant="secondary"
            size="md"
            onClick={() => void posts.refetch()}
            disabled={posts.isFetching}
          >
            Retry
          </Button>
        </>
      ) : null}
      {posts.isSuccess && items.length === 0 ? (
        <EmptyState>No posts yet.</EmptyState>
      ) : null}
      {items.length === 0 ? null : (
        <ol className={styles.stream}>
          {items.map((post) => (
            <li key={post.id}>
              <PreparedPostNode post={post} />
            </li>
          ))}
        </ol>
      )}
      {posts.hasNextPage ? (
        <Button
          type="button"
          variant="secondary"
          size="md"
          className={styles.more}
          onClick={() => void posts.fetchNextPage()}
          disabled={posts.isFetchingNextPage}
        >
          Load more
        </Button>
      ) : null}
    </section>
  );
}

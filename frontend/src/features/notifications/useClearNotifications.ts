import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import type { components } from "../../api/schema";
import {
  NOTIFICATIONS_QUERY_KEY,
  clearAllNotifications,
  clearNotification,
} from "./api";

type NotificationOut = components["schemas"]["NotificationOut"];

/** The list as it was before an optimistic clear, restored verbatim on failure. */
interface ClearSnapshot {
  entries: NotificationOut[] | undefined;
}

/**
 * The two clears over the one cached list, shared by the page and the header
 * dropdown so both patch, roll back and refresh it the same way.
 *
 * **The clear is optimistic, and the rollback is a snapshot.** `onMutate`
 * cancels the in-flight read, keeps the array as it was and writes back the
 * patched one; `onError` puts the *snapshot* back. A re-insert would put a
 * cleared entry at the end, which is also what a naive refetch-on-error
 * produces, and a notification that reappears somewhere else reads as a second
 * bug rather than as a failure that was undone.
 *
 * **One mutation per kind for the whole list, owned by the caller of this
 * hook, not by a row.** The row it clears is unmounted the moment the patch
 * lands, so a mutation owned by the row would take its own `onError` and its
 * failure message down with it.
 *
 * `clearAll` empties the cached list: the server clears every uncleared row,
 * not only the ones the dropdown shows.
 */
export function useClearNotifications() {
  const queryClient = useQueryClient();
  const [failure, setFailure] = useState<string | null>(null);

  async function patch(
    update: (entries: NotificationOut[]) => NotificationOut[],
  ): Promise<ClearSnapshot> {
    // An in-flight read landing after the patch would put the cleared entries
    // straight back, with the answer it was already carrying.
    await queryClient.cancelQueries({
      queryKey: NOTIFICATIONS_QUERY_KEY,
      exact: true,
    });
    const entries = queryClient.getQueryData<NotificationOut[]>(
      NOTIFICATIONS_QUERY_KEY,
    );
    queryClient.setQueryData<NotificationOut[]>(
      NOTIFICATIONS_QUERY_KEY,
      (current) => (current === undefined ? current : update(current)),
    );
    return { entries };
  }

  function restore(snapshot: ClearSnapshot | undefined, message: string): void {
    if (snapshot?.entries !== undefined) {
      queryClient.setQueryData(NOTIFICATIONS_QUERY_KEY, snapshot.entries);
    }
    setFailure(message);
  }

  function refresh(): void {
    // The server owns the list: something may have arrived while the clear was
    // in flight. Exact, so this cannot reach the preference entry beside it.
    void queryClient.invalidateQueries({
      queryKey: NOTIFICATIONS_QUERY_KEY,
      exact: true,
    });
  }

  const clearOne = useMutation<void, Error, number, ClearSnapshot>({
    mutationFn: clearNotification,
    onMutate: (notificationId) =>
      patch((entries) =>
        entries.filter((entry) => entry.id !== notificationId),
      ),
    onError: (_error, _id, snapshot) => {
      restore(
        snapshot,
        "We could not clear that notification. Please try again.",
      );
    },
    onSettled: refresh,
  });

  const clearAll = useMutation<void, Error, void, ClearSnapshot>({
    mutationFn: clearAllNotifications,
    onMutate: () => patch(() => []),
    onError: (_error, _vars, snapshot) => {
      restore(
        snapshot,
        "We could not clear your notifications. Please try again.",
      );
    },
    onSettled: refresh,
  });

  return {
    /** The message for the last failed clear, until the next clear starts. */
    failure,
    clearOne(notificationId: number): void {
      setFailure(null);
      clearOne.mutate(notificationId);
    },
    clearAll(): void {
      setFailure(null);
      clearAll.mutate();
    },
  };
}

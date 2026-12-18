import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useRef, type RefObject } from "react";
import { Link } from "react-router-dom";

import { Button, buttonClass } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { Popover } from "../../components/ui/Popover";
import { StatusLine } from "../../components/ui/StatusLine";
import { NotificationRow } from "./NotificationRow";
import styles from "./Notifications.module.css";
import { NOTIFICATIONS_QUERY_KEY, fetchNotifications } from "./api";
import { useClearNotifications } from "./useClearNotifications";

/** How many rows the dropdown shows; the title and Clear all cover the rest. */
const SHOWN = 5;
/** The title's count stops here: "99+ Notifications". */
const TITLE_CAP = 99;

/** "<N> Notifications", with N the exact uncleared count, "99+" above 99. */
function titleFor(count: number | undefined): string {
  if (count === undefined || count === 0) return "Notifications";
  if (count > TITLE_CAP) return `${TITLE_CAP}+ Notifications`;
  return count === 1 ? "1 Notification" : `${count} Notifications`;
}

/**
 * The bell's dropdown (brief 52, deliverable 3): the title, the five newest
 * notifications as the page's own `NotificationRow`s, then **Clear all** and
 * **View all** on one last row.
 *
 * It reads `NOTIFICATIONS_QUERY_KEY`, the entry the bell's badge and the page
 * share, so the three never disagree and opening it asks for nothing new. The
 * list is uncapped, so the exact count is `data.length`. Clearing goes through
 * `useClearNotifications`, which is the page's own: a per-row clear and
 * **Clear all**, which empties the cached list at once (the server clears
 * every uncleared row, not only these five) and rolls back on failure.
 *
 * A press on any link in the panel closes it (a row's actor, "your post",
 * picks, View all); the clear buttons keep it open. When a clear removes the
 * control focus was on, focus moves to the panel so it is not lost to the page.
 *
 * Loaded on first open (the bell lazy-loads this file), so the main chunk only
 * carries the bell.
 */
export function NotificationsDropdown({
  anchorRef,
  onClose,
}: {
  anchorRef: RefObject<HTMLElement | null>;
  onClose: () => void;
}) {
  const titleId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const { failure, clearOne, clearAll } = useClearNotifications();
  const notifications = useQuery({
    queryKey: NOTIFICATIONS_QUERY_KEY,
    queryFn: fetchNotifications,
  });
  const entries = notifications.data;
  const count = entries?.length;

  // A clear unmounts the button focus was on; the page would take focus, so
  // the panel does instead.
  useEffect(() => {
    const root = rootRef.current;
    if (root !== null && document.activeElement === document.body) {
      root.focus();
    }
  }, [count]);

  function body() {
    if (notifications.isPending) {
      return <StatusLine>Loading your notifications…</StatusLine>;
    }
    if (entries === undefined) {
      return (
        <InlineAlert>
          We could not load your notifications. Please try again.
        </InlineAlert>
      );
    }
    if (entries.length === 0) {
      return <EmptyState>You have no notifications.</EmptyState>;
    }
    return (
      <ul className={styles.list}>
        {entries.slice(0, SHOWN).map((notification) => (
          <NotificationRow
            key={notification.id}
            notification={notification}
            onClear={clearOne}
          />
        ))}
      </ul>
    );
  }

  return (
    <Popover open anchorRef={anchorRef} labelledBy={titleId} onClose={onClose}>
      {/* A press on a link inside leaves the panel; keyboard Enter is a click too. */}
      <div
        ref={rootRef}
        tabIndex={-1}
        className={styles.dropdown}
        onClick={(event) => {
          if (
            event.target instanceof Element &&
            event.target.closest("a") !== null
          ) {
            onClose();
          }
        }}
      >
        <h2 id={titleId} className={styles.dropdownTitle}>
          {titleFor(count)}
        </h2>
        {failure === null ? null : <InlineAlert>{failure}</InlineAlert>}
        {body()}
        <div className={styles.dropdownFooter}>
          {count === undefined || count === 0 ? null : (
            <Button type="button" variant="ghost" size="sm" onClick={clearAll}>
              Clear all
            </Button>
          )}
          <Link to="/notifications" className={buttonClass("secondary", "sm")}>
            View all
          </Link>
        </div>
      </div>
    </Popover>
  );
}

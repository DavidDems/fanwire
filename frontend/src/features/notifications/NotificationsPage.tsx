import { useQuery } from "@tanstack/react-query";

import { Card } from "../../components/ui/Card";
import { EmptyState } from "../../components/ui/EmptyState";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { StatusLine } from "../../components/ui/StatusLine";
import { EmailPreference } from "./EmailPreference";
import { NotificationRow } from "./NotificationRow";
import styles from "./Notifications.module.css";
import { NOTIFICATIONS_QUERY_KEY, fetchNotifications } from "./api";
import { useClearNotifications } from "./useClearNotifications";

/**
 * `/notifications` — the list, the clear, and the email preference.
 *
 * **The clear is `useClearNotifications`**, shared with the header dropdown:
 * optimistic, with a snapshot rollback, and one mutation for the whole list so
 * a cleared row's own failure message is not unmounted with it.
 *
 * **No session check here.** `/notifications` is behind `RequireAuth` in
 * `routes/routes.tsx` ([[0x08e-frontend-notifications]]), which is the one
 * place that decides who may see this page; re-deciding it here would be a
 * second answer to the same question, free to disagree with the first.
 *
 * **Laid out as a settings strip plus one list card** (`layout.md` §3): the
 * preference is its own one-row card, and the list is a single `Card` with
 * dividers between rows rather than a card per row — rows are short, and
 * dividers keep the list dense.
 */

export function NotificationsPage() {
  const { failure, clearOne } = useClearNotifications();

  const notifications = useQuery({
    queryKey: NOTIFICATIONS_QUERY_KEY,
    queryFn: fetchNotifications,
  });

  function renderList() {
    if (notifications.isPending) {
      return <StatusLine>Loading your notifications…</StatusLine>;
    }
    if (notifications.isError || notifications.data === undefined) {
      return (
        <InlineAlert>
          We could not load your notifications. Please try again.
        </InlineAlert>
      );
    }
    // Said out loud rather than left as an empty list: a page that renders
    // nothing at all for an empty response is indistinguishable from one that is
    // still loading, and the user never learns there is nothing to read.
    if (notifications.data.length === 0) {
      return <EmptyState>You have no notifications.</EmptyState>;
    }

    // One card for the whole list; the dividers are the module's `.row + .row`.
    return (
      <Card>
        <ul className={styles.list}>
          {notifications.data.map((notification) => (
            <NotificationRow
              // Keyed by the entry's own id, so a row keeps its resolved actor when
              // the list around it changes rather than remounting and re-asking.
              key={notification.id}
              notification={notification}
              onClear={clearOne}
            />
          ))}
        </ul>
      </Card>
    );
  }

  return (
    <section className={styles.page}>
      <h1>Notifications</h1>

      <EmailPreference />

      {failure === null ? null : <InlineAlert>{failure}</InlineAlert>}

      {renderList()}
    </section>
  );
}

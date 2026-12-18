import { useQuery } from "@tanstack/react-query";
import { Suspense, lazy, useRef, useState } from "react";
import { useLocation } from "react-router-dom";

import { BellIcon } from "../../components/ui/icons";
import { NOTIFICATIONS_QUERY_KEY, fetchNotifications } from "./api";

/** The badge shows the number up to this, then `5+`. */
const BADGE_CAP = 5;

/**
 * The dropdown is its own chunk, fetched on the first press: every signed-in
 * page carries the bell, and few open it. It is a named export, so `lazy` is
 * handed an adapter to a default one.
 */
const NotificationsDropdown = lazy(() =>
  import("./NotificationsDropdown").then((m) => ({
    default: m.NotificationsDropdown,
  })),
);

/**
 * The header's bell (brief 52): a button with the unread count on a red badge,
 * which opens the dropdown of the five newest notifications under it
 * (`NotificationsDropdown`; its "View all" is the way to `/notifications`).
 *
 * **Unread means not cleared** (decision 1). The count is the length of the
 * list `GET /notifications` returns, which is uncapped and holds only
 * uncleared rows, so no count endpoint is needed. It reads the same query the
 * page and the dropdown do (`NOTIFICATIONS_QUERY_KEY`), so the shell, the
 * page and the dropdown share one request, and an optimistic clear in either
 * moves the badge with it. While the read is pending or failed there is no
 * badge and the name is plain: a bell that cannot count says nothing rather
 * than a wrong number.
 *
 * The accessible name carries the count ("Notifications, 3 unread"); the badge
 * is `aria-hidden`, so a screen reader hears the count once. The button says it
 * opens a dialog and whether it is open. It closes when the route changes. The
 * caller's stylesheet owns every class (the shell's `AppLayout.module.css`).
 */
export function NotificationsBell({
  className,
  badgeClassName,
  iconClassName,
  labelClassName,
  iconSize,
}: {
  className: string;
  badgeClassName: string;
  iconClassName: string;
  labelClassName: string;
  iconSize: number;
}) {
  // Open for the path it was opened on: a route change closes it, with no effect.
  const [openedAt, setOpenedAt] = useState<string | null>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  const open = openedAt === pathname;
  const notifications = useQuery({
    queryKey: NOTIFICATIONS_QUERY_KEY,
    queryFn: fetchNotifications,
  });
  const count = notifications.data?.length ?? 0;
  const shown = count > BADGE_CAP ? `${BADGE_CAP}+` : String(count);

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className={className}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => {
          setOpenedAt(open ? null : pathname);
        }}
      >
        <BellIcon className={iconClassName} size={iconSize} />
        <span className={`visually-hidden ${labelClassName}`}>
          {count === 0 ? "Notifications" : `Notifications, ${shown} unread`}
        </span>
        {count === 0 ? null : (
          <span className={badgeClassName} aria-hidden="true" data-unread-badge>
            {shown}
          </span>
        )}
      </button>
      {open ? (
        <Suspense fallback={null}>
          <NotificationsDropdown
            anchorRef={buttonRef}
            onClose={() => {
              setOpenedAt(null);
            }}
          />
        </Suspense>
      ) : null}
    </>
  );
}

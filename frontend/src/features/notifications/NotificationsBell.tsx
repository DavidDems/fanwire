import { useQuery } from "@tanstack/react-query";
import { NavLink } from "react-router-dom";

import { BellIcon } from "../../components/ui/icons";
import { NOTIFICATIONS_QUERY_KEY, fetchNotifications } from "./api";

/** The badge shows the number up to this, then `5+`. */
const BADGE_CAP = 5;

/**
 * The header's bell (brief 52): a link to `/notifications` with the unread
 * count on a red badge.
 *
 * **Unread means not cleared** (decision 1). The count is the length of the
 * list `GET /notifications` returns, which is uncapped and holds only
 * uncleared rows, so no count endpoint is needed. It reads the same query the
 * page does (`NOTIFICATIONS_QUERY_KEY`), so the shell and the page share one
 * request, and an optimistic clear on the page moves the badge with it.
 * While the read is pending or failed there is no badge and the name is plain:
 * a bell that cannot count says nothing rather than a wrong number.
 *
 * The accessible name carries the count ("Notifications, 3 unread"); the badge
 * is `aria-hidden`, so a screen reader hears the count once. The caller's
 * stylesheet owns every class (the shell's `AppLayout.module.css`).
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
  const notifications = useQuery({
    queryKey: NOTIFICATIONS_QUERY_KEY,
    queryFn: fetchNotifications,
  });
  const count = notifications.data?.length ?? 0;
  const shown = count > BADGE_CAP ? `${BADGE_CAP}+` : String(count);

  return (
    <NavLink to="/notifications" className={className}>
      <BellIcon className={iconClassName} size={iconSize} />
      <span className={`visually-hidden ${labelClassName}`}>
        {count === 0 ? "Notifications" : `Notifications, ${shown} unread`}
      </span>
      {count === 0 ? null : (
        <span className={badgeClassName} aria-hidden="true" data-unread-badge>
          {shown}
        </span>
      )}
    </NavLink>
  );
}

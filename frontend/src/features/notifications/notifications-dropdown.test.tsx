/**
 * Brief 52, deliverable 3: the bell opens a dropdown of the five newest
 * notifications (decisions 4, 6 and 9).
 *
 * - **A popover anchored under the bell**, closed by a click away and by
 *   Escape (focus back on the bell), not a modal and not a page.
 * - **Top to bottom:** the title "<N> Notifications" (N the exact uncleared
 *   count, "99+" above 99), the five newest rows each with its own Clear, then
 *   one row holding **Clear all** and **View all**.
 * - **Clear all clears every notification**, not only the five shown: the
 *   cached list empties at once and a failure puts the snapshot back.
 * - **A row click closes it**; the empty state reads "You have no
 *   notifications."
 *
 * The rows are `NotificationRow`, and the list is `NOTIFICATIONS_QUERY_KEY`,
 * so the page, the badge and the dropdown can never disagree.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { renderAppAt } from "../../test/app-route";
import { readSrcFile } from "../../test/css";
import {
  actorProfilesStub,
  clearAllStub,
  clearStub,
  followNotification,
  notificationsStub,
  picksSettledNotification,
  testNotification,
} from "../../test/notifications";
import { usernameForId } from "../../test/users";
import { NOTIFICATIONS_QUERY_KEY } from "./api";

/** `count` notifications, newest first; actor `10 + n` so each row names itself. */
function listOf(count: number) {
  return Array.from({ length: count }, (_, index) =>
    followNotification({ id: index + 1, actor_user_id: 11 + index }),
  );
}

async function openDropdown(
  count: number,
  extra: Parameters<typeof renderAppAt>[2] = [],
) {
  const user = userEvent.setup();
  const list = notificationsStub(listOf(count));
  const clear = clearStub();
  const clearAll = clearAllStub();
  const app = renderAppAt("/", "member", [
    list.handler,
    clear.handler,
    clearAll.handler,
    actorProfilesStub().handler,
    ...extra,
  ]);
  const bell = await screen.findByRole("button", {
    name: count === 0 ? "Notifications" : /^Notifications, \d\+? unread$/,
  });
  await user.click(bell);
  return { user, app, list, clear, clearAll, bell };
}

describe("opening and closing", () => {
  it("is closed until the bell is pressed, and the bell says so", async () => {
    const user = userEvent.setup();
    renderAppAt("/", "member", [notificationsStub(listOf(2)).handler]);
    const bell = await screen.findByRole("button", {
      name: "Notifications, 2 unread",
    });

    expect(bell).toHaveAttribute("aria-haspopup", "dialog");
    expect(bell).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("dialog")).toBeNull();

    await user.click(bell);

    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    expect(bell).toHaveAttribute("aria-expanded", "true");
  });

  it("closes when the bell is pressed again", async () => {
    const { user, bell } = await openDropdown(2);
    await screen.findByRole("dialog");

    await user.click(bell);

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(bell).toHaveAttribute("aria-expanded", "false");
  });

  it("closes on Escape and puts focus back on the bell", async () => {
    const { user, bell } = await openDropdown(2);
    await screen.findByRole("dialog");
    await user.tab();

    await user.keyboard("{Escape}");

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(bell).toHaveFocus();
  });

  it("closes on a click away, and not on a click inside", async () => {
    const { user } = await openDropdown(2);
    const panel = await screen.findByRole("dialog");

    await user.click(within(panel).getByRole("heading"));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.click(screen.getByRole("main"));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes when focus moves to something outside it", async () => {
    await openDropdown(2);
    await screen.findByRole("dialog");

    screen.getByRole("button", { name: "Account menu" }).focus();

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("is a non-modal dialog named by its title", async () => {
    await openDropdown(3);

    const panel = await screen.findByRole("dialog", {
      name: "3 Notifications",
    });
    expect(panel).not.toHaveAttribute("aria-modal", "true");
    expect(
      within(panel).getByRole("heading", { name: "3 Notifications" }),
    ).toBeInTheDocument();
  });
});

describe("the title", () => {
  it.each([
    [1, "1 Notification"],
    [3, "3 Notifications"],
    [7, "7 Notifications"],
    [99, "99 Notifications"],
    [100, "99+ Notifications"],
    [140, "99+ Notifications"],
  ])("reads %i uncleared as %s", async (count, title) => {
    await openDropdown(count);

    expect(
      await screen.findByRole("dialog", { name: title }),
    ).toBeInTheDocument();
  });

  it("says plain Notifications and You have no notifications. when there are none", async () => {
    await openDropdown(0);

    const panel = await screen.findByRole("dialog", { name: "Notifications" });
    expect(
      within(panel).getByText("You have no notifications."),
    ).toBeInTheDocument();
    expect(within(panel).queryAllByRole("listitem")).toHaveLength(0);
  });
});

describe("the five newest", () => {
  it("shows five rows of seven, newest first, each with its own Clear", async () => {
    await openDropdown(7);
    const panel = await screen.findByRole("dialog", {
      name: "7 Notifications",
    });

    await within(panel).findByText(usernameForId(11));
    const rows = within(panel).getAllByRole("listitem");
    expect(rows).toHaveLength(5);
    [11, 12, 13, 14, 15].forEach((actor, index) => {
      expect(rows[index]).toHaveTextContent(usernameForId(actor));
      expect(
        within(rows[index]).getByRole("button", {
          name: `Clear this notification from ${usernameForId(actor)}`,
        }),
      ).toBeInTheDocument();
    });
    expect(within(panel).queryByText(usernameForId(16))).toBeNull();
  });

  it("words a picks_settled row the way the page does", async () => {
    const user = userEvent.setup();
    const list = notificationsStub([
      picksSettledNotification({ won: 6, lost: 4 }),
    ]);
    renderAppAt("/", "member", [list.handler, clearAllStub().handler]);
    await user.click(
      await screen.findByRole("button", { name: /^Notifications, 1 unread/ }),
    );

    const panel = await screen.findByRole("dialog");
    expect(within(panel).getByRole("link", { name: /6/ })).toBeInTheDocument();
  });

  it("clears one row at once, and the title and the badge follow", async () => {
    const { user, clear, list } = await openDropdown(7);
    const panel = await screen.findByRole("dialog", {
      name: "7 Notifications",
    });
    await within(panel).findByText(usernameForId(11));
    // What the server will hold once the clear lands, for the refetch after it.
    list.answerWith(listOf(7).filter((entry) => entry.id !== 2));

    await user.click(
      within(panel).getByRole("button", {
        name: `Clear this notification from ${usernameForId(12)}`,
      }),
    );

    await waitFor(() => expect(clear.calls).toEqual([2]));
    expect(
      await screen.findByRole("dialog", { name: "6 Notifications" }),
    ).toBeInTheDocument();
    // The sixth notification slides into the five.
    expect(
      await within(panel).findByText(usernameForId(16)),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Notifications, 5+ unread" }),
    ).toBeInTheDocument();
  });
});

describe("Clear all", () => {
  it("clears every notification, not only the five shown, before the request returns", async () => {
    const { user, list, clearAll } = await openDropdown(7);
    const panel = await screen.findByRole("dialog", {
      name: "7 Notifications",
    });
    const release = clearAll.hold();

    await user.click(within(panel).getByRole("button", { name: "Clear all" }));

    await waitFor(() =>
      expect(
        within(panel).getByText("You have no notifications."),
      ).toBeInTheDocument(),
    );
    expect(clearAll.calls).toHaveLength(1);
    expect(
      screen.getByRole("button", { name: "Notifications" }),
    ).toBeInTheDocument();
    expect(document.querySelector("[data-unread-badge]")).toBeNull();

    list.answerWith([]);
    release();
    await waitFor(() => expect(clearAll.calls).toHaveLength(1));
  });

  it("is on the last row, beside View all, after the list", async () => {
    await openDropdown(3);
    const panel = await screen.findByRole("dialog", {
      name: "3 Notifications",
    });

    const controls = [
      ...panel.querySelectorAll<HTMLElement>("a[href], button"),
    ].map((el) => el.textContent?.trim());
    expect(controls.slice(-2)).toEqual(["Clear all", "View all"]);
    expect(
      within(panel).getByRole("link", { name: "View all" }),
    ).toHaveAttribute("href", "/notifications");
  });

  it("puts the list back and says so when the request fails", async () => {
    const { user, app, clearAll } = await openDropdown(7);
    const panel = await screen.findByRole("dialog", {
      name: "7 Notifications",
    });
    const release = clearAll.hold();
    clearAll.fail();

    await user.click(within(panel).getByRole("button", { name: "Clear all" }));
    await waitFor(() =>
      expect(
        within(panel).getByText("You have no notifications."),
      ).toBeInTheDocument(),
    );
    release();

    expect(
      await within(panel).findByText(/could not clear your notifications/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("dialog", { name: "7 Notifications" }),
    ).toBeInTheDocument();
    expect(
      (app.queryClient.getQueryData(NOTIFICATIONS_QUERY_KEY) as unknown[]).map(
        (n) => (n as { id: number }).id,
      ),
    ).toEqual([1, 2, 3, 4, 5, 6, 7]);
  });

  it("keeps focus inside the dropdown when the control it was on goes away", async () => {
    const { user } = await openDropdown(2);
    const panel = await screen.findByRole("dialog", {
      name: "2 Notifications",
    });

    await user.click(within(panel).getByRole("button", { name: "Clear all" }));

    await waitFor(() =>
      expect(panel).toContainElement(document.activeElement as HTMLElement),
    );
  });
});

describe("leaving through a row", () => {
  it("closes when an actor link is followed", async () => {
    const { user, app } = await openDropdown(2);
    const panel = await screen.findByRole("dialog", {
      name: "2 Notifications",
    });

    await user.click(
      await within(panel).findByRole("link", { name: usernameForId(11) }),
    );

    await waitFor(() =>
      expect(app.router.state.location.pathname).toBe("/profile/11"),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes when View all is followed, and lands on the page", async () => {
    const { user, app } = await openDropdown(2);
    const panel = await screen.findByRole("dialog", {
      name: "2 Notifications",
    });

    await user.click(within(panel).getByRole("link", { name: "View all" }));

    await waitFor(() =>
      expect(app.router.state.location.pathname).toBe("/notifications"),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes when the route changes under it", async () => {
    const { app } = await openDropdown(2);
    await screen.findByRole("dialog");

    await app.router.navigate("/search");

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("one list, shared", () => {
  it("reads the entry the bell reads, and opening it revalidates that one entry", async () => {
    const { app, list } = await openDropdown(3);
    await screen.findByRole("dialog", { name: "3 Notifications" });
    await waitFor(() => expect(app.queryClient.isFetching()).toBe(0));

    expect(
      app.queryClient
        .getQueryCache()
        .findAll({ queryKey: NOTIFICATIONS_QUERY_KEY }),
    ).toHaveLength(1);
    // The bell's read, then one more when the dropdown mounts: the list has no
    // polling, so opening it is when a new arrival is picked up.
    expect(list.requests).toHaveLength(2);
  });

  it("shows a new arrival when the list is refetched", async () => {
    const { app, list } = await openDropdown(1);
    await screen.findByRole("dialog", { name: "1 Notification" });

    list.answerWith([
      testNotification({ id: 9, type: "follow", actor_user_id: 12 }),
      ...listOf(1),
    ]);
    await app.queryClient.invalidateQueries({
      queryKey: NOTIFICATIONS_QUERY_KEY,
    });

    expect(
      await screen.findByRole("dialog", { name: "2 Notifications" }),
    ).toBeInTheDocument();
  });
});

describe("the dropdown's look", () => {
  it("fits 360 px: its width is the viewport less a margin, from tokens", () => {
    const css = readSrcFile("components/ui/Popover.module.css");

    expect(css).toMatch(
      /max-width:\s*calc\(100vw\s*-\s*2\s*\*\s*var\(--space-2\)\)/,
    );
    expect(css).toMatch(/background-color:\s*var\(--color-surface\)/);
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b|rgb\(/i);
  });
});

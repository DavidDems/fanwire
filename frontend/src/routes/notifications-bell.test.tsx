/**
 * Brief 52, deliverable 2: the bell is one header control, for a signed-in
 * active account only, at every width, with a red unread badge.
 *
 * - **One bell**, a button that opens the dropdown (deliverable 3; its page is
 *   `View all`) in the header after Search and
 *   before the Account menu. It is not in the primary nav (no "two links, one
 *   shown" pair) and no longer waits on `usePredictionsAvailable()`.
 * - **Unread means not cleared** (decision 1): the count is the length of the
 *   list the page already reads (`NOTIFICATIONS_QUERY_KEY`, one request). 1 to
 *   5 show as the number, more as `5+`, none shows no badge.
 * - **The accessible name carries the count** ("Notifications, 3 unread"); the
 *   badge itself is `aria-hidden`.
 * - **Tokens, not literals**: the badge's colours are `--color-notify` and
 *   `--color-on-notify` (`tokens.test.ts` owns their contrast).
 */
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderAppAt, type Visitor } from "../test/app-route";
import { readSrcFile } from "../test/css";
import { predictionsOn } from "../test/predictions";
import { NOTIFICATIONS_QUERY_KEY } from "../features/notifications/api";
import { notificationsStub, testNotification } from "../test/notifications";

function header(): HTMLElement {
  return screen.getByRole("banner");
}

function nav(): HTMLElement {
  return screen.getByRole("navigation", { name: "Primary" });
}

function manyNotifications(count: number) {
  return Array.from({ length: count }, (_, index) =>
    testNotification({ id: index + 1 }),
  );
}

async function showHome(as: Visitor, count = 0, predictions = false) {
  const stub = notificationsStub(manyNotifications(count));
  const app = renderAppAt("/", as, [
    stub.handler,
    ...(predictions ? [predictionsOn().handler] : []),
  ]);
  await screen.findByRole("heading", { name: /^feed$/i });
  return { app, stub };
}

/** The header's bell: a button whose name starts with "Notifications". */
function bell(): HTMLElement {
  return within(header()).getByRole("button", { name: /^Notifications/ });
}

describe("who sees the bell", () => {
  it.each([false, true])(
    "shows a signed-in member one bell in the header, not in the nav (predictions %s)",
    async (predictions) => {
      await showHome("member", 0, predictions);
      await within(header()).findByRole("button", { name: "Account menu" });

      expect(bell()).toHaveAttribute("aria-haspopup", "dialog");
      expect(
        within(header()).getAllByRole("button", { name: /^Notifications/ }),
      ).toHaveLength(1);
      expect(
        within(nav()).queryByRole("button", { name: /^Notifications/ }),
      ).toBeNull();
    },
  );

  it.each<Visitor>(["anonymous", "newcomer", "deactivated"])(
    "shows a %s visitor no bell anywhere",
    async (as) => {
      renderAppAt("/", as);
      await waitFor(() => expect(header()).toBeInTheDocument());
      await new Promise((resolve) => setTimeout(resolve, 50));

      expect(
        screen.queryByRole("button", { name: /^Notifications/ }),
      ).toBeNull();
    },
  );

  it("sits after Search and before the Account menu, at every width (not a phones-only link)", async () => {
    await showHome("member");
    const menu = await within(header()).findByRole("button", {
      name: "Account menu",
    });

    const order = [
      ...header().querySelectorAll<HTMLElement>("a[href], button"),
    ];
    const search = within(header()).getByRole("link", { name: "Search" });
    expect(order.indexOf(search)).toBeLessThan(order.indexOf(bell()));
    expect(order.indexOf(bell())).toBeLessThan(order.indexOf(menu));

    const css = readSrcFile("routes/AppLayout.module.css");
    // `.headerLink` is display: none from 40em; the bell must not use it.
    expect(bell().className).not.toMatch(/headerLink/);
    expect(css).toMatch(/\.bell\b/);
  });
});

describe("the unread badge", () => {
  it("shows no badge and a plain name when nothing is uncleared", async () => {
    await showHome("member", 0);
    await waitFor(() =>
      expect(
        within(header()).getByRole("button", { name: "Notifications" }),
      ).toBeInTheDocument(),
    );

    expect(bell().querySelector("[data-unread-badge]")).toBeNull();
  });

  it.each([
    [1, "1"],
    [3, "3"],
    [5, "5"],
    [6, "5+"],
    [40, "5+"],
  ])(
    "counts %i uncleared as %s, in the name and on the badge",
    async (count, shown) => {
      await showHome("member", count);

      const link = await within(header()).findByRole("button", {
        name: `Notifications, ${shown} unread`,
      });
      const badge = link.querySelector("[data-unread-badge]");
      expect(badge).not.toBeNull();
      expect(badge?.textContent).toBe(shown);
      expect(badge).toHaveAttribute("aria-hidden", "true");
    },
  );

  it("reads the one list the page reads: one cache entry for the shell and the page", async () => {
    const { app } = await showHome("member", 3);
    await within(header()).findByRole("button", {
      name: "Notifications, 3 unread",
    });

    await app.router.navigate("/notifications");
    await screen.findByRole("heading", { name: /^notifications$/i });
    await waitFor(() => expect(app.queryClient.isFetching()).toBe(0));

    expect(
      app.queryClient
        .getQueryCache()
        .findAll({ queryKey: NOTIFICATIONS_QUERY_KEY }),
    ).toHaveLength(1);
    expect(
      within(header()).getByRole("button", { name: "Notifications, 3 unread" }),
    ).toBeInTheDocument();
  });
});

describe("the badge's colours", () => {
  it("come from the notify tokens, with no colour literal", () => {
    const css = readSrcFile("routes/AppLayout.module.css");
    const badge = /\.badge\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";

    expect(badge).toMatch(/background-color:\s*var\(--color-notify\)/);
    expect(badge).toMatch(/color:\s*var\(--color-on-notify\)/);
    expect(badge).not.toMatch(/#[0-9a-f]{3,8}\b|rgb\(/i);
  });
});

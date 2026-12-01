/**
 * FRONTEND-068: the `picks_settled` row of `NotificationRow`, through the
 * page (`NotificationsPage`), as `ClearNotification.test.tsx` renders it.
 *
 * - **No actor.** A `picks_settled` row has no actor to show: its actor query
 *   is disabled (no `GET /users/{id}` at all, whatever `actor_user_id` holds)
 *   and it renders no actor link.
 * - **One link.** Its text is one link, `picksSettledText`'s sentence
 *   (`picks-settled.test.ts`), to `/profile/<recipient_user_id>#picks`: the
 *   own id, already in the row, so no read is made for it either. The lone
 *   void reads "Your pick was not counted: the game was postponed." (the
 *   Director's decision: NOTIFICATIONS-003 exposes only `void_nba_game_id`,
 *   and no cheap read names its teams).
 * - **Clear** is named "Clear this notification about your picks" and still
 *   clears through the page's mutation.
 * - The follow, reply, repost and unknown-type rows are unchanged
 *   (`NotificationsPage.test.tsx`, `ClearNotification.test.tsx`); a follow
 *   beside a picks row still reads its own actor, once.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import {
  FakeAuthService,
  profileFound,
  renderWithAuth,
  testSession,
} from "../../test/auth";
import {
  ACTOR_USER_ID,
  RECIPIENT_USER_ID,
  actorProfilesStub,
  clearStub,
  followNotification,
  notificationsStub,
  picksSettledNotification,
  preferenceStub,
} from "../../test/notifications";
import { server } from "../../test/server";
import { usernameForId } from "../../test/users";
import { NotificationsPage } from "./NotificationsPage";

type NotificationOut = components["schemas"]["NotificationOut"];

const PICKS_HREF = `/profile/${RECIPIENT_USER_ID}#picks`;
const SIX_FOUR = "Your picks: 6 won, 4 lost · +68 points";
const CLEAR_NAME = "Clear this notification about your picks";

function renderList(notifications: NotificationOut[]) {
  const list = notificationsStub(notifications);
  const clear = clearStub();
  const actors = actorProfilesStub();
  server.use(
    list.handler,
    clear.handler,
    actors.handler,
    ...preferenceStub(true).handlers,
    profileFound(),
  );
  renderWithAuth(<NotificationsPage />, {
    authService: new FakeAuthService({ session: testSession() }),
    route: "/notifications",
  });
  return { list, clear, actors, user: userEvent.setup() };
}

/** Let any query a row would start start, and answer. */
async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 50));
}

function rowOf(element: HTMLElement): HTMLElement {
  const row = element.closest("li");
  expect(row, "the notification's row").not.toBeNull();
  return row as HTMLElement;
}

describe("a picks_settled row", () => {
  it("is one link to the recipient's own picks, reading the counts", async () => {
    renderList([picksSettledNotification()]);

    const link = await screen.findByRole("link", { name: SIX_FOUR });
    expect(link).toHaveAttribute("href", PICKS_HREF);

    const row = rowOf(link);
    expect(within(row).getAllByRole("link")).toEqual([link]);
    const paragraph = link.closest("p");
    expect(paragraph, "the row's text").not.toBeNull();
    expect((paragraph?.textContent ?? "").trim()).toBe(SIX_FOUR);
  });

  it("appends one not counted", async () => {
    renderList([picksSettledNotification({ voided: 1 })]);

    const link = await screen.findByRole("link", {
      name: `${SIX_FOUR} · 1 not counted`,
    });
    expect(link).toHaveAttribute("href", PICKS_HREF);
  });

  it("words a lone void without naming the game, and still links to the picks", async () => {
    renderList([
      picksSettledNotification({
        won: 0,
        lost: 0,
        voided: 1,
        points: 0,
        void_nba_game_id: 22600012,
      }),
    ]);

    const link = await screen.findByRole("link", {
      name: "Your pick was not counted: the game was postponed.",
    });
    expect(link).toHaveAttribute("href", PICKS_HREF);
  });

  it("words several voids alone", async () => {
    renderList([
      picksSettledNotification({ won: 0, lost: 0, voided: 2, points: 0 }),
    ]);

    expect(
      await screen.findByRole("link", {
        name: "Your picks: 2 not counted: the games were postponed.",
      }),
    ).toHaveAttribute("href", PICKS_HREF);
  });

  it("makes no GET /users/{id} read and shows no actor", async () => {
    const { actors } = renderList([
      picksSettledNotification({}, { id: 1 }),
      picksSettledNotification({ won: 2, lost: 1, points: 25 }, { id: 2 }),
    ]);

    await screen.findByRole("link", { name: SIX_FOUR });
    await settle();

    expect(actors.requests).toEqual([]);
    expect(screen.queryByText("Someone")).toBeNull();
    expect(screen.queryByText(usernameForId(RECIPIENT_USER_ID))).toBeNull();
    expect(
      screen
        .getAllByRole("link")
        .filter((link) =>
          /^\/profile\/\d+$/.test(link.getAttribute("href") ?? ""),
        ),
    ).toEqual([]);
  });

  it("ignores whatever actor_user_id holds", async () => {
    const { actors } = renderList([
      picksSettledNotification({}, { actor_user_id: ACTOR_USER_ID }),
    ]);

    await screen.findByRole("link", { name: SIX_FOUR });
    await settle();

    expect(actors.requests).toEqual([]);
    expect(screen.queryByText(usernameForId(ACTOR_USER_ID))).toBeNull();
  });

  it("leaves a follow beside it reading its own actor, once", async () => {
    const { actors } = renderList([
      followNotification({ id: 10, actor_user_id: ACTOR_USER_ID }),
      picksSettledNotification({}, { id: 20 }),
    ]);

    await screen.findByRole("link", { name: SIX_FOUR });
    expect(
      await screen.findByRole("link", { name: usernameForId(ACTOR_USER_ID) }),
    ).toHaveAttribute("href", `/profile/${ACTOR_USER_ID}`);
    await settle();

    expect(actors.requests).toEqual([ACTOR_USER_ID]);
  });
});

describe("its Clear button", () => {
  it("is named Clear this notification about your picks", async () => {
    renderList([picksSettledNotification()]);

    const link = await screen.findByRole("link", { name: SIX_FOUR });

    expect(
      within(rowOf(link)).getByRole("button", { name: CLEAR_NAME }),
    ).toBeInTheDocument();
  });

  it("clears the entry through the page's mutation", async () => {
    const follow = followNotification({ id: 10, actor_user_id: ACTOR_USER_ID });
    const { list, clear, user } = renderList([
      follow,
      picksSettledNotification({}, { id: 20 }),
    ]);

    await screen.findByRole("link", { name: SIX_FOUR });
    // The page refetches the list after the clear: answer as the server
    // would once the row is cleared (as ClearNotification.test.tsx does).
    list.answerWith([follow]);
    await user.click(screen.getByRole("button", { name: CLEAR_NAME }));

    await waitFor(() =>
      expect(screen.queryByRole("link", { name: SIX_FOUR })).toBeNull(),
    );
    expect(clear.calls).toEqual([20]);
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
  });
});

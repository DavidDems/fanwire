/**
 * Brief 52 deliverable 4, the `like` part (ADR 0055): a `like` row reads
 * "<actor> liked your post." and its "your post" opens the liked post's thread
 * at `/posts/<reference_id>`, as a reply or repost row does; the actor links to
 * their profile. It is not the generic "sent you a notification" row.
 */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  FakeAuthService,
  profileFound,
  renderWithAuth,
  testSession,
} from "../../test/auth";
import {
  ACTOR_USER_ID,
  REFERENCED_POST_ID,
  actorProfilesStub,
  clearStub,
  likeNotification,
  notificationsStub,
  preferenceStub,
} from "../../test/notifications";
import { server } from "../../test/server";
import { usernameForId } from "../../test/users";
import { NotificationsPage } from "./NotificationsPage";

function renderList(notifications: ReturnType<typeof likeNotification>[]) {
  server.use(
    notificationsStub(notifications).handler,
    clearStub().handler,
    actorProfilesStub().handler,
    ...preferenceStub(true).handlers,
    profileFound(),
  );
  renderWithAuth(<NotificationsPage />, {
    authService: new FakeAuthService({ session: testSession() }),
    route: "/notifications",
  });
}

describe("a like row", () => {
  it("says who liked your post, with the post linked to its thread", async () => {
    renderList([likeNotification()]);

    const name = usernameForId(ACTOR_USER_ID);
    const actor = await screen.findByRole("link", { name });
    expect(actor).toHaveAttribute("href", `/profile/${ACTOR_USER_ID}`);

    const row = actor.closest("li") as HTMLElement;
    expect(
      within(row).getByRole("link", { name: "your post" }),
    ).toHaveAttribute("href", `/posts/${REFERENCED_POST_ID}`);
    expect((row.querySelector("p")?.textContent ?? "").trim()).toBe(
      `${name} liked your post.`,
    );
  });

  it("is named for its actor when cleared", async () => {
    renderList([likeNotification()]);

    expect(
      await screen.findByRole("button", {
        name: `Clear this notification from ${usernameForId(ACTOR_USER_ID)}`,
      }),
    ).toBeInTheDocument();
  });

  it("reads plain 'your post' when it has no reference", async () => {
    renderList([likeNotification({ reference_id: null })]);

    const name = usernameForId(ACTOR_USER_ID);
    const actor = await screen.findByRole("link", { name });
    const row = actor.closest("li") as HTMLElement;
    expect(within(row).queryByRole("link", { name: "your post" })).toBeNull();
    expect((row.querySelector("p")?.textContent ?? "").trim()).toBe(
      `${name} liked your post.`,
    );
  });
});

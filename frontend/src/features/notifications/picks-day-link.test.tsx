/**
 * Brief 52 deliverable 4: a `picks_settled` row that carries its game day
 * (`picks_day`) links to that day on the schedule, `/schedule?date=<day>`,
 * on the page and in the dropdown. A row without one (made before the day
 * existed) keeps its link to the recipient's own picks.
 */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import {
  FakeAuthService,
  profileFound,
  renderWithAuth,
  testSession,
} from "../../test/auth";
import {
  RECIPIENT_USER_ID,
  actorProfilesStub,
  clearStub,
  notificationsStub,
  picksSettledNotification,
  preferenceStub,
} from "../../test/notifications";
import { server } from "../../test/server";
import { NotificationsPage } from "./NotificationsPage";

type NotificationOut = components["schemas"]["NotificationOut"];

const SIX_FOUR = "Your picks: 6 won, 4 lost · +68 points";

function renderList(notifications: NotificationOut[]) {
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

describe("a picks_settled row's link", () => {
  it("goes to the game day on the schedule when the row carries one", async () => {
    renderList([picksSettledNotification({}, { picks_day: "2026-12-14" })]);

    const link = await screen.findByRole("link", { name: SIX_FOUR });
    expect(link).toHaveAttribute("href", "/schedule?date=2026-12-14");
    const row = link.closest("li") as HTMLElement;
    expect(within(row).getAllByRole("link")).toEqual([link]);
  });

  it("keeps the link to the recipient's picks when the row has no day", async () => {
    renderList([picksSettledNotification({}, { picks_day: null })]);

    expect(await screen.findByRole("link", { name: SIX_FOUR })).toHaveAttribute(
      "href",
      `/profile/${RECIPIENT_USER_ID}#picks`,
    );
  });
});

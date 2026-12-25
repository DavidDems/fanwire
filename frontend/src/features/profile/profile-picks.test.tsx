/**
 * FRONTEND-067: the picks on the two profiles, through the real route table
 * (`renderAppAt`), so the order is the page's, not a component's.
 *
 * - **Own profile** (`/profile/7`, signed in as `testProfile()`): the summary
 *   (`h1`), the record line (`PicksRecord`, for user 7), the description, the
 *   private date-of-birth list, the "Your picks" section (`section#picks`),
 *   then Settings.
 * - **Public profile** (`/profile/42`, signed in or not): the summary, the
 *   record line (for user 42), the description, and no picks section: the
 *   API has no read of another user's picks, so `GET /me/picks` is never
 *   asked.
 * - **Predictions off** (every predictions route 404, `test/server.ts`'s
 *   default): the own profile has no record line and no picks section, and
 *   its page holds what it held before this unit, in the same order.
 *
 * The record line's text and states are `picks-record.test.tsx`'s, the
 * section's `your-picks.test.tsx`'s. `renderAppAt` installs no token provider
 * (only `App.tsx` does), so a member's reads are signed with
 * `setTokenProvider`, reset after each test.
 */
import { screen, waitFor } from "@testing-library/react";
import {
  afterEach,
  beforeAll,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { setTokenProvider } from "../../api/client";
import { OWN_USER_ID, renderAppAt, type Visitor } from "../../test/app-route";
import { TEST_ID_TOKEN, profileFound, testProfile } from "../../test/auth";
import {
  MY_PICKS_SEASON,
  NOV_28_NOON,
  clockAt,
  myPicksAre,
  recordIs,
  recordUserId,
  visibleText,
} from "../../test/my-picks";
import { predictionsOn, predictionsSettled } from "../../test/predictions";
import { VIEWED_USER_ID, publicProfile } from "../../test/users";

const OWN_DESCRIPTION = "Picks with my heart, every single night.";
const PUBLIC_DESCRIPTION = publicProfile().description as string;
const RECORD_TEXT = "38–21 · 412 pts · our prediction 35–24 on the same picks";
const HIDDEN = "Picks this season:";

beforeAll(async () => {
  // Transform the lazy page once, before any timed `findBy…`.
  await import("./ProfilePage");
}, 30_000);

beforeEach(() => {
  clockAt(NOV_28_NOON);
});

afterEach(() => {
  setTokenProvider(() => null);
  vi.useRealTimers();
});

function open(path: string, as: Visitor, withPredictions = true) {
  setTokenProvider(() => (as === "member" ? TEST_ID_TOKEN : null));
  const record = recordIs();
  const picks = myPicksAre();
  const handlers = [
    profileFound(testProfile({ description: OWN_DESCRIPTION })),
    ...(withPredictions
      ? [predictionsOn().handler, record.handler, picks.handler]
      : []),
  ];
  const app = renderAppAt(path, as, handlers);
  return { app, record, picks };
}

/** The record line's `<p>`, once it has answered. */
async function recordLine(): Promise<HTMLElement> {
  const hidden = await screen.findByText(HIDDEN);
  const p = hidden.closest("p");
  expect(p).not.toBeNull();
  return p as HTMLElement;
}

/** Does `first` come before `second` in the document? */
function before(first: Element, second: Element): boolean {
  return Boolean(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

function inOrder(elements: Element[]): void {
  for (let index = 1; index < elements.length; index += 1) {
    expect(
      before(elements[index - 1], elements[index]),
      `element ${index - 1} does not come before element ${index}`,
    ).toBe(true);
  }
}

function paragraph(text: string): HTMLElement {
  const found = [...document.querySelectorAll("p")].filter(
    (p) => (p.textContent ?? "").trim() === text,
  );
  expect(found, `no single <p> reads ${text}`).toHaveLength(1);
  return found[0];
}

describe("the own profile", () => {
  it("reads summary, record, description, date of birth, Your picks, Settings, in that order", async () => {
    open(`/profile/${OWN_USER_ID}`, "member");

    const heading = await screen.findByRole(
      "heading",
      { level: 1, name: testProfile().username },
      { timeout: 5000 },
    );
    const record = await recordLine();
    const picks = await screen.findByRole("region", { name: "Your picks" });
    const settings = await screen.findByRole("heading", { name: "Settings" });

    expect(visibleText(record)).toBe(RECORD_TEXT);
    expect(picks.id).toBe("picks");
    inOrder([
      heading,
      record,
      paragraph(OWN_DESCRIPTION),
      screen.getByText("Date of birth"),
      picks,
      settings,
    ]);
  });

  it("puts the record line right after the summary card", async () => {
    open(`/profile/${OWN_USER_ID}`, "member");

    const heading = await screen.findByRole(
      "heading",
      { level: 1, name: testProfile().username },
      { timeout: 5000 },
    );
    const record = await recordLine();
    const card = heading.closest("header")?.parentElement as HTMLElement;

    expect(card).not.toBeNull();
    expect(card.nextElementSibling).toBe(record);
  });

  it("reads the viewer's own record and picks, in the current season", async () => {
    const { record, picks } = open(`/profile/${OWN_USER_ID}`, "member");
    await recordLine();
    await screen.findByRole("region", { name: "Your picks" });

    expect(record.requests.map((each) => recordUserId(each.path))).toEqual([
      OWN_USER_ID,
    ]);
    expect(record.requests[0].query.get("season")).toBe(MY_PICKS_SEASON);
    await waitFor(() => expect(picks.requests.length).toBeGreaterThan(0));
    expect(picks.requests[0].query.get("season")).toBe(MY_PICKS_SEASON);
    expect(picks.requests[0].authorization).toBe(`Bearer ${TEST_ID_TOKEN}`);
  });

  it("is as before with predictions off: no record line, no picks section", async () => {
    const { app } = open(`/profile/${OWN_USER_ID}`, "member", false);
    const heading = await screen.findByRole(
      "heading",
      { level: 1, name: testProfile().username },
      { timeout: 5000 },
    );
    await screen.findByRole("heading", { name: "Settings" });
    await predictionsSettled(app.queryClient, () => 1);

    expect(screen.queryByText(HIDDEN)).toBeNull();
    expect(screen.queryByRole("region", { name: "Your picks" })).toBeNull();
    expect(document.getElementById("picks")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();

    const page = heading.closest("header")?.parentElement
      ?.parentElement as HTMLElement;
    const children = [...page.children];
    expect(children).toHaveLength(5);
    expect(children[1]).toBe(paragraph(OWN_DESCRIPTION));
    expect(children[2].tagName).toBe("DL");
    expect(children[3]).toBe(screen.getByRole("region", { name: "Posts" }));
    expect(children[4]).toBe(
      screen.getByRole("heading", { name: "Settings" }).closest("section"),
    );
  });
});

describe("a public profile", () => {
  it.each(["member", "anonymous"] as const)(
    "reads summary, record, description, and has no picks section (%s)",
    async (as) => {
      const { record, picks, app } = open(`/profile/${VIEWED_USER_ID}`, as);

      const heading = await screen.findByRole(
        "heading",
        { level: 1 },
        { timeout: 5000 },
      );
      const line = await recordLine();
      await predictionsSettled(app.queryClient, () => record.requests.length);

      expect(visibleText(line)).toBe(RECORD_TEXT);
      inOrder([heading, line, paragraph(PUBLIC_DESCRIPTION)]);
      expect(
        (heading.closest("header")?.parentElement as HTMLElement)
          .nextElementSibling,
      ).toBe(line);
      expect(screen.queryByRole("region", { name: "Your picks" })).toBeNull();
      expect(document.getElementById("picks")).toBeNull();
      expect(picks.requests).toEqual([]);
    },
  );

  it("reads the viewed user's record, not the viewer's", async () => {
    const { record } = open(`/profile/${VIEWED_USER_ID}`, "member");
    await recordLine();

    expect(record.requests.map((each) => recordUserId(each.path))).toEqual([
      VIEWED_USER_ID,
    ]);
    expect(record.requests[0].query.get("season")).toBe(MY_PICKS_SEASON);
  });
});

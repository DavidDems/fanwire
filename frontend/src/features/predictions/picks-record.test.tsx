/**
 * FRONTEND-067: a user's season record, one line on their profile (ADR 0040
 * item 16). `features/predictions/PicksRecord.tsx` exports
 * `PicksRecord({ userId }: { userId: number })`.
 *
 * - It reads `GET /predictions/users/{user_id}/record?season=<season>`, the
 *   season the current Eastern day falls in (`periods.ts`: a season starts on
 *   1 August, Eastern).
 * - It renders one `<p>`: the visually hidden "Picks this season:" (the
 *   `.visually-hidden` class of `components/ui/VisuallyHidden`) first, then
 *   the visible "38–21 · 412 pts · our prediction 35–24 on the same picks":
 *   won–lost with an en dash, the points by the viewer's locale ("1,204
 *   pts"), and our prediction's record from `vs_model`.
 * - Picks made while we had no prediction aren't compared, so when there are
 *   any the last part reads "our prediction 30–24 on 54 of them", and it is
 *   left out when none is compared.
 * - No element at all at 0–0 overall, while the read is pending, on a 404
 *   (predictions off) and on a failure: a secondary line, so a failure shows
 *   nothing, never an alert.
 *
 * Where the line sits on the two profiles is `profile-picks.test.tsx`'s.
 */
import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { createTestQueryClient, renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import {
  MY_PICKS_SEASON,
  NOV_28_NOON,
  clockAt,
  recordIs,
  recordUserId,
  testRecord,
  visibleText,
  type PickRecordOut,
} from "../../test/my-picks";
import { predictionsSettled } from "../../test/predictions";
import { PicksRecord } from "./PicksRecord";

const USER_ID = 42;
const HIDDEN = "Picks this season:";

afterEach(() => {
  vi.useRealTimers();
});

/** Every `<p>` that holds the record line's hidden lead. */
function recordLines(): HTMLParagraphElement[] {
  return [...document.body.querySelectorAll("p")].filter((p) =>
    (p.textContent ?? "").includes(HIDDEN),
  );
}

function renderRecord(record?: PickRecordOut, userId = USER_ID) {
  const stub = recordIs(record);
  server.use(stub.handler);
  const queryClient = createTestQueryClient();
  const view = renderWithProviders(<PicksRecord userId={userId} />, {
    queryClient,
  });
  return { stub, queryClient, view };
}

async function line(): Promise<HTMLElement> {
  const found = await screen.findByText(HIDDEN);
  const paragraph = found.closest("p");
  expect(paragraph, "the hidden lead is not inside a <p>").not.toBeNull();
  return paragraph as HTMLElement;
}

const NOT_COMPARED = { won: 0, lost: 0, model_won: 0, model_lost: 0 };

describe("the record line", () => {
  it("reads 38–21 · 412 pts · our prediction 35–24 on the same picks", async () => {
    clockAt(NOV_28_NOON);
    renderRecord();

    const p = await line();
    expect(p.tagName).toBe("P");
    expect(visibleText(p)).toBe(
      "38–21 · 412 pts · our prediction 35–24 on the same picks",
    );
  });

  it("is led by the visually hidden Picks this season:", async () => {
    clockAt(NOV_28_NOON);
    renderRecord();

    const p = await line();
    const hidden = p.querySelectorAll(".visually-hidden");
    expect(hidden).toHaveLength(1);
    expect(hidden[0].textContent).toBe(HIDDEN);
    expect((p.textContent ?? "").replace(/\s+/g, " ").trim()).toBe(
      "Picks this season: 38–21 · 412 pts · our prediction 35–24 on the same picks",
    );
  });

  it("is one <p>, and the only one", async () => {
    clockAt(NOV_28_NOON);
    renderRecord();

    await line();
    expect(recordLines()).toHaveLength(1);
  });

  it("formats the points by the viewer's locale: 1,204 pts", async () => {
    clockAt(NOV_28_NOON);
    renderRecord(
      testRecord({
        won: 104,
        lost: 77,
        points: 1204,
        vs_model: { won: 104, lost: 77, model_won: 110, model_lost: 71 },
      }),
    );

    expect(visibleText(await line())).toBe(
      "104–77 · 1,204 pts · our prediction 110–71 on the same picks",
    );
  });

  it("reads the record's own figures, none of them fixed", async () => {
    clockAt(NOV_28_NOON);
    renderRecord(
      testRecord({
        won: 3,
        lost: 0,
        points: 37,
        vs_model: { won: 3, lost: 0, model_won: 2, model_lost: 1 },
      }),
    );

    expect(visibleText(await line())).toBe(
      "3–0 · 37 pts · our prediction 2–1 on the same picks",
    );
  });

  it("leaves out our prediction when no pick was compared", async () => {
    clockAt(NOV_28_NOON);
    renderRecord(testRecord({ vs_model: NOT_COMPARED }));

    const p = await line();
    expect(visibleText(p)).toBe("38–21 · 412 pts");
    expect(p.textContent).not.toContain("our prediction");
  });

  it("says how many picks were compared when some were made with no prediction", async () => {
    clockAt(NOV_28_NOON);
    renderRecord(
      testRecord({
        vs_model: { won: 33, lost: 21, model_won: 30, model_lost: 24 },
      }),
    );

    expect(visibleText(await line())).toBe(
      "38–21 · 412 pts · our prediction 30–24 on 54 of them",
    );
  });

  it("shows a record of losses only: 0–4", async () => {
    clockAt(NOV_28_NOON);
    renderRecord(
      testRecord({ won: 0, lost: 4, points: 0, vs_model: NOT_COMPARED }),
    );

    expect(visibleText(await line())).toBe("0–4 · 0 pts");
  });
});

describe("the read", () => {
  it("asks for the user's record in the current season", async () => {
    clockAt(NOV_28_NOON);
    const { stub } = renderRecord();
    await line();

    expect(stub.requests).toHaveLength(1);
    expect(recordUserId(stub.requests[0].path)).toBe(USER_ID);
    expect(stub.requests[0].query.get("season")).toBe(MY_PICKS_SEASON);
  });

  it("asks for the viewed user, whoever that is", async () => {
    clockAt(NOV_28_NOON);
    const { stub } = renderRecord(undefined, 7);
    await line();

    expect(recordUserId(stub.requests[0].path)).toBe(7);
  });

  it("takes the season from the Eastern day: 23:00 on 31 July is still 2026-27", async () => {
    // 03:00 UTC on 1 August 2027 is 23:00 EDT on 31 July.
    clockAt("2027-08-01T03:00:00Z");
    const { stub } = renderRecord();
    await line();

    expect(stub.requests[0].query.get("season")).toBe("2026-27");
  });

  it("and from 1 August Eastern on, the next season: 2027-28", async () => {
    clockAt("2027-08-01T05:00:00Z");
    const { stub } = renderRecord();
    await line();

    expect(stub.requests[0].query.get("season")).toBe("2027-28");
  });
});

describe("no line at all", () => {
  it("for a user with no settled picks (0–0)", async () => {
    clockAt(NOV_28_NOON);
    const { stub, queryClient, view } = renderRecord(
      testRecord({
        won: 0,
        lost: 0,
        voided: 3,
        points: 0,
        accuracy: null,
        vs_model: NOT_COMPARED,
      }),
    );
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(screen.queryByText(HIDDEN)).toBeNull();
    expect(view.container.querySelector("p")).toBeNull();
  });

  it("while the read is pending", async () => {
    clockAt(NOV_28_NOON);
    const stub = recordIs();
    const release = stub.hold();
    server.use(stub.handler);
    const view = renderWithProviders(<PicksRecord userId={USER_ID} />);
    try {
      await vi.waitFor(() => expect(stub.requests).toHaveLength(1));

      expect(screen.queryByText(HIDDEN)).toBeNull();
      expect(view.container.querySelector("p")).toBeNull();
    } finally {
      release();
    }
  });

  it("on a 404 (predictions off)", async () => {
    clockAt(NOV_28_NOON);
    const stub = recordIs();
    stub.refuse(404, "Not Found");
    server.use(stub.handler);
    const queryClient = createTestQueryClient();
    const view = renderWithProviders(<PicksRecord userId={USER_ID} />, {
      queryClient,
    });
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(screen.queryByText(HIDDEN)).toBeNull();
    expect(view.container.innerHTML).toBe("");
  });

  it.each([
    ["a 500", (stub: ReturnType<typeof recordIs>) => stub.refuse(500)],
    [
      "a network failure",
      (stub: ReturnType<typeof recordIs>) => stub.disconnect(),
    ],
  ])("on %s, and no alert either", async (_name, fail) => {
    clockAt(NOV_28_NOON);
    const stub = recordIs();
    fail(stub);
    server.use(stub.handler);
    const queryClient = createTestQueryClient();
    const view = renderWithProviders(<PicksRecord userId={USER_ID} />, {
      queryClient,
    });
    await predictionsSettled(queryClient, () => stub.requests.length);

    expect(screen.queryByText(HIDDEN)).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(view.container.innerHTML).toBe("");
  });
});

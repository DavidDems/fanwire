/**
 * FRONTEND-083: "How the Fanwire Rating works" on the model record page
 * (`/predictions/model`), from `GET /ratings/method` (ADR 0058 item 4). Every
 * figure is the API's; none is typed in the page (0x08l "The record page").
 *
 * The interface this file pins:
 *
 * - A `section` labelled by an `h2` "How the Fanwire Rating works", after the
 *   record's own sections, holding: the inputs (a list), the fitted weights (a
 *   table of stat and weight, as sent), the windows (fit, validation, report),
 *   the fit date, and, from `scores`, the lineup forecast against elo-mov-1 on
 *   the report window (Brier of each and the difference with its interval).
 * - Unfitted (`fitted: false`, `fit` and `scores` null) it says the rating is
 *   not published yet and shows no weights, windows or scores.
 * - A 404 or a failed read: no section; the record page is unchanged.
 */
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderAppAt } from "../../test/app-route";
import { methodStub, testMethod, type MethodOut } from "../../test/ratings";
import { MODEL_RECORD_FULL, modelRecordStub } from "../../test/predictions";

function openRecord(method: () => MethodOut | null, fail = false) {
  const read = methodStub(method);
  if (fail) read.fail();
  renderAppAt("/predictions/model", "anonymous", [
    modelRecordStub(MODEL_RECORD_FULL).handler,
    read.handler,
  ]);
  return read;
}

async function section(): Promise<HTMLElement> {
  const heading = await screen.findByRole("heading", {
    level: 2,
    name: "How the Fanwire Rating works",
  });
  return heading.closest("section")!;
}

describe("How the Fanwire Rating works", () => {
  it("shows the inputs, the weights, the windows, the fit date and the scores, all from the read", async () => {
    const read = openRecord(() => testMethod());

    const root = await section();
    expect(read.requests).toHaveLength(1);
    expect(within(root).getByText(/per 100 possessions/)).toBeInTheDocument();
    const weights = within(root).getByRole("table", { name: "Fitted weights" });
    expect(
      within(weights).getByRole("row", { name: /pts\s*0\.31/ }),
    ).toBeInTheDocument();
    expect(
      within(weights).getByRole("row", { name: /tov\s*-0\.4/ }),
    ).toBeInTheDocument();
    expect(root).toHaveTextContent("1981-82 to 2004-05");
    expect(root).toHaveTextContent("2000-01 to 2004-05");
    expect(root).toHaveTextContent("2005-06 to 2025-26");
    expect(root).toHaveTextContent("2026-12-21");
    expect(root).toHaveTextContent("0.2");
    expect(root).toHaveTextContent("0.205");
    expect(root).toHaveTextContent("-0.005");
  });

  it("says it is not published yet while unfitted, with nothing fitted shown", async () => {
    openRecord(() => testMethod({ fitted: false, fit: null, scores: null }));

    const root = await section();
    expect(root).toHaveTextContent(/not published yet/i);
    expect(within(root).queryByRole("table")).not.toBeInTheDocument();
  });

  it.each([
    ["a 404", () => null, false],
    ["a failed read", () => testMethod(), true],
  ])("has no section for %s", async (_name, answer, fail) => {
    const read = openRecord(answer, fail);

    await screen.findByRole("heading", { level: 1 });
    await new Promise((resolve) => setTimeout(resolve, 60));
    expect(read.requests).toHaveLength(1);
    expect(
      screen.queryByRole("heading", { name: "How the Fanwire Rating works" }),
    ).not.toBeInTheDocument();
  });
});

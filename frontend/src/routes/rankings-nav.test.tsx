/**
 * FRONTEND-065: Rankings in the nav, Notifications in the phone header
 * (`wiki/GeneralContext/Decisions/0040-predictions-track-answers.md` item 15),
 * gated on predictions being available (`0048` item 3: the navigation change
 * ships with the launch), through the real route table.
 *
 * - **The gate.** The shell reads `GET /predictions/model` once
 *   (`0x08l-frontend-predictions.md` "The 404 switch"). While that read is
 *   pending, answers 404, or fails (a 500 or no answer at all), the nav and
 *   the header are exactly as before this unit: the nav Home, Stats,
 *   Schedule, Search, Notifications, then Sign out; Search the one
 *   sidebar-only item; the header's end Search, then the Account menu or
 *   Sign in, with no Notifications link. Once it answers 200, Rankings, the
 *   new order and the header's Notifications link appear together.
 * - **One read per app load**, never retried, and no other predictions
 *   route; the header's Notifications link adds no request of its own (there
 *   is no unread badge: the API has no read state).
 * - **One cached read.** The shell's read and `FRONTEND-063`'s record page
 *   share the key `["predictions", "model"]` and the data: opening
 *   `/predictions/model` after the shell has read the model costs no second
 *   request, and the page renders the record the shell's read stored.
 * - **No CSS reordering** (`layout.md` §1, `accessibility.md`: the visual
 *   order is the DOM order, WCAG 2.4.3): the shell's module uses no `order`,
 *   no `*-reverse` direction, no `dense` packing and no grid placement.
 *
 * What each element gets at each width (the bar's five cells, one Search and
 * one Notifications link shown per width, the header links' size) is
 * resolved from the CSS in `sidebar-nav.test.tsx`, beside the unavailable
 * state's cases.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { recordRequests } from "../test/compose";
import { renderAppAt, type AppRender, type Visitor } from "../test/app-route";
import { textOf } from "../test/compose-modal";
import { isAtRule, parseCss, readSrcFile, type CssBlock } from "../test/css";
import {
  MODEL_RECORD_FULL,
  modelRecordStub,
  predictionsOn,
  predictionsSettled,
  rankingsShown,
  type PredictionsStub,
} from "../test/predictions";
import styles from "./AppLayout.module.css";

/* ----------------------------------------------------------------- helpers */

function header(): HTMLElement {
  const banners = screen
    .getAllByRole("banner")
    .filter(
      (element) =>
        element.parentElement?.closest("main, article, aside, nav, section") ==
        null,
    );
  if (banners.length !== 1)
    throw new Error(`expected one page banner, found ${banners.length}`);
  return banners[0];
}

function nav(): HTMLElement {
  return screen.getByRole("navigation", { name: "Primary" });
}

/** The header's links named `name`, never the nav's. */
function headerLinks(name: string): HTMLElement[] {
  return within(header())
    .queryAllByRole("link", { name })
    .filter((link) => link.closest("nav") === null);
}

const FOCUSABLE = [
  "a[href]",
  "button",
  "input",
  "select",
  "textarea",
  "summary",
  "[tabindex]",
].join(", ");

function tabbables(): Element[] {
  return [...document.body.querySelectorAll(FOCUSABLE)].filter(
    (element) =>
      element.getAttribute("tabindex") !== "-1" &&
      !element.hasAttribute("disabled"),
  );
}

/** The end control of the header: the Account menu for a member, Sign in for a guest. */
function headerLast(as: Visitor): HTMLElement {
  return as === "member"
    ? within(header()).getByRole("button", { name: "Account menu" })
    : within(header()).getByRole("link", { name: "Sign in" });
}

/** Render `/` and wait for the feed and, for a member, the Account menu. */
async function showHome(
  as: Visitor,
  stub: PredictionsStub | null,
): Promise<AppRender> {
  const app = renderAppAt("/", as, stub === null ? [] : [stub.handler]);
  await screen.findByRole("heading", { name: /^feed$/i });
  if (as === "member") {
    await within(header()).findByRole("button", { name: "Account menu" });
  }
  return app;
}

/**
 * The shell as on main before this unit, exactly: the nav's links and items
 * in their old order, Search the one sidebar-only item, no Rankings anywhere,
 * and a header of the brand, Search and the Account menu or Sign in.
 */
function expectPreUnitShell(as: Visitor): void {
  const links = within(nav()).getAllByRole("link");
  expect(links.map(textOf)).toEqual([
    "Home",
    "Stats",
    "Schedule",
    "Search",
    "Notifications",
  ]);
  expect(links.map((link) => link.getAttribute("href"))).toEqual([
    "/",
    "/stats",
    "/schedule",
    "/search",
    "/notifications",
  ]);
  const items = within(nav()).getAllByRole("listitem");
  expect(items.map(textOf)).toEqual(
    as === "member"
      ? ["Home", "Stats", "Schedule", "Search", "Notifications", "Sign out"]
      : ["Home", "Stats", "Schedule", "Search", "Notifications"],
  );
  expect(
    items
      .filter((item) => item.classList.contains(styles.sidebarOnly))
      .map(textOf),
  ).toEqual(["Search"]);
  expect(screen.queryByRole("link", { name: "Rankings" })).toBeNull();

  expect(headerLinks("Notifications")).toEqual([]);
  const banner = header();
  expect(tabbables().filter((element) => banner.contains(element))).toEqual([
    within(banner).getByRole("link", { name: "fanwire" }),
    ...headerLinks("Search"),
    headerLast(as),
  ]);
  expect(headerLinks("Search")).toHaveLength(1);
}

/** The available-state shell: Rankings, the new order, the header's Notifications. */
function expectAvailableShell(as: Visitor): void {
  expect(within(nav()).getAllByRole("link").map(textOf)).toEqual([
    "Home",
    "Schedule",
    "Rankings",
    "Stats",
    "Search",
    "Notifications",
  ]);
  const banner = header();
  expect(tabbables().filter((element) => banner.contains(element))).toEqual([
    within(banner).getByRole("link", { name: "fanwire" }),
    ...headerLinks("Search"),
    ...headerLinks("Notifications"),
    headerLast(as),
  ]);
  expect(headerLinks("Search")).toHaveLength(1);
  expect(headerLinks("Notifications")).toHaveLength(1);
}

/* ---------------------------------------------------------------- the gate */

describe("the gate: the navigation change waits for predictions (0048 item 3)", () => {
  it.each<Visitor>(["member", "anonymous"])(
    "while the availability read is pending, a %s visitor sees the shell as before; once it answers 200, the new one",
    async (as) => {
      const stub = predictionsOn();
      const release = stub.hold();
      try {
        await showHome(as, stub);
        await waitFor(() => expect(stub.requests).toHaveLength(1));

        expectPreUnitShell(as);
      } finally {
        release();
      }

      await rankingsShown();
      expectAvailableShell(as);
    },
  );

  it.each<[string, (stub: PredictionsStub) => void]>([
    ["answers 404 (the flag is off)", (stub) => stub.refuse(404, "Not Found")],
    ["answers 500", (stub) => stub.refuse(500)],
    ["gets no answer at all", (stub) => stub.disconnect()],
  ])(
    "when the read %s, the shell stays as before, Rankings absent",
    async (_label, fail) => {
      for (const as of ["member", "anonymous"] as Visitor[]) {
        const stub = modelRecordStub();
        fail(stub);
        const app = await showHome(as, stub);
        await predictionsSettled(app.queryClient, () => stub.requests.length);

        expectPreUnitShell(as);
        // Not retried: a 404 is an answer, and a failure is not asked again.
        expect(stub.requests, as).toHaveLength(1);
        app.unmount();
      }
    },
  );

  it("with the default handlers (every predictions route 404), the shell stays as before", async () => {
    const app = await showHome("member", null);
    await waitFor(() => expect(app.queryClient.isFetching()).toBe(0));

    expectPreUnitShell("member");
  });

  it.each<Visitor>(["member", "anonymous"])(
    "when the read answers 200, a %s visitor gets Rankings, to /rankings",
    async (as) => {
      await showHome(as, predictionsOn());

      const rankings = await rankingsShown();
      expect(rankings).toHaveAttribute("href", "/rankings");
      expect(textOf(rankings)).toBe("Rankings");
      expectAvailableShell(as);
    },
  );

  it("asks GET /predictions/model once per app load, and of predictions only Stats' ratings besides, across routes", async () => {
    const recorder = recordRequests();
    try {
      const stub = predictionsOn();
      const app = await showHome("member", stub);
      await rankingsShown();

      for (const path of ["/search", "/stats/seasons", "/notifications", "/"]) {
        await app.router.navigate(path);
        await waitFor(() =>
          expect(app.router.state.location.pathname).toBe(path),
        );
      }
      await predictionsSettled(app.queryClient, () => stub.requests.length);

      expect(stub.requests.map((request) => request.method)).toEqual(["GET"]);
      expect(stub.requests[0].path).toMatch(/\/predictions\/model$/);
      // FRONTEND-080: the season level reads its season's Elo ratings
      // (`api/ratings.ts`), once; nothing else of predictions besides.
      const predictionsPaths = recorder
        .paths()
        .filter((path) => /\/predictions\//.test(path));
      const ratings = predictionsPaths.filter((path) =>
        /\/predictions\/seasons\/[^/]+\/ratings$/.test(path),
      );
      expect(ratings).toHaveLength(1);
      expect(
        predictionsPaths.filter((path) => !ratings.includes(path)),
      ).toEqual([stub.requests[0].path]);
    } finally {
      recorder.stop();
    }
  });
});

/* ----------------------------------------------- no badge, no new request */

describe("the header's Notifications link reads nothing (no unread badge)", () => {
  /** Every notifications request the app makes rendering `/` for a member. */
  async function notificationRequests(stub: PredictionsStub | null) {
    const recorder = recordRequests();
    try {
      const app = await showHome("member", stub);
      if (stub !== null) await rankingsShown();
      await waitFor(() => expect(app.queryClient.isFetching()).toBe(0));
      await new Promise((resolve) => setTimeout(resolve, 20));
      const paths = recorder
        .paths()
        .filter((path) => /notification/i.test(path));
      app.unmount();
      return paths;
    } finally {
      recorder.stop();
    }
  }

  it("makes the same notifications requests with predictions available as without", async () => {
    const before = await notificationRequests(null);
    const after = await notificationRequests(predictionsOn());

    expect(after).toEqual(before);
  });

  it("shows the bell and its hidden label only: no count, no status text", async () => {
    await showHome("member", predictionsOn());
    await rankingsShown();

    const [link] = headerLinks("Notifications");
    expect(textOf(link)).toBe("Notifications");
    expect(link.querySelectorAll("svg")).toHaveLength(1);
    expect(
      link.querySelectorAll('[role="status"], [aria-live], output'),
    ).toHaveLength(0);
  });
});

/* ------------------------------------------------- one read, one cache */

describe("the shell's read and the record page share one cached read", () => {
  it("opening /predictions/model after the shell read the model asks nothing more, and shows that record", async () => {
    const stub = predictionsOn(MODEL_RECORD_FULL);
    const app = await showHome("anonymous", stub);
    await rankingsShown();
    await predictionsSettled(app.queryClient, () => stub.requests.length);
    expect(stub.requests).toHaveLength(1);

    await app.router.navigate("/predictions/model");

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "How accurate is our prediction?",
      }),
    ).toBeInTheDocument();
    // The record the shell's read stored, in the shape the page reads.
    expect(
      await screen.findByText(MODEL_RECORD_FULL.name as string),
    ).toBeInTheDocument();
    await predictionsSettled(app.queryClient, () => stub.requests.length);
    expect(stub.requests).toHaveLength(1);
    // The record page is not a nav destination: nothing in the nav is current.
    expect(
      within(nav())
        .getAllByRole("link")
        .filter((link) => link.getAttribute("aria-current") === "page"),
    ).toEqual([]);
  });
});

/* ------------------------------------------------- no reordering by CSS */

/** Declarations that would show the nav or the header in another order than the DOM's. */
function reorderingDeclarations(blocks: CssBlock[]): string[] {
  const found: string[] = [];
  const PLACEMENT =
    /^(order|grid-row|grid-column|grid-area|grid-row-start|grid-row-end|grid-column-start|grid-column-end|grid-template-areas)$/;
  for (const block of blocks) {
    if (!isAtRule(block)) {
      for (const { property, value } of block.declarations) {
        const where = `${block.prelude} { ${property}: ${value} }`;
        if (PLACEMENT.test(property)) found.push(where);
        if (
          /^(flex-direction|flex-flow)$/.test(property) &&
          /reverse/i.test(value)
        )
          found.push(where);
        if (property === "grid-auto-flow" && /dense/i.test(value))
          found.push(where);
        if (property === "direction") found.push(where);
      }
    }
    found.push(...reorderingDeclarations(block.children));
  }
  return found;
}

describe("nothing is reordered by CSS (WCAG 2.4.3)", () => {
  it("the shell's module reads its rules (not vacuously green)", () => {
    const blocks = parseCss(readSrcFile("routes/AppLayout.module.css"));
    expect(blocks.length).toBeGreaterThan(10);
    expect(reorderingDeclarations(parseCss(".x { order: 2 }"))).toHaveLength(1);
    expect(
      reorderingDeclarations(
        parseCss(
          "@media (min-width: 40em) { .x { flex-direction: row-reverse } }",
        ),
      ),
    ).toHaveLength(1);
  });

  it("uses no order, *-reverse direction, dense packing or grid placement", () => {
    expect(
      reorderingDeclarations(
        parseCss(readSrcFile("routes/AppLayout.module.css")),
      ),
    ).toEqual([]);
  });
});

/**
 * A page whose chunks arrive after "Loading…" is shown starts its data requests
 * as soon as the chunks are here. React holds back a page that replaces a
 * Suspense fallback until the fallback has been up for 300 ms, and a page's
 * requests start only once it is on screen, so that wait was added to a page's
 * first load.
 *
 * Testing Library is not used: React skips the hold inside `act`, so the defect
 * would be invisible. React's clock stands still instead, and `settle` gives it
 * many turns but no time: a page that shows up here did not wait.
 */
import { lazy, useEffect, useState, type ComponentType } from "react";
import { createRoot, type Root } from "react-dom/client";
import {
  Outlet,
  RouterProvider,
  createMemoryRouter,
  type RouteObject,
} from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { BackgroundRoutes } from "./BackgroundRoutes";

/** Let React, promises and the router do all they can without waiting. */
async function settle(): Promise<void> {
  for (let turn = 0; turn < 50; turn += 1) {
    await new Promise((resolve) => setImmediate(resolve));
  }
}

/** A chunk that arrives when the test says so. */
function chunk() {
  let arrive!: (page: ComponentType) => void;
  let fail!: (reason: Error) => void;
  const loaded = new Promise<{ default: ComponentType }>((resolve, reject) => {
    arrive = (page) => resolve({ default: page });
    fail = reject;
  });
  return { load: vi.fn(() => loaded), arrive, fail };
}

let root: Root | null = null;
let container: HTMLElement;

/** The app's own page area over `pages`. */
async function open(pages: RouteObject[], address: string) {
  const router = createMemoryRouter(
    [
      {
        path: "*",
        element: <BackgroundRoutes pages={pages} overlays={[]} />,
        errorElement: <p>Something broke</p>,
      },
    ],
    { initialEntries: [address] },
  );
  root = createRoot(container);
  root.render(<RouterProvider router={router} />);
  await settle();
  return router;
}

beforeEach(() => {
  vi.spyOn(performance, "now").mockReturnValue(10_000);
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", false);
  container = document.createElement("div");
  document.body.append(container);
});

afterEach(async () => {
  root?.unmount();
  root = null;
  await settle();
  container.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** A page that says `text` and counts its data requests. */
function pageSaying(text: string, request: () => void): ComponentType {
  return function Page() {
    useEffect(() => request(), []);
    return <p>{text}</p>;
  };
}

describe("a lazy page on a first load", () => {
  it("asks for its data once its chunks are here, without waiting", async () => {
    const page = chunk();
    const tab = chunk();
    const request = vi.fn();
    const Page = lazy(page.load);
    const Tab = lazy(tab.load);
    await open(
      [
        {
          path: "stats",
          element: <Page />,
          children: [{ path: "seasons", element: <Tab /> }],
        },
      ],
      "/stats/seasons",
    );

    page.arrive(() => <Outlet />);
    await settle();
    // The first layer is here, the second is not: one loading line, not two.
    expect(container.querySelectorAll('[role="status"]')).toHaveLength(1);
    expect(container).toHaveTextContent(/^Loading…$/);
    expect(request).not.toHaveBeenCalled();

    tab.arrive(pageSaying("The tab", request));
    await settle();
    expect(request).toHaveBeenCalledTimes(1);
    expect(container).toHaveTextContent(/^The tab$/);
    expect(page.load).toHaveBeenCalledTimes(1);
    expect(tab.load).toHaveBeenCalledTimes(1);
  });

  it("goes to the error element when the chunk fails", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const page = chunk();
    const Page = lazy(page.load);
    await open([{ path: "schedule", element: <Page /> }], "/schedule");
    expect(container).toHaveTextContent(/^Loading…$/);

    page.fail(new Error("chunk"));
    await vi.waitFor(() =>
      expect(container).toHaveTextContent(/^Something broke$/),
    );
  });

  it("does not bring back a page that was left while it loaded", async () => {
    const page = chunk();
    const request = vi.fn();
    const Page = lazy(page.load);
    const router = await open(
      [
        { path: "schedule", element: <Page /> },
        { path: "search", element: <p>Search</p> },
      ],
      "/schedule",
    );

    void router.navigate("/search");
    await settle();
    expect(container).toHaveTextContent(/^Search$/);

    page.arrive(pageSaying("The page left", request));
    await settle();
    expect(container).toHaveTextContent(/^Search$/);
    expect(request).not.toHaveBeenCalled();
  });

  it("shows a page that is not lazy without a loading line", async () => {
    const seen: string[] = [];
    const observer = new MutationObserver(() =>
      seen.push(container.textContent ?? ""),
    );
    observer.observe(container, { childList: true, subtree: true });
    await open([{ index: true, element: <p>Home</p> }], "/");
    observer.disconnect();

    expect(seen).not.toHaveLength(0);
    expect(seen.join()).not.toMatch(/Loading/);
    expect(container).toHaveTextContent(/^Home$/);
  });
});

describe("a page already on screen", () => {
  it("keeps its state when a part of it has to load", async () => {
    const part = chunk();
    const Part = lazy(part.load);
    let show!: () => void;
    function Page() {
      const [shown, setShown] = useState(false);
      show = () => setShown(true);
      return (
        <>
          <input aria-label="Draft" />
          {shown ? <Part /> : null}
        </>
      );
    }
    await open([{ path: "schedule", element: <Page /> }], "/schedule");
    const input = container.querySelector("input")!;
    input.value = "typed";

    show();
    await settle();
    part.arrive(() => <p>The part</p>);
    await vi.waitFor(() => expect(container).toHaveTextContent("The part"));

    expect(container.querySelector("input")).toBe(input);
    expect(input).toHaveValue("typed");
  });
});

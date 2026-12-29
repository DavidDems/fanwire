// @vitest-environment node
/**
 * `scripts/page-modules.ts` reads the route table's source for the build
 * (`vite.config.ts`). What it makes of the real table is pinned, against the
 * built chunks, by `auth-preload.test.ts`; here, that a table it cannot read
 * fails the build instead of leaving a page out.
 */
import { describe, expect, it } from "vitest";

import { pageModules } from "../../scripts/page-modules";

const LAZY = `
const A = lazyPage(() => import("../a/A").then((m) => m.A));
const B = lazyPage(() => import("../b/B").then((m) => m.B));
`;

describe("pageModules", () => {
  it("reads nested, guarded and wrapped pages, and leaves out eager ones", () => {
    expect(
      pageModules(`${LAZY}
        const pages: RouteObject[] = [
          { index: true, element: <Home /> },
          { path: "a", element: <A />, children: [
            { index: true, element: <Navigate to="b" replace /> },
            { path: "b/:id", element: <Suspense fallback={<Line />}><B /></Suspense> },
          ] },
          { path: "mine", element: <RequireAuth><B /></RequireAuth> },
          { path: "*", element: <Lost /> },
        ];`),
    ).toEqual([
      { path: "/a", modules: ["../a/A"], guarded: false },
      { path: "/a/b/:id", modules: ["../a/A", "../b/B"], guarded: false },
      { path: "/mine", modules: ["../b/B"], guarded: true },
    ]);
  });

  it.each([
    ["no table", ``, /no `pages`/],
    ["a spread", `const pages = [...more];`, /routes\.tsx:4: .*object literal/],
    ["a computed path", `const pages = [{ path: A_PATH }];`, /string literal/],
    ["an unknown property", `const pages = [{ lazy: load }];`, /unknown: lazy/],
    [
      "a lazy page no route shows",
      `const pages = [{ path: "a", element: <A /> }];`,
      /no page shows B/,
    ],
  ])("throws on %s", (_, table, message) => {
    expect(() => pageModules(LAZY + table)).toThrow(message);
  });
});

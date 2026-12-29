/// <reference types="vitest/config" />
import { readFileSync } from "node:fs";
import { posix } from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin, type Rollup } from "vite";

import { storedUserKey } from "./src/auth/stored-session.ts";
import { FIRST_LOAD } from "./src/first-load.ts";

// The module `App.tsx` imports dynamically to build the real auth service.
const AUTH_MODULE = "src/auth/CognitoAuthService.ts";
// The route table: which lazy modules make up the page at an address.
const ROUTES_MODULE = "src/routes/routes.tsx";

// The inline script of the built `index.html`. The entry takes about a second on
// a slow phone, and nothing it asks for can start before it has run
// (wiki/GeneralContext/Architecture/cold-start-load-baseline.md, cause 4), so
// this starts what the visitor is certain to need:
//
// - A stored session: the auth chunk, which every API call waits for.
// - None, on the feed: its first batch, which `apiClient` then takes instead of
//   asking (src/first-load.ts). No auth chunk, because nothing a guest
//   sees waits for it and it would take bandwidth from the entry.
// - Either, at the address of a page with chunks of its own: that page's
//   scripts and stylesheets, which the router asks for only once the entry has
//   run (a stats tab's only once the stats page's have, too). Sent when the
//   entry has downloaded, so that they never share the bandwidth with it: they
//   travel while it runs. A stylesheet is only fetched here; Vite applies it
//   when the page's import runs, as before.
function firstLoadScript(options: {
  storedUserKey: string;
  authChunks: string[];
  feedUrl: string;
  entry: string;
  /** Where the files of `files` are. */
  assets: string;
  /** Every file a page needs, named once: the pages share many. */
  files: string[];
  /** A pattern for the pathname, 1 if only a session gets there, and indexes into `files`. */
  pages: [string, 0 | 1, ...number[]][];
}): string {
  // `<` could end the script element.
  const literal = (value: unknown) =>
    JSON.stringify(value).replaceAll("<", "\\u003c");
  return `(() => {
  let user = null;
  try { user = localStorage.getItem(${literal(options.storedUserKey)}); } catch {}
  const firstLoad = window[${literal(FIRST_LOAD)}] = { guest: !user };
  const preload = (href, more) => document.head.append(Object.assign(document.createElement("link"), { rel: "modulepreload", crossOrigin: "", href }, more));
  const files = ${literal(options.files)};
  const page = ${literal(options.pages)}.find(([path, guarded]) => (user || !guarded) && RegExp(path, "i").test(location.pathname));
  if (page) {
    new PerformanceObserver((list, observer) => {
      if (!list.getEntries().some(({ name }) => name.endsWith(${literal(options.entry)}))) return;
      observer.disconnect();
      for (const i of page.slice(2)) preload(${literal(options.assets)} + files[i], files[i].endsWith(".css") ? { rel: "preload", as: "style" } : {});
    }).observe({ type: "resource", buffered: true });
  }
  if (user) {
    for (const href of ${literal(options.authChunks)}) preload(href);
  } else if (location.pathname === "/") {
    const url = new URL(${literal(options.feedUrl)}, location.origin).href;
    const answer = fetch(url);
    answer.catch(() => {});
    firstLoad.feed = { url, answer };
  }
})();`;
}

// Puts that script in the built `index.html`, right after the charset: a script
// after a stylesheet waits for it. The auth chunk's static imports are named
// too (FRONTEND-089), or the browser would find them only once the auth module
// ran. `App.tsx` still imports `CognitoAuthService` dynamically, which keeps the
// Cognito SDK out of the entry's static closure (ADR 0041 entry cap). Build
// only: the dev server serves modules unbundled, so there is no chunk to name.
// Throws unless exactly one chunk holds each module, so a rename or a split
// fails the build instead of silently dropping the preload. The pages come
// from the route table's own source (scripts/page-modules.ts). Pinned by
// src/test/auth-preload.test.ts.
function firstLoad(): Plugin {
  let base = "/";
  let root = "";
  let assetsDir = "";
  let env: Record<string, string | undefined> = {};
  return {
    name: "fanwire:first-load",
    apply: "build",
    configResolved(config) {
      base = config.base;
      root = config.root;
      assetsDir = `${config.build.assetsDir}/`;
      env = config.env;
    },
    transformIndexHtml: {
      order: "post",
      async handler(html, ctx) {
        const bundle = ctx.bundle ?? {};
        const chunks = Object.values(bundle).filter(
          (file): file is Rollup.OutputChunk => file.type === "chunk",
        );
        // `module` without its extension also names it.
        const chunkOf = (module: string) => {
          const holding = chunks.filter((chunk) =>
            chunk.moduleIds.some((id) =>
              [module, `${module}.tsx`].some((name) =>
                id.replaceAll("\\", "/").endsWith(`/${name}`),
              ),
            ),
          );
          if (holding.length !== 1) {
            throw new Error(
              `first-load: expected one chunk holding ${module}, ` +
                `found ${holding.length}`,
            );
          }
          return holding[0];
        };
        // Static imports only: following `dynamicImports` would preload code
        // the auth chunk may never load.
        const staticClosure = (roots: Rollup.OutputChunk[]) => {
          const seen = new Set<string>();
          const queue = roots.map((chunk) => chunk.fileName);
          for (let name = queue.pop(); name !== undefined; name = queue.pop()) {
            if (seen.has(name)) continue;
            const chunk = bundle[name];
            if (chunk?.type !== "chunk") {
              throw new Error(
                `first-load: ${name} is imported but not a chunk in the bundle`,
              );
            }
            seen.add(name);
            queue.push(...chunk.imports);
          }
          return seen;
        };
        // Vite already loads the entry and preloads its static closure, so
        // those are subtracted from the bundle's own import graph rather than
        // parsed back out of the HTML: no dependence on Vite's tag format.
        const entries = chunks.filter((chunk) => chunk.isEntry);
        if (entries.length !== 1) {
          throw new Error(
            `first-load: expected one entry, found ${entries.length}`,
          );
        }
        const loaded = staticClosure(entries);
        const missing = (roots: Rollup.OutputChunk[]) =>
          [...staticClosure(roots)].filter((name) => !loaded.has(name));
        const cssOf = (names: Iterable<string>) =>
          [...names].flatMap((name) => {
            const chunk = bundle[name];
            return chunk?.type === "chunk"
              ? [...(chunk.viteMetadata?.importedCss ?? [])]
              : [];
          });
        const loadedCss = new Set(cssOf(loaded));

        // Imported here, not above: it loads the TypeScript compiler, which
        // the dev server and the tests have no use for.
        const { pageModules } = await import("./scripts/page-modules.ts");
        const files: string[] = [];
        const pages = pageModules(
          readFileSync(posix.join(root, ROUTES_MODULE), "utf8"),
        ).map(({ path, modules, guarded }) => {
          const scripts = missing(
            modules.map((module) =>
              chunkOf(posix.join(posix.dirname(ROUTES_MODULE), module)),
            ),
          );
          const styles = new Set(
            cssOf(scripts).filter((name) => !loadedCss.has(name)),
          );
          const needed = [...scripts, ...styles].map((fileName) => {
            if (!fileName.startsWith(assetsDir)) {
              throw new Error(`first-load: ${fileName} is not in ${assetsDir}`);
            }
            const name = fileName.slice(assetsDir.length);
            const known = files.indexOf(name);
            return known === -1 ? files.push(name) - 1 : known;
          });
          // As react-router matches: any case, a slash at the end or not.
          const pattern = `^${path.replaceAll(/:\w+/g, "[^/]+")}/?$`;
          return [pattern, guarded ? 1 : 0, ...needed] as [
            string,
            0 | 1,
            ...number[],
          ];
        });
        const { VITE_COGNITO_CLIENT_ID, VITE_API_BASE_URL } = env;
        if (!VITE_COGNITO_CLIENT_ID || !VITE_API_BASE_URL) {
          throw new Error(
            "first-load: VITE_COGNITO_CLIENT_ID and VITE_API_BASE_URL must be " +
              "set for a build (src/config.ts)",
          );
        }
        const script = firstLoadScript({
          entry: `${base}${entries[0].fileName}`,
          assets: `${base}${assetsDir}`,
          files,
          pages,
          storedUserKey: storedUserKey(VITE_COGNITO_CLIENT_ID),
          authChunks: missing([chunkOf(AUTH_MODULE)]).map(
            (name) => `${base}${name}`,
          ),
          feedUrl: `${VITE_API_BASE_URL}/feed`,
        });
        const charset = '<meta charset="UTF-8" />';
        if (!html.includes(charset)) {
          throw new Error(`first-load: index.html has no ${charset}`);
        }
        // A function, so that a `$` in the script is not a pattern.
        return html.replace(
          charset,
          () => `${charset}\n    <script>${script}</script>`,
        );
      },
    },
  };
}

// The `/api` prefix and the strip are the production contract, not a dev
// convenience: CloudFront's viewer-request function does exactly this rewrite
// for the `/api/*` behaviour (wiki/CodeContext/Modules/0x00a-architecture-infra.md,
// "Frontend <-> API contract"). Matching it here means the browser only ever
// talks to one origin in either environment, so no CORS exists anywhere and
// none should be added — to this file or to `backend-dev`.
export default defineConfig({
  plugins: [react(), firstLoad()],
  // `amazon-cognito-identity-js` bundles the `buffer` polyfill, which reads
  // Node's `global` at module load. Browsers have no `global`, so without a
  // rewrite the page renders empty (`ReferenceError: global is not defined`).
  // Vite 7's Rollup CommonJS plugin rewrote it in the production build;
  // Rolldown (vite 8) does not, and the live site went blank. This `define`
  // covers the production build; the dev server's dependency pre-bundle needs
  // its own, below. Pinned by src/dev-server-config.test.ts, and the built
  // code by src/test/bundle-budget.test.ts.
  define: { global: "globalThis" },
  // Rolldown's `transform.define` since vite 8, which deprecated esbuild's
  // `esbuildOptions.define` and maps it to this.
  optimizeDeps: {
    rolldownOptions: {
      transform: {
        define: { global: "globalThis" },
      },
    },
  },
  server: {
    proxy: {
      "/api": {
        target: `http://localhost:${process.env.BACKEND_DEV_PORT ?? 8001}`,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
    // The test environment's `VITE_*` values, committed on purpose.
    //
    // `src/config.ts` throws at module load on a missing variable, so any test
    // that (transitively) imports it needs all five present. Locally Vite loads
    // the untracked `frontend/.env.local` and they are — but `.dockerignore`
    // excludes `**/.env.*`, so the `frontend-test` container and CI have no env
    // file at all. Without this block a test that statically imports anything
    // reaching `config.ts` passes here and fails only in the container, which
    // is the exact defect class `wiki/CodeContext/Modules/0x08a-frontend-shell.md`
    // records twice already.
    //
    // `test.env` also *wins* over `.env.local` (Vite: `.env.[mode]` outranks
    // `.env.local`), so a test run reads these values on every machine and the
    // real dev pool ids never reach a test. They are deliberately fake, and
    // they are the same placeholders `config.test.ts` stubs with. Not secrets:
    // a pool id and a public SPA client id ship in the bundle anyway.
    env: {
      VITE_API_BASE_URL: "/api",
      VITE_COGNITO_REGION: "eu-west-2",
      VITE_COGNITO_USER_POOL_ID: "eu-west-2_TESTPOOL",
      VITE_COGNITO_CLIENT_ID: "test-spa-client-id",
      VITE_MEDIA_BASE_URL: "https://media.test.invalid",
    },
    setupFiles: ["./src/setupTests.ts"],
    globals: false,
  },
});

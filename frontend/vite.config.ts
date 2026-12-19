/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin, type Rollup } from "vite";

// The module `App.tsx` imports dynamically to build the real auth service.
const AUTH_MODULE = "src/auth/CognitoAuthService.ts";

// Names the auth chunk in a `<link rel="modulepreload">` in the built
// `index.html`, so the browser fetches it beside the entry. `App.tsx` imports
// `CognitoAuthService` dynamically, which keeps the Cognito SDK out of the
// entry's static closure (ADR 0041 entry cap) — but the browser then found the
// chunk only after the 127 KB entry had downloaded and run: a second serial
// round trip before any API call, ~0.8 s on the throttled warm load
// (wiki/GeneralContext/Architecture/cold-start-load-baseline.md, cause 4). A
// preload costs no entry bytes and leaves the import dynamic. The auth chunk's
// static imports are preloaded too (FRONTEND-089): today it imports the
// `AuthError` chunk, which the browser otherwise found only once the auth
// module ran, one more round trip (PR #375's after-deploy measurement). Build
// only: the dev server serves modules unbundled, so there is no chunk to name.
// Throws unless exactly one chunk holds the module, so a rename or a split
// fails the build instead of silently dropping the preload. Pinned by
// src/test/auth-preload.test.ts.
function preloadAuthChunk(): Plugin {
  let base = "/";
  return {
    name: "fanwire:preload-auth-chunk",
    apply: "build",
    configResolved(config) {
      base = config.base;
    },
    transformIndexHtml: {
      order: "post",
      handler(_html, ctx) {
        const bundle = ctx.bundle ?? {};
        const chunks = Object.values(bundle).filter(
          (file): file is Rollup.OutputChunk => file.type === "chunk",
        );
        const auth = chunks.filter((chunk) =>
          chunk.moduleIds.some((id) =>
            id.replaceAll("\\", "/").endsWith(AUTH_MODULE),
          ),
        );
        if (auth.length !== 1) {
          throw new Error(
            `preload-auth-chunk: expected one chunk holding ${AUTH_MODULE}, ` +
              `found ${auth.length}`,
          );
        }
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
                `preload-auth-chunk: ${name} is imported but not a chunk in the bundle`,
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
        const loaded = staticClosure(chunks.filter((chunk) => chunk.isEntry));
        return [...staticClosure(auth)]
          .filter((name) => !loaded.has(name))
          .map((name) => ({
            tag: "link",
            attrs: {
              rel: "modulepreload",
              crossorigin: true,
              href: `${base}${name}`,
            },
            injectTo: "head" as const,
          }));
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
  plugins: [react(), preloadAuthChunk()],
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

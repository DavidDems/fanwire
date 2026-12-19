// @vitest-environment node
/**
 * The auth chunk is preloaded from `index.html` (FRONTEND-085).
 *
 * `App.tsx` imports `CognitoAuthService` dynamically, so the browser only
 * discovered its chunk once the entry script ran: a second serial round trip
 * before any API call (`wiki/GeneralContext/Architecture/
 * cold-start-load-baseline.md`, cause 4). The built `index.html` now names that
 * chunk in a `<link rel="modulepreload">`, while the import stays dynamic, and
 * every other modulepreload is the one Vite already emits for the entry's
 * static closure.
 *
 * The auth chunk's own static imports are preloaded too (FRONTEND-089): it
 * imports another chunk (today the one holding `AuthError`) that the browser
 * otherwise found only once the auth module ran, one more round trip before
 * any API call. That was found only once FRONTEND-085 ran: PR #375's
 * after-deploy measurement.
 *
 * Runs Vite's own `build()` with the project's `vite.config.ts`, writing
 * nothing, as `bundle-budget.test.ts` does.
 */
import { resolve } from "node:path";

import { build, type Rollup } from "vite";
import { beforeAll, describe, expect, it } from "vitest";

import { entryClosure } from "./bundle-budget";
import { SRC_DIR } from "./css";

const AUTH_MODULE = "src/auth/CognitoAuthService.ts";

let output: (Rollup.OutputChunk | Rollup.OutputAsset)[] = [];

function chunks(): Rollup.OutputChunk[] {
  return output.filter(
    (file): file is Rollup.OutputChunk => file.type === "chunk",
  );
}

function entryChunk(): Rollup.OutputChunk {
  const entries = chunks().filter((chunk) => chunk.isEntry);
  expect(entries, "exactly one entry chunk").toHaveLength(1);
  return entries[0];
}

function authChunks(): Rollup.OutputChunk[] {
  return chunks().filter((chunk) =>
    chunk.moduleIds.some((id) =>
      id.replaceAll("\\", "/").endsWith(AUTH_MODULE),
    ),
  );
}

function indexHtml(): string {
  const html = output.find(
    (file): file is Rollup.OutputAsset =>
      file.type === "asset" && file.fileName === "index.html",
  );
  if (html === undefined) throw new Error("index.html is not in the output");
  return typeof html.source === "string"
    ? html.source
    : Buffer.from(html.source).toString("utf8");
}

/** The href of every `<link rel="modulepreload">`, in any attribute order. */
function modulepreloadHrefs(html: string): string[] {
  return [...html.matchAll(/<link\b[^>]*>/g)]
    .map(([tag]) => tag)
    .filter((tag) => /\brel=["']?modulepreload["']?/.test(tag))
    .map((tag) => /\bhref=["']?([^"'\s>]+)/.exec(tag)?.[1] ?? tag);
}

const href = (chunk: Rollup.OutputChunk) => `/${chunk.fileName}`;

beforeAll(async () => {
  const frontend = resolve(SRC_DIR, "..");
  // Vitest runs with NODE_ENV=test; build what ships.
  const previous = process.env.NODE_ENV;
  process.env.NODE_ENV = "production";
  try {
    const result = await build({
      root: frontend,
      configFile: resolve(frontend, "vite.config.ts"),
      mode: "production",
      logLevel: "silent",
      build: { write: false },
    });
    const results = Array.isArray(result) ? result : [result];
    output = results.flatMap((one) =>
      "output" in one ? (one.output as typeof output) : [],
    );
  } finally {
    process.env.NODE_ENV = previous;
  }
}, 180_000);

describe("the auth chunk preload (FRONTEND-085, FRONTEND-089)", () => {
  it("built one auth chunk and an index.html (not vacuously green)", () => {
    expect(authChunks().map((chunk) => chunk.fileName)).toHaveLength(1);
    expect(indexHtml()).toContain("<script");
  });

  it("keeps CognitoAuthService a dynamic import, outside the entry closure", () => {
    const closure = entryClosure(entryChunk(), chunks()).map(
      (chunk) => chunk.fileName,
    );
    expect(closure).not.toContain(authChunks()[0].fileName);
  });

  it("preloads the auth chunk and its static imports", () => {
    const authClosure = entryClosure(authChunks()[0], chunks());
    // Not vacuous: the auth chunk statically imports at least one other
    // chunk (today the one holding AuthError, `src/auth/AuthService.ts`).
    expect(authClosure.length).toBeGreaterThan(1);
    const hrefs = modulepreloadHrefs(indexHtml());
    for (const chunk of authClosure) expect(hrefs).toContain(href(chunk));
  });

  it("adds no other modulepreload and removes none", () => {
    const entry = entryChunk();
    const expected = [
      ...new Set([
        ...entryClosure(entry, chunks())
          .filter((chunk) => chunk !== entry)
          .map(href),
        ...entryClosure(authChunks()[0], chunks()).map(href),
      ]),
    ].sort();
    // A list, not a Set, on the actual hrefs: a duplicate link fails.
    expect([...modulepreloadHrefs(indexHtml())].sort()).toEqual(expected);
  });
});

// @vitest-environment node
/**
 * What the built `index.html` starts before the entry script has loaded.
 *
 * The entry takes about a second on a slow phone, and nothing it asks for can
 * start before it runs (`wiki/GeneralContext/Architecture/
 * cold-start-load-baseline.md`, cause 4). So a small inline script reads
 * whether a session is stored and starts what this visitor will need:
 *
 * - **A stored session**: the auth chunk and its own static imports, preloaded
 *   (FRONTEND-085, FRONTEND-089). Every API call waits for them. The import
 *   itself stays dynamic, so the Cognito SDK stays out of the entry.
 * - **None**: the first batch of the guest feed, when the page is the feed.
 *   No auth chunk: nothing a guest sees waits for it, and it would take
 *   bandwidth from the entry.
 *
 * The script is run here as built, in a context of its own.
 *
 * Runs Vite's own `build()` with the project's `vite.config.ts`, writing
 * nothing, as `bundle-budget.test.ts` does.
 */
import { resolve } from "node:path";
import { createContext, runInContext } from "node:vm";

import { build, type Rollup } from "vite";
import { beforeAll, describe, expect, it } from "vitest";

import {
  loadedAsGuest,
  takeEarlyFeed,
  type FirstLoadHost,
} from "../first-load";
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

const ORIGIN = "https://fanwire.test";
const CLIENT_ID = "test-spa-client-id"; // `test.env` in vite.config.ts
/** Where the Cognito SDK keeps the name of the signed-in user. */
const STORED_USER = `CognitoIdentityServiceProvider.${CLIENT_ID}.LastAuthUser`;

/** The one inline script of the document. */
function inlineScript(): string {
  const scripts = [
    ...indexHtml().matchAll(
      /<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g,
    ),
  ];
  expect(scripts, "exactly one inline script").toHaveLength(1);
  return scripts[0][1];
}

interface Visit {
  /** The modulepreload links the script added. */
  preloads: string[];
  /** Every URL it fetched, and with what options. */
  fetched: unknown[][];
  host: FirstLoadHost;
}

/** Run the built inline script for a visitor to `pathname`. */
function visit(
  pathname: string,
  getItem: (key: string) => string | null,
): Visit {
  const preloads: string[] = [];
  const fetched: unknown[][] = [];
  const window: Record<string, unknown> = {
    location: { pathname, origin: ORIGIN },
    localStorage: { getItem },
    URL,
    document: {
      createElement: () => ({}),
      head: {
        append: (...links: Record<string, unknown>[]) => {
          for (const link of links) {
            expect(link).toMatchObject({
              rel: "modulepreload",
              crossOrigin: "",
            });
            preloads.push(String(link.href));
          }
        },
      },
    },
    fetch: (...args: unknown[]) => {
      fetched.push(args);
      return Promise.resolve(Response.json({ early: true }));
    },
  };
  window.window = window;
  runInContext(inlineScript(), createContext(window));
  return { preloads, fetched, host: window as FirstLoadHost };
}

const signedIn = (key: string) => (key === STORED_USER ? "a-user" : null);
const guest = () => null;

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

describe("the first load (FRONTEND-085, FRONTEND-089)", () => {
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

  it("preloads for everyone the entry's static closure, and nothing else", () => {
    const entry = entryChunk();
    const expected = entryClosure(entry, chunks())
      .filter((chunk) => chunk !== entry)
      .map(href)
      .sort();
    // A list, not a Set, on the actual hrefs: a duplicate link fails.
    expect([...modulepreloadHrefs(indexHtml())].sort()).toEqual(expected);
  });

  // A classic script waits for every stylesheet before it.
  it("runs the inline script before any stylesheet, after the charset", () => {
    const html = indexHtml();
    const script = html.indexOf(inlineScript());
    expect(script).toBeGreaterThan(html.indexOf("<meta charset"));
    expect(script).toBeLessThan(html.indexOf('rel="stylesheet"'));
  });

  it.each(["/", "/notifications"])(
    "preloads the auth chunk and its static imports for a stored session at %s, and asks for no feed",
    (pathname) => {
      const entry = entryClosure(entryChunk(), chunks());
      const authClosure = entryClosure(authChunks()[0], chunks());
      // Not vacuous: the auth chunk statically imports at least one other
      // chunk (today the one holding AuthError, `src/auth/AuthService.ts`).
      expect(authClosure.length).toBeGreaterThan(1);

      const { preloads, fetched, host } = visit(pathname, signedIn);

      expect([...preloads].sort()).toEqual(
        authClosure
          .filter((chunk) => !entry.includes(chunk))
          .map(href)
          .sort(),
      );
      expect(fetched).toEqual([]);
      expect(loadedAsGuest(host)).toBe(false);
    },
  );

  it("asks for a guest's feed at /, once, and preloads no auth chunk", async () => {
    const { preloads, fetched, host } = visit("/", guest);

    expect(loadedAsGuest(host)).toBe(true);
    expect(preloads).toEqual([]);
    expect(fetched).toEqual([[`${ORIGIN}/api/feed`]]);
    // The answer is one `apiClient` recognises as its own first batch.
    const taken = takeEarlyFeed(new Request(`${ORIGIN}/api/feed`), host);
    await expect((await taken)?.json()).resolves.toEqual({ early: true });
  });

  it("treats blocked storage as no session, as the SDK does", () => {
    const { preloads, fetched, host } = visit("/", () => {
      throw new Error("SecurityError");
    });

    expect(loadedAsGuest(host)).toBe(true);
    expect(preloads).toEqual([]);
    expect(fetched).toHaveLength(1);
  });

  it("starts nothing for a guest on a page that is not the feed", () => {
    const { preloads, fetched, host } = visit("/stats/seasons", guest);

    expect(loadedAsGuest(host)).toBe(true);
    expect(preloads).toEqual([]);
    expect(fetched).toEqual([]);
  });
});

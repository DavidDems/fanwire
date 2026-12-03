/**
 * FRONTEND-061, pinned structurally: what `features/predictions/` *is*, which
 * a behavioural test cannot fully see.
 *
 * - **No other feature.** No shipped file under `features/predictions/`
 *   imports another feature folder ([[0x00-architecture]] Connection rule).
 *   Its season arithmetic is its own, never `features/schedule`'s.
 * - **All HTTP through `api/client`.** It reaches the network only through
 *   `apiClient`: no `fetch`, no `XMLHttpRequest`, no second `openapi-fetch`
 *   client, no other HTTP library.
 *
 * - **Who may import it** (`FRONTEND-062`, `FRONTEND-067`): of the other
 *   feature folders, `features/games/` imports `features/predictions/GameForecast`
 *   and nothing else of it; `features/schedule/` imports
 *   `features/predictions/schedule` and nothing else of it;
 *   `features/profile/` imports `features/predictions/PicksRecord` and
 *   `features/predictions/YourPicks` and nothing else of it; no other feature
 *   imports predictions. And
 *   `features/schedule/` imports no other feature module but those two
 *   (`features/games/GameCard`, `features/predictions/schedule`).
 * - **Its modules**: `api.ts`, `figures.ts`, `GameForecast.tsx`,
 *   `schedule.tsx` and `Forecast.module.css`.
 *
 * Every sweep is guarded against passing vacuously, the way
 * `features/games/games-isolation.test.ts` does it. Comments are stripped
 * first: stripping can only hide a match, never invent one.
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { describe, expect, it } from "vitest";

import { SRC_DIR } from "../../test/css";

const FEATURES_DIR = join(SRC_DIR, "features");
const PREDICTIONS_DIR = join(FEATURES_DIR, "predictions");
const API_CLIENT = join(SRC_DIR, "api", "client");

const SOURCE_EXTENSIONS = [".ts", ".tsx", ".js", ".jsx", ".mts", ".cts"];

function sourceFiles(directory: string): string[] {
  if (!existsSync(directory)) return [];
  const found: string[] = [];
  for (const entry of readdirSync(directory)) {
    const full = join(directory, entry);
    if (statSync(full).isDirectory()) found.push(...sourceFiles(full));
    else if (SOURCE_EXTENSIONS.some((extension) => entry.endsWith(extension)))
      found.push(full);
  }
  return found;
}

function isTest(file: string): boolean {
  return /\.test\.[cm]?[jt]sx?$/.test(file);
}

function shipped(directory: string): string[] {
  return sourceFiles(directory).filter((file) => !isTest(file));
}

function posix(file: string): string {
  return relative(SRC_DIR, file).split(sep).join("/");
}

function read(file: string): string {
  return readFileSync(file, "utf8");
}

function withoutComments(source: string): string {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/(^|\s)\/\/[^\n]*/g, "$1");
}

/** Every module specifier a file imports from (static, side-effect, dynamic). */
function importSpecifiers(source: string): string[] {
  const stripped = withoutComments(source);
  const specifiers: string[] = [];
  for (const pattern of [
    /\bfrom\s*["']([^"']+)["']/g,
    /\bimport\s*["']([^"']+)["']/g,
    /\bimport\s*\(\s*["']([^"']+)["']/g,
  ]) {
    for (const match of stripped.matchAll(pattern)) specifiers.push(match[1]);
  }
  return specifiers;
}

/** The extension of a specifier dropped, so `./client.ts` and `./client` compare equal. */
function withoutExtension(path: string): string {
  return path.replace(/\.[cm]?[jt]sx?$/, "");
}

/**
 * The feature folder `specifier`, imported from `file`, lands in, or `null`
 * when it lands outside `features/`.
 */
function featureOf(file: string, specifier: string): string | null {
  if (!specifier.startsWith(".")) {
    const match = /(^|\/)features\/([^/]+)/.exec(specifier);
    return match === null ? null : match[2];
  }
  const resolved = join(file, "..", ...specifier.split("/"));
  const inside = relative(FEATURES_DIR, resolved);
  if (inside === "" || inside.startsWith("..") || inside.includes(":"))
    return null;
  return inside.split(sep)[0];
}

/** Does `specifier`, imported from `file`, reach a feature other than predictions? */
function reachesOtherFeature(file: string, specifier: string): boolean {
  const feature = featureOf(file, specifier);
  return feature !== null && feature !== "predictions";
}

/** Does `specifier`, imported from `file`, resolve to `src/api/client`? */
function isApiClient(file: string, specifier: string): boolean {
  if (!specifier.startsWith(".")) return false;
  return (
    withoutExtension(join(file, "..", ...specifier.split("/"))) === API_CLIENT
  );
}

/** HTTP that bypasses `apiClient`, in a comment-stripped source. */
const RAW_HTTP: [string, RegExp][] = [
  ["fetch(", /(^|[^.\w])fetch\s*\(/],
  [
    "window.fetch / globalThis.fetch",
    /\b(window|globalThis|self)\s*\.\s*fetch\b/,
  ],
  ["XMLHttpRequest", /\bXMLHttpRequest\b/],
  ["sendBeacon", /\bsendBeacon\b/],
  ["EventSource", /\bEventSource\b/],
  ["WebSocket", /\bWebSocket\b/],
  ["createClient", /\bcreateClient\b/],
  ["createApiClient", /\bcreateApiClient\b/],
];

const HTTP_PACKAGES =
  /^(openapi-fetch|axios|ky|got|node-fetch|cross-fetch|undici|superagent)(\/|$)/;

describe("features/predictions holds shipped source to check", () => {
  it.each([
    "api.ts",
    "figures.ts",
    "GameForecast.tsx",
    "schedule.tsx",
    "Forecast.module.css",
  ])("has %s", (module) => {
    expect(
      existsSync(join(PREDICTIONS_DIR, module)),
      `features/predictions/${module} must exist`,
    ).toBe(true);
  });

  it("reads source it actually found", () => {
    const sources = shipped(PREDICTIONS_DIR);

    expect(
      sources.length,
      "features/predictions has no shipped modules",
    ).toBeGreaterThan(0);
    for (const file of sources) {
      expect(
        importSpecifiers(read(file)).length,
        `no imports parsed out of ${posix(file)}`,
      ).toBeGreaterThan(0);
    }
  });
});

describe("features/predictions imports no other feature", () => {
  it("no shipped file imports another feature folder", () => {
    const sources = shipped(PREDICTIONS_DIR);
    const offenders: string[] = [];
    for (const file of sources) {
      for (const specifier of importSpecifiers(read(file))) {
        if (reachesOtherFeature(file, specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(sources.length).toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });

  it("detects an import of another feature when there is one", () => {
    // Guards the sweep above against a resolver that matches nothing.
    const fromApi = join(PREDICTIONS_DIR, "api.ts");

    expect(reachesOtherFeature(fromApi, "../schedule/season")).toBe(true);
    expect(reachesOtherFeature(fromApi, "../games/api")).toBe(true);
    expect(reachesOtherFeature(fromApi, "../../features/feed/PostNode")).toBe(
      true,
    );
    expect(reachesOtherFeature(fromApi, "src/features/schedule/x")).toBe(true);
    expect(reachesOtherFeature(fromApi, "./api")).toBe(false);
    expect(reachesOtherFeature(fromApi, "../predictions/api")).toBe(false);
    expect(reachesOtherFeature(fromApi, "../../api/client")).toBe(false);
    expect(reachesOtherFeature(fromApi, "@tanstack/react-query")).toBe(false);
  });
});

describe("its HTTP goes through api/client only", () => {
  it("imports apiClient from api/client", () => {
    const users = shipped(PREDICTIONS_DIR).filter((file) => {
      const source = read(file);
      return (
        importSpecifiers(source).some((specifier) =>
          isApiClient(file, specifier),
        ) && /\bapiClient\b/.test(withoutComments(source))
      );
    });

    expect(
      users.map(posix),
      "no predictions source uses apiClient",
    ).not.toEqual([]);
  });

  it("makes no request around it", () => {
    const offenders: string[] = [];
    for (const file of shipped(PREDICTIONS_DIR)) {
      const source = withoutComments(read(file));
      for (const [name, pattern] of RAW_HTTP) {
        if (pattern.test(source)) offenders.push(`${posix(file)} uses ${name}`);
      }
      for (const specifier of importSpecifiers(source)) {
        if (HTTP_PACKAGES.test(specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(shipped(PREDICTIONS_DIR).length).toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });

  it("detects a request around apiClient when there is one", () => {
    // Guards the sweep above against patterns that match nothing, and against
    // matching the fetchers' own names.
    const flagged = (source: string) =>
      RAW_HTTP.filter(([, pattern]) => pattern.test(source)).map(
        ([name]) => name,
      );

    expect(flagged('await fetch("/api/predictions/model")')).toEqual([
      "fetch(",
    ]);
    expect(flagged("window.fetch(url)")).toContain(
      "window.fetch / globalThis.fetch",
    );
    expect(flagged("new XMLHttpRequest()")).toEqual(["XMLHttpRequest"]);
    expect(flagged("createClient<paths>({ baseUrl })")).toEqual([
      "createClient",
    ]);
    expect(flagged("await fetchPredictionDay(day)")).toEqual([]);
    expect(flagged("queryClient.fetchQuery(options)")).toEqual([]);
    expect(flagged('apiClient.GET("/predictions/model")')).toEqual([]);
    expect(HTTP_PACKAGES.test("openapi-fetch")).toBe(true);
    expect(HTTP_PACKAGES.test("axios")).toBe(true);
    expect(HTTP_PACKAGES.test("@tanstack/react-query")).toBe(false);
  });

  it("recognises api/client by where it resolves", () => {
    const fromApi = join(PREDICTIONS_DIR, "api.ts");

    expect(isApiClient(fromApi, "../../api/client")).toBe(true);
    expect(isApiClient(fromApi, "../../api/client.ts")).toBe(true);
    expect(isApiClient(fromApi, "../../api/ok")).toBe(false);
    expect(isApiClient(fromApi, "./client")).toBe(false);
  });
});

/**
 * The feature folder `specifier`, imported from `file`, lands in, and the
 * path inside it (extension dropped), or `null` outside `features/`.
 */
function featureTarget(
  file: string,
  specifier: string,
): { feature: string; path: string } | null {
  const feature = featureOf(file, specifier);
  if (feature === null) return null;
  let inside: string;
  if (specifier.startsWith(".")) {
    inside = relative(FEATURES_DIR, join(file, "..", ...specifier.split("/")))
      .split(sep)
      .join("/");
  } else {
    inside = (/(^|\/)features\/(.+)$/.exec(specifier) as RegExpExecArray)[2];
  }
  return {
    feature,
    path: withoutExtension(inside.split("/").slice(1).join("/")),
  };
}

/** The predictions modules each other feature may import (FRONTEND-062, FRONTEND-067). */
const MAY_IMPORT: Record<string, string[]> = {
  games: ["GameForecast"],
  schedule: ["schedule"],
  profile: ["PicksRecord", "YourPicks"],
};

/** The feature folder `file` (a shipped source) is in, or `null`. */
function featureOfFile(file: string): string | null {
  const inside = relative(FEATURES_DIR, file);
  return inside.startsWith("..") ? null : inside.split(sep)[0];
}

/** May `file`, outside predictions, import `specifier` if it lands in predictions? */
function mayImportPredictions(file: string, specifier: string): boolean {
  const target = featureTarget(file, specifier);
  if (target === null || target.feature !== "predictions") return true;
  const from = featureOfFile(file);
  return from !== null && (MAY_IMPORT[from] ?? []).includes(target.path);
}

/** Feature modules `features/schedule/` may import (FRONTEND-044, FRONTEND-062). */
const SCHEDULE_MAY_IMPORT = ["games/GameCard", "predictions/schedule"];

function scheduleMayImport(file: string, specifier: string): boolean {
  const target = featureTarget(file, specifier);
  return (
    target === null ||
    target.feature === "schedule" ||
    SCHEDULE_MAY_IMPORT.includes(`${target.feature}/${target.path}`)
  );
}

describe("who may import features/predictions (FRONTEND-062)", () => {
  const others = () =>
    shipped(FEATURES_DIR).filter(
      (file) => featureOfFile(file) !== "predictions",
    );

  it("games imports only GameForecast, schedule only schedule, profile only PicksRecord and YourPicks, no other feature anything", () => {
    const offenders: string[] = [];
    for (const file of others()) {
      for (const specifier of importSpecifiers(read(file))) {
        if (!mayImportPredictions(file, specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(others().length).toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });

  it("features/schedule imports no other feature module but games/GameCard and predictions/schedule", () => {
    const sources = shipped(join(FEATURES_DIR, "schedule"));
    const offenders: string[] = [];
    for (const file of sources) {
      for (const specifier of importSpecifiers(read(file))) {
        if (!scheduleMayImport(file, specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(sources.length).toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });

  it("allows profile only PicksRecord and YourPicks", () => {
    // Guards the sweep above for features/profile (FRONTEND-067).
    const fromOwn = join(FEATURES_DIR, "profile", "OwnProfile.tsx");
    const fromPublic = join(FEATURES_DIR, "profile", "PublicProfile.tsx");

    expect(mayImportPredictions(fromOwn, "../predictions/PicksRecord")).toBe(
      true,
    );
    expect(mayImportPredictions(fromOwn, "../predictions/YourPicks")).toBe(
      true,
    );
    expect(mayImportPredictions(fromOwn, "../predictions/YourPicks.tsx")).toBe(
      true,
    );
    expect(
      mayImportPredictions(fromPublic, "src/features/predictions/PicksRecord"),
    ).toBe(true);
    expect(mayImportPredictions(fromOwn, "../predictions/api")).toBe(false);
    expect(mayImportPredictions(fromOwn, "../predictions/periods")).toBe(false);
    expect(mayImportPredictions(fromOwn, "../predictions/GameForecast")).toBe(
      false,
    );
    expect(mayImportPredictions(fromOwn, "../predictions/schedule")).toBe(
      false,
    );
    expect(
      mayImportPredictions(fromPublic, "../predictions/YourPicks.module.css"),
    ).toBe(false);
    expect(mayImportPredictions(fromOwn, "./ProfileSummary")).toBe(true);
    expect(mayImportPredictions(fromOwn, "../../lib/pickState")).toBe(true);
  });

  it("allows each importer its one module, and nothing else", () => {
    // Guards the sweeps above against a resolver that matches nothing.
    const fromGames = join(FEATURES_DIR, "games", "GamePage.tsx");
    const fromSchedule = join(FEATURES_DIR, "schedule", "SchedulePage.tsx");
    const fromFeed = join(FEATURES_DIR, "feed", "PostNode.tsx");

    expect(mayImportPredictions(fromGames, "../predictions/GameForecast")).toBe(
      true,
    );
    expect(mayImportPredictions(fromGames, "../predictions/schedule")).toBe(
      false,
    );
    expect(mayImportPredictions(fromGames, "../predictions/api")).toBe(false);
    expect(mayImportPredictions(fromGames, "../predictions/figures")).toBe(
      false,
    );
    expect(mayImportPredictions(fromSchedule, "../predictions/schedule")).toBe(
      true,
    );
    expect(
      mayImportPredictions(fromSchedule, "../predictions/schedule.tsx"),
    ).toBe(true);
    expect(
      mayImportPredictions(fromSchedule, "../predictions/GameForecast"),
    ).toBe(false);
    expect(mayImportPredictions(fromSchedule, "../predictions/api")).toBe(
      false,
    );
    expect(mayImportPredictions(fromFeed, "../predictions/GameForecast")).toBe(
      false,
    );
    expect(
      mayImportPredictions(fromFeed, "src/features/predictions/schedule"),
    ).toBe(false);
    expect(mayImportPredictions(fromFeed, "../../api/schedule")).toBe(true);
    expect(mayImportPredictions(fromFeed, "../predictions/PicksRecord")).toBe(
      false,
    );
    expect(mayImportPredictions(fromGames, "../predictions/YourPicks")).toBe(
      false,
    );
    expect(
      mayImportPredictions(fromSchedule, "../predictions/PicksRecord"),
    ).toBe(false);

    expect(scheduleMayImport(fromSchedule, "../games/GameCard")).toBe(true);
    expect(scheduleMayImport(fromSchedule, "../predictions/schedule")).toBe(
      true,
    );
    expect(scheduleMayImport(fromSchedule, "./days")).toBe(true);
    expect(scheduleMayImport(fromSchedule, "../../api/schedule")).toBe(true);
    expect(scheduleMayImport(fromSchedule, "../predictions/figures")).toBe(
      false,
    );
    expect(scheduleMayImport(fromSchedule, "../games/GamePage")).toBe(false);
    expect(scheduleMayImport(fromSchedule, "../feed/PostNode")).toBe(false);
  });
});

/**
 * FRONTEND-008, pinned structurally — what the code *is*, which a behavioural
 * test cannot fully see (brief, "Things to get right").
 *
 * - **A new feature folder.** `features/games/` holds the page
 *   (`GamePage.tsx`). The one formatting module is `src/lib/format.ts`
 *   (FRONTEND-058 moved it out of this folder), and the page's sources use it.
 * - **Reached by address, never by import** ([[0x00-architecture]] Connection
 *   rule, `0x08h-frontend-search-games.md`): no other feature folder
 *   imports anything from `features/games/`, and `features/games/` imports
 *   no other feature. The route table (`routes/`) is the one place that
 *   names the page, the way it names every other feature's page.
 * - **One exception, `FRONTEND-044`**: `features/schedule/` may import
 *   `features/games/GameCard`, the compact card shared with Recent Games (the
 *   spec: "extracted into one shared component that both render"), and
 *   nothing else from this folder.
 * - **FRONTEND-062**: `features/games/` imports one module of another
 *   feature, `features/predictions/GameForecast` (the game page's forecast),
 *   and nothing else from `predictions`, `schedule`, `history`, `account`,
 *   `thread` or any other feature folder. Read by where each import resolves,
 *   so `../../auth/account` and `../../api/schedule` (not features) pass.
 * - **All HTTP through `api/`**, and the failure is the shared `InlineAlert`
 *   from `components/ui/` (a hand-rolled `<p role="alert">` renders the same
 *   role, which is why this is read from disk).
 * - **No raw HTML** in this folder or in `features/feed/` (post text is never
 *   parsed as HTML). The needle is assembled from fragments, so this file does
 *   not match itself.
 *
 * Every sweep is guarded against passing vacuously, the way
 * `features/search/search-isolation.test.ts` does it. Comments are stripped
 * first: stripping can only hide a match, never invent one.
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { describe, expect, it } from "vitest";

import { SRC_DIR } from "../../test/css";

const FEATURES_DIR = join(SRC_DIR, "features");
const GAMES_DIR = join(FEATURES_DIR, "games");
const FEED_DIR = join(FEATURES_DIR, "feed");

const MODULES = ["GamePage.tsx"] as const;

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

/** The last path segment of a specifier, extension dropped. */
function moduleName(specifier: string): string {
  const last = specifier.split("/").pop() ?? specifier;
  return last.replace(/\.[cm]?[jt]sx?$/, "");
}

/** Where `specifier`, imported from `file`, lands inside `features/games/`, or `null`. */
function insideGames(file: string, specifier: string): string | null {
  if (!specifier.startsWith(".")) {
    const match = /(^|\/)features\/games(\/(.*))?$/.exec(specifier);
    return match === null ? null : (match[3] ?? "");
  }
  const resolved = join(file, "..", ...specifier.split("/"));
  const inside = relative(GAMES_DIR, resolved);
  if (inside === "") return "";
  return inside.startsWith("..") || inside.includes(":")
    ? null
    : inside.split(sep).join("/");
}

/** Does `specifier`, imported from `file`, resolve into `features/games/`? */
function reachesGames(file: string, specifier: string): boolean {
  return insideGames(file, specifier) !== null;
}

/** The feature folder allowed to import `features/games/GameCard` (FRONTEND-044). */
const CARD_IMPORTER = join(FEATURES_DIR, "schedule");

function mayImportCard(file: string, specifier: string): boolean {
  const target = insideGames(file, specifier);
  return (
    target !== null &&
    /^GameCard(\.tsx?)?$/.test(target) &&
    !relative(CARD_IMPORTER, file).startsWith("..")
  );
}

/**
 * The feature folder `specifier`, imported from `file`, lands in, and the
 * path inside it (extension dropped), or `null` outside `features/`.
 */
function featureTarget(
  file: string,
  specifier: string,
): { feature: string; path: string } | null {
  let inside: string;
  if (specifier.startsWith(".")) {
    inside = relative(FEATURES_DIR, join(file, "..", ...specifier.split("/")));
    if (inside === "" || inside.startsWith("..") || inside.includes(":"))
      return null;
    inside = inside.split(sep).join("/");
  } else {
    const match = /(^|\/)features\/(.+)$/.exec(specifier);
    if (match === null) return null;
    inside = match[2];
  }
  const [feature, ...rest] = inside.split("/");
  return { feature, path: rest.join("/").replace(/\.[cm]?[jt]sx?$/, "") };
}

/** The one module of another feature `features/games/` may import (FRONTEND-062). */
function mayImportForecast(file: string, specifier: string): boolean {
  const target = featureTarget(file, specifier);
  return (
    target !== null &&
    target.feature === "predictions" &&
    target.path === "GameForecast" &&
    !relative(GAMES_DIR, file).startsWith("..")
  );
}

/** Does `specifier`, imported from a games file, reach another feature it may not? */
function reachesForbiddenFeature(file: string, specifier: string): boolean {
  const target = featureTarget(file, specifier);
  return (
    target !== null &&
    target.feature !== "games" &&
    !mayImportForecast(file, specifier)
  );
}

describe("the games feature's modules exist where the brief names them", () => {
  it.each(MODULES)("has %s", (module) => {
    expect(
      existsSync(join(GAMES_DIR, module)),
      `${module} must live in features/games/`,
    ).toBe(true);
  });

  it("reads source it actually found", () => {
    const sources = shipped(GAMES_DIR);

    expect(sources.length, "features/games has no modules").toBeGreaterThan(0);
    for (const file of sources) {
      expect(
        withoutComments(read(file)).trim().length,
        `${posix(file)} is empty`,
      ).toBeGreaterThan(0);
    }
  });

  it("keeps the formatting module in src/lib, not features/games (FRONTEND-058)", () => {
    expect(
      existsSync(join(SRC_DIR, "lib", "format.ts")),
      "src/lib/format.ts must exist",
    ).toBe(true);
    expect(
      existsSync(join(GAMES_DIR, "format.ts")),
      "features/games/format.ts must be gone",
    ).toBe(false);
  });

  it("formats its figures through lib/format", () => {
    const users = shipped(GAMES_DIR).filter((file) =>
      importSpecifiers(read(file)).some((specifier) =>
        /^\.\.\/\.\.\/lib\/format(\.[jt]s)?$/.test(specifier),
      ),
    );

    expect(
      users.map(posix),
      "no games source imports ../../lib/format",
    ).not.toEqual([]);
  });
});

describe("other features reach the game page by address only", () => {
  it("no other feature folder imports from features/games (schedule: GameCard only)", () => {
    const others = sourceFiles(FEATURES_DIR)
      .filter((file) => !isTest(file))
      .filter((file) => relative(GAMES_DIR, file).startsWith(".."));
    const offenders: string[] = [];
    for (const file of others) {
      for (const specifier of importSpecifiers(read(file))) {
        if (reachesGames(file, specifier) && !mayImportCard(file, specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(others.length, "no other feature sources found").toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });

  it("features/games imports no other feature", () => {
    const sibling =
      /(^|\/)(features\/)?(feed|compose|profile|notifications|search|stats|players)(\/|$)/;
    const offenders: string[] = [];
    for (const file of shipped(GAMES_DIR)) {
      for (const specifier of importSpecifiers(read(file))) {
        if (sibling.test(specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(offenders).toEqual([]);
  });

  it("features/games imports no other feature but predictions/GameForecast (FRONTEND-062)", () => {
    const sources = shipped(GAMES_DIR);
    const offenders: string[] = [];
    for (const file of sources) {
      for (const specifier of importSpecifiers(read(file))) {
        if (reachesForbiddenFeature(file, specifier))
          offenders.push(`${posix(file)} imports ${specifier}`);
      }
    }

    expect(sources.length).toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });

  it("allows predictions/GameForecast, and only it, to games (FRONTEND-062)", () => {
    const fromPage = join(GAMES_DIR, "GamePage.tsx");
    const fromCard = join(GAMES_DIR, "GameCard.tsx");
    const fromSchedule = join(FEATURES_DIR, "schedule", "SchedulePage.tsx");

    expect(mayImportForecast(fromPage, "../predictions/GameForecast")).toBe(
      true,
    );
    expect(mayImportForecast(fromPage, "../predictions/GameForecast.tsx")).toBe(
      true,
    );
    expect(mayImportForecast(fromCard, "../predictions/GameForecast")).toBe(
      true,
    );
    expect(mayImportForecast(fromPage, "../predictions/api")).toBe(false);
    expect(mayImportForecast(fromPage, "../predictions/format")).toBe(false);
    expect(mayImportForecast(fromPage, "../predictions/schedule")).toBe(false);
    expect(mayImportForecast(fromSchedule, "../predictions/GameForecast")).toBe(
      false,
    );
  });

  it("detects an import of another feature from games when there is one", () => {
    // Guards the sweep above against a resolver that matches nothing, and
    // against reading `auth/account` or `api/schedule` as features.
    const fromPage = join(GAMES_DIR, "GamePage.tsx");

    for (const specifier of [
      "../predictions/api",
      "../predictions/schedule",
      "../schedule/days",
      "../history/HistoryPage",
      "../account/AccountPage",
      "../thread/ThreadView",
      "../feed/PostNode",
      "../../features/stats/api",
      "src/features/players/api",
    ]) {
      expect(reachesForbiddenFeature(fromPage, specifier), specifier).toBe(
        true,
      );
    }
    for (const specifier of [
      "../predictions/GameForecast",
      "./GameCard",
      "../games/api",
      "../../auth/account",
      "../../api/schedule",
      "../../routes/modal-flow",
      "@tanstack/react-query",
    ]) {
      expect(reachesForbiddenFeature(fromPage, specifier), specifier).toBe(
        false,
      );
    }
  });

  it("detects an import into features/games when there is one", () => {
    // Guards the sweep above against a resolver that matches nothing.
    const fromFeed = join(FEED_DIR, "PostNode.tsx");

    expect(reachesGames(fromFeed, "../games/GamePage")).toBe(true);
    expect(reachesGames(fromFeed, "../../features/games/format")).toBe(true);
    expect(reachesGames(fromFeed, "./api")).toBe(false);
    expect(reachesGames(fromFeed, "../search/api")).toBe(false);
  });

  it("allows GameCard, and only GameCard, to schedule (FRONTEND-044)", () => {
    const fromSchedule = join(FEATURES_DIR, "schedule", "SchedulePage.tsx");
    const fromStats = join(FEATURES_DIR, "stats", "SeasonsTab.tsx");
    const fromFeed = join(FEED_DIR, "PostNode.tsx");

    expect(mayImportCard(fromSchedule, "../games/GameCard")).toBe(true);
    expect(mayImportCard(fromSchedule, "../games/GamePage")).toBe(false);
    expect(mayImportCard(fromSchedule, "../games/api")).toBe(false);
    expect(mayImportCard(fromSchedule, "../games/format")).toBe(false);
    expect(mayImportCard(fromStats, "../games/GameCard")).toBe(false);
    expect(mayImportCard(fromFeed, "../games/GameCard")).toBe(false);
  });

  it("is wired into the route table", () => {
    const routes = join(SRC_DIR, "routes", "routes.tsx");
    const imported = importSpecifiers(read(routes)).filter((specifier) =>
      reachesGames(routes, specifier),
    );

    expect(imported.map(moduleName)).toContain("GamePage");
  });
});

describe("HTTP and failures go through the shared layers", () => {
  it("fetches through api/", () => {
    const fetchers = shipped(GAMES_DIR).filter((file) =>
      importSpecifiers(read(file)).some((specifier) =>
        /(^|\/)api\//.test(specifier),
      ),
    );

    expect(fetchers.map(posix)).not.toEqual([]);
  });

  it("shows a failure with InlineAlert from components/ui", () => {
    const users = shipped(GAMES_DIR).filter((file) =>
      importSpecifiers(read(file)).some(
        (specifier) =>
          /(^|\/)components\/ui\//.test(specifier) &&
          moduleName(specifier) === "InlineAlert",
      ),
    );

    expect(users.map(posix)).not.toEqual([]);
  });

  it("parsed imports out of the sources it checked", () => {
    const sources = shipped(GAMES_DIR).filter((file) => file.endsWith(".tsx"));

    expect(sources.length).toBeGreaterThan(0);
    for (const file of sources) {
      expect(
        importSpecifiers(read(file)).length,
        `no imports parsed out of ${posix(file)}`,
      ).toBeGreaterThan(0);
    }
  });
});

describe("no raw HTML", () => {
  const needle = ["dangerously", "Set", "Inner", "HTML"].join("");

  it.each([
    ["features/games", GAMES_DIR],
    ["features/feed", FEED_DIR],
  ])("never sets inner HTML from %s", (_name, directory) => {
    const sources = shipped(directory);
    const offenders = sources
      .filter((file) => read(file).includes(needle))
      .map(posix);

    expect(sources.length).toBeGreaterThan(0);
    expect(offenders).toEqual([]);
  });
});

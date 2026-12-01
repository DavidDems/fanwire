// @vitest-environment node
/**
 * The bundle budget, pinned against a real production build (UI-010
 * Baseline c, then each unit of Prompt 20 through `bundle-budgets/`).
 *
 * Runs Vite's own `build()` with the project's `vite.config.ts`, writes
 * nothing (`write: false`), and gzips every output with `zlib.gzipSync` at the
 * default level, which is what Vite's size report uses. 1 kB = 1000 bytes, as
 * Vite reports it.
 *
 * The numbers live in `bundle-budget.ts`: a measured base, plus one file per
 * later unit under `bundle-budgets/` that declares the chunks it changes, adds
 * or removes and how far it may grow the entry (R12, R13). Against the
 * combined budget:
 *
 * - The entry JS stays within its gzip and raw ceilings, and never past
 *   480 kB raw (R1). The entry is the entry chunk plus every chunk it
 *   imports statically, transitively (FRONTEND-046): Rolldown (vite 8) splits
 *   the entry into chunks `index.html` preloads, which load with it. Each file
 *   is gzipped on its own and the sizes summed. On vite 7 it is one chunk.
 * - The entry CSS (the stylesheet the entry chunk imports, plus any a chunk
 *   of the entry's closure imports) stays within its gzip ceiling.
 * - Every lazy output (JS chunk or stylesheet) no unit declares stays within
 *   0.1 kB gzip of its base size; every declared one stays within its
 *   ceiling; a removed one is gone; no output appears that nobody declared;
 *   and no two lazy outputs share a name, so none can hide behind another.
 * - No output file is 500,000 bytes raw or larger.
 */
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";

import { build, type Rollup } from "vite";
import { beforeAll, describe, expect, it } from "vitest";

import {
  FILE_RAW_LIMIT,
  TOLERANCE,
  combine,
  entryClosure,
  type UnitBudget,
} from "./bundle-budget";
import { SRC_DIR } from "./css";

const declared = import.meta.glob<{ default: UnitBudget }>(
  "./bundle-budgets/*.ts",
  { eager: true },
);

const budget = combine(
  Object.entries(declared).map(([path, module]) => {
    const unit = module.default;
    if (!path.endsWith(`/${unit.unit}.ts`))
      throw new Error(`${path} declares ${unit.unit}: name the file after it`);
    return unit;
  }),
);

interface Built {
  fileName: string;
  raw: number;
  gzip: number;
}

let output: (Rollup.OutputChunk | Rollup.OutputAsset)[] = [];

function bytesOf(file: Rollup.OutputChunk | Rollup.OutputAsset): Buffer {
  const content = file.type === "chunk" ? file.code : file.source;
  return typeof content === "string"
    ? Buffer.from(content, "utf8")
    : Buffer.from(content);
}

function measure(file: Rollup.OutputChunk | Rollup.OutputAsset): Built {
  const bytes = bytesOf(file);
  return {
    fileName: file.fileName,
    raw: bytes.length,
    gzip: gzipSync(bytes).length,
  };
}

function chunks(): Rollup.OutputChunk[] {
  return output.filter(
    (file): file is Rollup.OutputChunk => file.type === "chunk",
  );
}

/** The entry chunk and every chunk it imports statically, transitively. */
function entryChunks(): Rollup.OutputChunk[] {
  return entryClosure(entryChunk(), chunks());
}

/** Every stylesheet a chunk of the entry's closure imports. */
function entryCssFiles(): Set<string> {
  return new Set(
    entryChunks().flatMap((chunk) => [
      ...(chunk.viteMetadata?.importedCss ?? []),
    ]),
  );
}

/**
 * Every lazy output by budget name → gzip bytes: each JS chunk outside the
 * entry's closure by its chunk name, and each stylesheet but the entry's as
 * `css:<asset name>`. A list, not a map, so two outputs with one name can be
 * seen.
 */
function lazyOutputs(): [string, number][] {
  const entry = new Set(entryChunks().map((chunk) => chunk.fileName));
  const entryCss = entryCssFiles();
  const js = chunks()
    .filter((chunk) => !entry.has(chunk.fileName))
    .map((chunk) => [chunk.name, measure(chunk).gzip] as [string, number]);
  const css = output
    .filter(
      (file): file is Rollup.OutputAsset =>
        file.type === "asset" &&
        file.fileName.endsWith(".css") &&
        !entryCss.has(file.fileName),
    )
    .map(
      (asset) =>
        [`css:${asset.names[0] ?? asset.fileName}`, measure(asset).gzip] as [
          string,
          number,
        ],
    );
  return [...js, ...css];
}

function entryChunk(): Rollup.OutputChunk {
  const entries = chunks().filter((chunk) => chunk.isEntry);
  expect(
    entries.map((chunk) => chunk.fileName),
    "exactly one entry chunk",
  ).toHaveLength(1);
  return entries[0];
}

beforeAll(async () => {
  const frontend = resolve(SRC_DIR, "..");
  // Vitest runs with NODE_ENV=test; a build under it would bundle React's
  // development copy, which is not what ships.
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

describe("the production bundle (UI-010 Baseline c, Prompt 20 R1, R12, R13)", () => {
  it("built something to measure (not vacuously green)", () => {
    expect(chunks().length).toBeGreaterThan(1);
  });

  // Browsers have no Node `global`. The Cognito SDK's `buffer` polyfill reads
  // `global.TYPED_ARRAY_SUPPORT` at module load, so one bare reference in the
  // entry throws `ReferenceError: global is not defined` and the page stays
  // blank. Rollup's CommonJS plugin rewrote it under vite 7; Rolldown (vite 8)
  // does not, and that shipped. jsdom and Node both define `global`, so no
  // rendering test can see this — only the built code can.
  it("references no bare Node `global`, which browsers do not define", () => {
    // A quoted or backticked "global" is a string value (the leaderboards'
    // `scope=global`, FRONTEND-066), not a reference, so quotes and backticks
    // are excluded on both sides.
    const bareGlobal = /(?<![\w$."'`])global(?![\w$:"'`])/g;
    const offenders = chunks().flatMap((chunk) =>
      [...chunk.code.matchAll(bareGlobal)].map(
        (match) =>
          `${chunk.fileName}: …${chunk.code.slice(
            Math.max(0, match.index - 40),
            match.index + 40,
          )}…`,
      ),
    );
    expect(offenders).toEqual([]);
  });

  it("keeps the entry JS (the entry chunk and its static imports) within its gzip and raw ceilings", () => {
    const files = entryChunks().map(measure);
    const label = files.map((file) => file.fileName).join(" + ");
    const gzip = files.reduce((sum, file) => sum + file.gzip, 0);
    const raw = files.reduce((sum, file) => sum + file.raw, 0);

    expect(gzip, `${label} gzip bytes`).toBeLessThanOrEqual(
      budget.entryJsGzipMax,
    );
    expect(raw, `${label} raw bytes`).toBeLessThanOrEqual(budget.entryJsRawMax);
  });

  it("keeps the entry CSS within its gzip ceiling", () => {
    const importedCss = [...(entryChunk().viteMetadata?.importedCss ?? [])];
    expect(
      importedCss,
      "the entry chunk imports exactly one stylesheet",
    ).toHaveLength(1);

    // A chunk of the entry's closure that imports a stylesheet (Rolldown may
    // split one off) loads it with the entry, so it counts here too.
    const files = [...entryCssFiles()].map((fileName) => {
      const asset = output.find((file) => file.fileName === fileName);
      expect(asset, `${fileName} is in the output`).toBeDefined();
      return measure(asset as Rollup.OutputAsset);
    });
    const label = files.map((file) => file.fileName).join(" + ");
    const gzip = files.reduce((sum, file) => sum + file.gzip, 0);

    expect(gzip, `${label} gzip bytes`).toBeLessThanOrEqual(
      budget.entryCssGzipMax,
    );
  });

  it("gives every lazy output its own name", () => {
    const names = lazyOutputs().map(([name]) => name);
    const repeated = names.filter(
      (name, index) => names.indexOf(name) !== index,
    );

    expect(names.length, "lazy outputs found").toBeGreaterThan(1);
    expect(repeated, "lazy outputs sharing a name").toEqual([]);
  });

  it("keeps every lazy output within its budget, and adds none undeclared", () => {
    const after = new Map(lazyOutputs());

    const drifted = Object.entries(budget.unchanged)
      .map(([name, before]) => ({ name, before, after: after.get(name) }))
      .filter(
        ({ before, after }) =>
          after === undefined || Math.abs(after - before) > TOLERANCE,
      );
    expect(
      drifted,
      "undeclared lazy outputs missing or moved by more than 100 B",
    ).toEqual([]);

    const over = Object.entries(budget.lazyMax)
      .filter(([name]) => !(name in budget.unchanged))
      .map(([name, max]) => ({ name, max, after: after.get(name) }))
      .filter(({ max, after }) => after === undefined || after > max);
    expect(over, "declared lazy outputs missing or over their ceiling").toEqual(
      [],
    );

    const unexpected = [...after.keys()].filter(
      (name) => !(name in budget.lazyMax),
    );
    expect(unexpected, "lazy outputs no budget declares").toEqual([]);
  });

  it("has no output file of 500,000 bytes raw or larger", () => {
    const large = output
      .map(measure)
      .filter((file) => file.raw >= FILE_RAW_LIMIT)
      .map((file) => `${file.fileName}: ${file.raw}`);

    expect(large).toEqual([]);
  });
});

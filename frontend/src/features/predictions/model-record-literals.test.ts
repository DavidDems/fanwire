/**
 * FRONTEND-063: every figure on the record page comes from
 * `GET /predictions/model`, never typed in (`41-elo-model-spec.md`
 * "Wording", ADR 0039). Rendering a second record with other numbers is
 * `ModelRecordPage.test.tsx`'s; this is the static half: no shipped (non-test)
 * file under `features/predictions/` holds the full fixture's figures (25937,
 * 0.6612, 3142) in any spelling a literal could take.
 *
 * Not vacuous: the page module must be among the files read.
 */
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { describe, expect, it } from "vitest";

import { SRC_DIR } from "../../test/css";

const DIR = join(SRC_DIR, "features", "predictions");

/** The figures of `MODEL_RECORD_FULL`, as `25937`, `25_937` or `25,937`. */
const FIGURES: [string, RegExp][] = [
  ["25937", /(?<![\d.])25[_,]?937(?!\d)/],
  ["0.6612", /(?<!\d)0?\.6612(?!\d)/],
  ["3142", /(?<![\d.])3[_,]?142(?!\d)/],
];

function shippedFiles(directory: string): string[] {
  return readdirSync(directory).flatMap((name) => {
    const path = join(directory, name);
    if (statSync(path).isDirectory()) return shippedFiles(path);
    return /\.(tsx?|css)$/.test(name) && !/\.test\.tsx?$/.test(name)
      ? [path]
      : [];
  });
}

function posix(file: string): string {
  return relative(DIR, file).split(sep).join("/");
}

describe("no shipped file under features/predictions types in the fixture's figures", () => {
  const files = shippedFiles(DIR);

  it("reads the record page among the shipped files (not vacuously green)", () => {
    expect(files.map(posix)).toContain("ModelRecordPage.tsx");
  });

  it.each(FIGURES)("no shipped file holds %s", (_figure, pattern) => {
    const holding = files
      .filter((file) => pattern.test(readFileSync(file, "utf8")))
      .map(posix);

    expect(holding).toEqual([]);
  });
});

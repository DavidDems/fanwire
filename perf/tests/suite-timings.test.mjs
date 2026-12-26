import assert from "node:assert/strict";
import { mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import SuiteTimings from "../suites/vitest-timings.mjs";

const module_ = {
  relativeModuleId: "src/a.test.tsx",
  diagnostic: () => ({
    environmentSetupDuration: 400,
    prepareDuration: 100,
    collectDuration: 2000,
    setupDuration: 300,
    duration: 1000,
  }),
  children: {
    allTests: () => [
      { fullName: "a > opens", diagnostic: () => ({ duration: 900 }) },
      { fullName: "a > skipped", diagnostic: () => undefined },
    ],
  },
};

test("vitest's reporter writes the same format as pytest's", async () => {
  const out = join(await mkdtemp(join(tmpdir(), "suite-")), "new", "frontend.json");
  const reporter = new SuiteTimings(out);
  reporter.onTestRunStart();
  await reporter.onTestRunEnd([module_], [], "passed");
  const timings = JSON.parse(await readFile(out, "utf8"));
  assert.equal(timings.schema, 1);
  assert.equal(timings.suite, "frontend");
  assert.equal(timings.passed, true);
  assert.match(timings.started_at, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);
  assert.deepEqual(timings.files, [
    {
      file: "src/a.test.tsx",
      tests: 2,
      phases: { environment: 0.5, setup: 0.3, import: 2, tests: 1 },
    },
  ]);
  assert.deepEqual(timings.tests[0], {
    id: "src/a.test.tsx > a > opens",
    file: "src/a.test.tsx",
    seconds: 0.9,
  });
});

test("a file that cannot be written never fails the suite", async () => {
  const blocked = join(await mkdtemp(join(tmpdir(), "suite-")), "blocked");
  await writeFile(blocked, "a file, not a directory");
  const reporter = new SuiteTimings(join(blocked, "frontend.json"));
  reporter.onTestRunStart();
  await reporter.onTestRunEnd([module_], [], "passed");
});

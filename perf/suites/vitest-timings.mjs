// A vitest reporter that writes the same file as pytest_timings.py, for every
// `frontend-test` run (docker-compose.yml). It only observes: an error here is
// printed and never fails the suite.
import { mkdir, writeFile } from "node:fs/promises";
import { basename, dirname } from "node:path";

const seconds = (ms) => Math.round(ms) / 1000;

export default class SuiteTimings {
  constructor(out) {
    // Vitest passes its options object when it loads the reporter by path.
    this.out = typeof out === "string" ? out : process.env.SUITE_TIMES;
  }

  onTestRunStart() {
    this.started = new Date();
  }

  async onTestRunEnd(modules, _errors, reason) {
    if (!this.out) return;
    try {
      const timings = {
        schema: 1,
        suite: basename(this.out, ".json"),
        passed: reason === "passed",
        started_at: this.started.toISOString().replace(/\.\d+Z$/, "Z"),
        wall_s: seconds(Date.now() - this.started),
        files: modules.map(fileTimes),
        tests: modules.flatMap(testTimes),
      };
      await mkdir(dirname(this.out), { recursive: true });
      await writeFile(this.out, JSON.stringify(timings));
    } catch (error) {
      console.warn(`no suite timings: ${error.message}`);
    }
  }
}

function fileTimes(module) {
  const times = module.diagnostic();
  return {
    file: module.relativeModuleId,
    tests: [...module.children.allTests()].length,
    phases: {
      environment: seconds(
        times.environmentSetupDuration + times.prepareDuration,
      ),
      setup: seconds(times.setupDuration),
      import: seconds(times.collectDuration),
      tests: seconds(times.duration),
    },
  };
}

function testTimes(module) {
  return [...module.children.allTests()].map((test) => ({
    id: `${module.relativeModuleId} > ${test.fullName}`,
    file: module.relativeModuleId,
    seconds: seconds(test.diagnostic()?.duration ?? 0),
  }));
}

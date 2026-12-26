// What API and browser scenarios have in common: the warm-up, the iterations and the order of the
// steps. A runner supplies how one step is done and how a condition is awaited.

import { substitute } from './vars.mjs';

/** An iteration that did not reach its end. The message is shown, so it never holds a URL. */
export class IterationFailed extends Error {}

/**
 * `runOne()` runs one iteration and returns `{sample, spans, failure}`. `onWarm` is awaited
 * between the warm-up and the first iteration.
 */
export async function runIterations(scenario, { iterations, warmup, onWarm }, runOne) {
  for (let i = 0; i < warmup; i += 1) {
    const { failure } = await runOne();
    if (failure) throw new Error(`the warm-up failed: ${failure}`);
  }
  await onWarm?.();

  const result = { samples: [], spans: [], failures: [] };
  for (let iteration = 1; iteration <= iterations; iteration += 1) {
    const { sample, spans, failure } = await runOne();
    result.samples.push({ scenario: scenario.id, iteration, ...sample });
    result.spans.push(...spans);
    if (failure) result.failures.push(`iteration ${iteration}: ${failure}`);
  }
  return result;
}

/**
 * Does the scenario's steps, then waits for its completion. Returns why it failed, or null.
 * `act(step)` does a step and `reach(condition)` tells whether the condition was met in time.
 */
export async function runSteps(scenario, vars, recording, { act, reach }) {
  // Before any step, so that a misspelt variable is an error of the run and not a slow page.
  const steps = scenario.steps.map((step) => fillStep(step, vars));
  const completeWhen = fillCondition(scenario.complete_when, vars);
  const measuredFrom = Math.max(
    0,
    steps.findIndex((step) => step.measure),
  );
  const waitFor = async (condition, original) => {
    if (!(await reach(condition))) {
      throw new IterationFailed(`${describe(original)} did not appear in time`);
    }
  };

  try {
    for (const [i, step] of steps.entries()) {
      if (i === measuredFrom) recording.startMeasurement();
      if (step.wait) await waitFor(step.wait, scenario.steps[i].wait);
      else await attempt(() => act(step), `step ${i + 1}`);
    }
    await waitFor(completeWhen, scenario.complete_when);
    recording.endMeasurement();
    return null;
  } catch (error) {
    if (error instanceof IterationFailed) return error.message;
    throw error;
  }
}

async function attempt(action, name) {
  try {
    await action();
  } catch (error) {
    if (error instanceof IterationFailed) throw error;
    // Not the message: Playwright's and fetch's can quote a URL.
    throw new IterationFailed(`${name} failed (${error.cause?.code ?? error.name})`);
  }
}

const fillStep = (step, vars) =>
  step.wait ? { ...step, wait: fillCondition(step.wait, vars) } : substitute(step, vars);

/** A route is left alone: the braces in it are the template's own. */
const fillCondition = (condition, vars) =>
  condition.selector
    ? { ...condition, selector: substitute(condition.selector, vars) }
    : condition;

const describe = ({ selector, route, min_count }) =>
  selector ? `${min_count} visible "${selector}"` : `${min_count} finished "${route}"`;

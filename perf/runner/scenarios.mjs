// Loads scenario files and refuses any that perf/scenarios.schema.json or the rules below do not
// allow.

import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { basename, join } from 'node:path';

import { findProblem } from './schema.mjs';

export class ScenarioError extends Error {}

const SCHEMA = new URL('../scenarios.schema.json', import.meta.url);

/** The scenarios in the directory in file name order: all of them, or those with the given ids. */
export async function loadScenarios(dir, ids) {
  const entries = await readdir(dir).catch((error) => {
    throw new ScenarioError(`the scenario directory ${dir} cannot be read (${error.code})`);
  });
  const files = entries.filter((name) => name.endsWith('.json')).sort();
  if (files.length === 0) throw new ScenarioError(`${dir} holds no scenario files`);
  const missing = (ids ?? []).filter((id) => !files.includes(`${id}.json`));
  if (missing.length > 0) throw new ScenarioError(`there is no scenario ${missing.join(', ')}`);

  const schema = JSON.parse(await readFile(SCHEMA, 'utf8'));
  const wanted = ids ? files.filter((name) => ids.includes(basename(name, '.json'))) : files;
  return Promise.all(wanted.map((name) => load(dir, name, schema)));
}

async function load(dir, name, schema) {
  const text = (await readFile(join(dir, name), 'utf8')).replaceAll('\r\n', '\n');
  let scenario;
  try {
    scenario = JSON.parse(text);
  } catch (error) {
    throw new ScenarioError(`${name}: not JSON: ${error.message}`);
  }
  const problem = findProblem(schema, scenario) ?? findConflict(scenario, basename(name, '.json'));
  if (problem) throw new ScenarioError(`${name}: ${problem}`);
  return { ...scenario, sha256: createHash('sha256').update(text).digest('hex') };
}

/** The rules that compare two parts of a file. */
function findConflict(scenario, stem) {
  const { id, kind, steps, vars, complete_when } = scenario;
  // This also keeps ids unique, since file names are.
  if (id !== stem) return `the id "${id}" is not the file's name`;
  if (steps.filter((step) => step.measure).length > 1) {
    return 'more than one step has "measure": true';
  }
  if (Object.hasOwn(vars, 'unique')) return 'the name "unique" is reserved';
  if (kind === 'browser') {
    return steps.some((step) => step.request) ? 'a browser scenario has no "request" step' : null;
  }
  if (!steps.every((step) => step.request || step.wait)) {
    return 'the steps of an api scenario are "request" and "wait"';
  }
  if ([complete_when, ...steps.map((step) => step.wait)].some((wait) => wait?.selector)) {
    return 'an api scenario has no page, so it cannot wait for a selector';
  }
  if (scenario.cache !== 'warm' || scenario.network !== 'none') {
    return 'an api scenario has no browser, so its cache is "warm" and its network "none"';
  }
  return null;
}

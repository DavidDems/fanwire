// Runs a `browser` scenario in Chrome, from outside the page: the app carries no measuring code.

import { createRequire } from 'node:module';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { assertLocal, localUrl } from '../runner/hosts.mjs';
import { runIterations, runSteps } from '../runner/iterations.mjs';
import { Recording } from '../runner/recording.mjs';
import { readVars } from '../runner/vars.mjs';
import { recordRequests } from './network.mjs';
import { observePages, readPageMetrics } from './page-metrics.mjs';

const VIEWPORT = { width: 1280, height: 800 };

export async function runBrowserScenario(scenario, options) {
  const { baseUrl, routes, token, clientId, timeoutMs, chromium = loadChromium() } = options;
  assertLocal(baseUrl);
  const vars = await readVars(scenario, { baseUrl, token, timeoutMs });

  const browser = await chromium.launch({ channel: 'chrome' });
  try {
    const openContext = async () => {
      const context = await browser.newContext({ viewport: VIEWPORT });
      await observePages(context);
      if (scenario.auth === 'user') await context.addInitScript(plantSession, { clientId, token });
      return context;
    };
    // The cache belongs to the context, so a warm scenario keeps one for all its iterations.
    const warmContext = scenario.cache === 'warm' ? await openContext() : null;

    return await runIterations(scenario, options, async () => {
      const context = warmContext ?? (await openContext());
      const page = await context.newPage();
      try {
        return await runOnPage(page, scenario, vars, { baseUrl, routes, timeoutMs });
      } finally {
        await (warmContext ? page : context).close();
      }
    });
  } finally {
    await browser.close();
  }
}

async function runOnPage(page, scenario, vars, { baseUrl, routes, timeoutMs }) {
  const recording = new Recording(scenario.id, routes);
  const network = await recordRequests(page, recording, scenario.network);
  const deadline = performance.now() + timeoutMs;
  // Playwright reads a timeout of 0 as "wait for ever".
  const timeLeft = () => Math.max(1, deadline - performance.now());

  const failure = await runSteps(scenario, vars, recording, {
    act: (step) => act(page, step, baseUrl, timeLeft()),
    reach: (condition) =>
      condition.route
        ? recording.until(() => recording.hasFinished(condition), timeLeft())
        : isVisible(page, condition, timeLeft()),
  });
  // Requests of the measurement that are still running get their real duration.
  if (!failure) await recording.until(() => recording.isIdle(), timeoutMs);
  const { sample, spans } = recording.finish();
  network.assertStayedLocal();

  const measuredFrom = scenario.steps.findIndex((step) => step.measure);
  const metrics = await readPageMetrics(page, {
    root: spans[0],
    loadsPage: scenario.steps.slice(Math.max(0, measuredFrom)).some((step) => step.goto),
  });
  return { sample: { ...sample, page: { ...metrics, ...network.bytes } }, spans, failure };
}

async function act(page, step, baseUrl, timeout) {
  if (step.goto) {
    await page.goto(localUrl(baseUrl, step.goto), { waitUntil: 'domcontentloaded', timeout });
  } else if (step.click) {
    await page.locator(step.click).first().click({ timeout });
  } else if (step.type) {
    const field = page.locator(step.type.selector).first();
    await field.pressSequentially(step.type.text, { timeout });
  } else {
    await page.evaluate(() =>
      scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }),
    );
  }
}

/** Looks at the page in every frame it draws: Playwright's own waiting looks every 0.1 to 0.5 s. */
async function isVisible(page, condition, timeout) {
  const enoughAreVisible = ({ selector, min_count }) => {
    const visible = [...document.querySelectorAll(selector)].filter((element) => {
      const { width, height } = element.getBoundingClientRect();
      return width > 0 && height > 0 && element.checkVisibility({ visibilityProperty: true });
    });
    return visible.length >= min_count;
  };
  try {
    await page.waitForFunction(enoughAreVisible, condition, { polling: 'raf', timeout });
    return true;
  } catch (error) {
    if (error.name === 'TimeoutError') return false;
    throw error;
  }
}

/** Runs in the page: the session that amazon-cognito-identity-js looks for in localStorage. */
function plantSession({ clientId, token }) {
  const prefix = `CognitoIdentityServiceProvider.${clientId}.`;
  const user = 'perf-user';
  localStorage.setItem(`${prefix}LastAuthUser`, user);
  const session = { idToken: token, accessToken: token, refreshToken: 'none', clockDrift: '0' };
  for (const [key, value] of Object.entries(session)) {
    localStorage.setItem(`${prefix}${user}.${key}`, value);
  }
}

/** playwright-core from PERF_NODE_MODULES, or from the frontend's own packages. */
function loadChromium() {
  const modules =
    process.env.PERF_NODE_MODULES ??
    fileURLToPath(new URL('../../frontend/node_modules', import.meta.url));
  return createRequire(import.meta.url)(join(modules, 'playwright-core')).chromium;
}

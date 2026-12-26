// Builds the production frontend and serves it on this machine.

import { fork } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import { REPO, run } from '../runner/command.mjs';

export const CLIENT_ID = 'perf-client';

const FRONTEND = fileURLToPath(new URL('frontend/', REPO));
const BUNDLE = fileURLToPath(new URL('perf/results/bundle/', REPO));
const BUILD_TIMEOUT_MS = 300_000;
const START_TIMEOUT_MS = 30_000;

// Set here so that they win over a developer's frontend/.env.local.
const BUILD_ENV = {
  VITE_API_BASE_URL: '/api',
  VITE_COGNITO_REGION: 'eu-west-2',
  VITE_COGNITO_USER_POOL_ID: 'eu-west-2_PERFPOOL',
  VITE_COGNITO_CLIENT_ID: CLIENT_ID,
  VITE_MEDIA_BASE_URL: 'http://localhost/media',
};

export async function buildFrontend() {
  const options = { cwd: FRONTEND, timeoutMs: BUILD_TIMEOUT_MS };
  if (!existsSync(new URL('frontend/node_modules', REPO))) {
    // npm is a script on Windows, which only a shell can start.
    await run('npm ci', [], { ...options, shell: true });
  }
  await run(
    process.execPath,
    ['node_modules/vite/bin/vite.js', 'build', '--outDir', BUNDLE, '--emptyOutDir'],
    { ...options, env: { ...process.env, ...BUILD_ENV } },
  );
}

/** Serves the build, with /api going to the backend's port. Returns `{baseUrl, stop}`. */
export async function startPreview(backendPort) {
  // A process of its own, so that proxying takes no time from the measuring one. It ends by
  // itself when this process does, however that happens.
  const child = fork(new URL('preview-server.mjs', import.meta.url), [FRONTEND, BUNDLE], {
    env: { ...process.env, BACKEND_DEV_PORT: backendPort },
  });
  const stop = () => child.kill();
  const port = await new Promise((resolve, reject) => {
    const fail = (reason) => reject(new Error(`the preview server ${reason}`));
    child.once('message', resolve);
    child.once('exit', () => fail('ended before it was ready'));
    setTimeout(fail, START_TIMEOUT_MS, 'did not start in time').unref();
  }).catch((error) => {
    stop();
    throw error;
  });
  return { baseUrl: `http://localhost:${port}`, stop };
}

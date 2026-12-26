// What a run was made with: the code, the machine, the images and the data.

import { arch, cpus, release, totalmem, type } from 'node:os';

import { compose, run } from './command.mjs';
import { readPostgresVersion, readSeedCounts } from './database.mjs';
import { INSTRUMENTATION_VERSION } from './spans.mjs';

const SERVICES = ['backend-perf', 'postgres-perf'];

/** Call it before the scenarios run: they can add rows. */
export async function readMeta() {
  const sources = {
    commit: () => git('rev-parse', 'HEAD'),
    // Untracked files count too, but not the ones that git ignores.
    dirty: async () => (await git('status', '--porcelain')) !== '',
    started_at: () => new Date().toISOString().replace(/\.\d+Z$/, 'Z'),
    os: () => `${type()} ${release()} ${arch()}`,
    cpus: () => cpus().length,
    memory_bytes: totalmem,
    images: readImages,
    postgres_version: readPostgresVersion,
    workers: readWorkers,
    seed_counts: readSeedCounts,
    instrumentation_version: () => INSTRUMENTATION_VERSION,
  };
  const meta = {};
  const unavailable = {};
  for (const [key, read] of Object.entries(sources)) {
    try {
      meta[key] = await read();
    } catch (error) {
      meta[key] = null;
      unavailable[key] = error.message;
    }
  }
  return { ...meta, unavailable };
}

const git = async (...args) => (await run('git', ['--no-optional-locks', ...args])).trim();

async function readImages() {
  const ids = await Promise.all(SERVICES.map((service) => inspect(service, '{{.Image}}')));
  return Object.fromEntries(SERVICES.map((service, i) => [service, ids[i]]));
}

async function readWorkers() {
  const command = await inspect('backend-perf', '{{json .Config.Cmd}}');
  const [, workers] = command.match(/--workers (\d+)/) ?? [];
  if (!workers) throw new Error("backend-perf's command names no --workers");
  return Number(workers);
}

async function inspect(service, format) {
  const container = (await compose(['ps', '-q', service])).trim();
  return (await run('docker', ['inspect', '--format', format, container])).trim();
}

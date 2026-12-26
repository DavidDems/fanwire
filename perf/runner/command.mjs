// Runs other programs and returns what they print.

import { spawn } from 'node:child_process';

export const REPO = new URL('../../', import.meta.url);

/** The program's stdout. A non-zero exit is an error that quotes the last line of its stderr. */
export function run(command, args, { input = '', timeoutMs = 60_000, ...options } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd: REPO, timeout: timeoutMs, ...options });
    const output = { stdout: [], stderr: [] };
    child.stdout.on('data', (chunk) => output.stdout.push(chunk));
    child.stderr.on('data', (chunk) => output.stderr.push(chunk));
    child.on('error', (error) => reject(new Error(`${command} did not start (${error.code})`)));
    child.on('close', (code, signal) => {
      const text = (name) => Buffer.concat(output[name]).toString('utf8');
      if (code === 0) return resolve(text('stdout'));
      const lastLine = text('stderr').trimEnd().split('\n').at(-1);
      reject(new Error(`${command} ${args[0]} ended with ${code ?? signal}: ${lastLine}`));
    });
    // A program that ends without reading its input is judged by its exit code.
    child.stdin.on('error', () => {});
    child.stdin.end(input);
  });
}

/** `docker compose` with the services of the performance stack. */
export const compose = (args, options) =>
  run('docker', ['compose', '--profile', 'perf', ...args], options);

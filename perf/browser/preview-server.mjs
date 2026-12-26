// Serves a build with Vite's preview server on a free port, which it sends to its parent.
// Arguments: the frontend directory and the build. Started by frontend.mjs.

import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [frontend, outDir] = process.argv.slice(2);
// The parent is gone, even if it was killed.
process.on('disconnect', () => process.exit());

const vite = createRequire(join(frontend, 'package.json')).resolve('vite');
const { preview } = await import(pathToFileURL(vite));
const server = await preview({
  root: frontend,
  build: { outDir },
  preview: { host: 'localhost', port: 0 },
});
process.send(server.httpServer.address().port);

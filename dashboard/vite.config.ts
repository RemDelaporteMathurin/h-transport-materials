import { createReadStream, existsSync, readFileSync, realpathSync, statSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { isMainThread } from 'node:worker_threads';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';
import type { Plugin } from 'vite';

// The folder of the site this dashboard is served from, while the current
// explorer keeps the main address. Set to '' to move it there.
const FOLDER = 'next';

// On Windows a terminal may give the drive as c: where the modules are loaded
// from C:, and Vitest then loads itself twice and finds no test
if (isMainThread) process.chdir(realpathSync.native(process.cwd()));

const SITE = resolve(process.env.HTM_SITE ?? '../_site');
const VERSION = JSON.parse(readFileSync('package.json', 'utf-8')).version as string;

const TYPES: Record<string, string> = {
  '.html': 'text/html',
  '.json': 'application/json',
  '.js': 'text/javascript',
  '.css': 'text/css'
};

/** In development, serves the files pages/build.py wrote (the databases, the
 * record files, the current explorer) next to the dashboard, as on the website. */
function siteFiles(): Plugin {
  return {
    name: 'htm-site-files',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = decodeURIComponent((req.url ?? '/').split(/[?#]/)[0] ?? '/');
        let file = resolve(join(SITE, path));
        if (!file.startsWith(SITE) || (FOLDER && path.startsWith(`/${FOLDER}/`))) return next();
        if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
        if (!existsSync(file)) return next();
        res.setHeader('Content-Type', TYPES[extname(file)] ?? 'application/octet-stream');
        createReadStream(file).pipe(res);
      });
    }
  };
}

export default defineConfig({
  plugins: [
    siteFiles(),
    sveltekit({
      compilerOptions: { runes: true },
      adapter: adapter(),
      paths: { base: FOLDER ? `/${FOLDER}` : '' },
      prerender: {
        // /#htm:... names the record the explorer opens, not an element of the page
        handleMissingId: ({ id, message }) => {
          if (!id.startsWith('htm:')) throw new Error(message);
        }
      }
    })
  ],
  define: {
    __FOLDER__: JSON.stringify(FOLDER),
    __DASHBOARD_VERSION__: JSON.stringify(VERSION)
  },
  test: { include: ['tests/unit/**/*.test.ts'] }
});

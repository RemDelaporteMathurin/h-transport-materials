import { createReadStream, existsSync, readFileSync, realpathSync } from 'node:fs';
import { basename, extname, join, resolve } from 'node:path';
import { isMainThread } from 'node:worker_threads';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';
import type { Plugin } from 'vite';

// On Windows a terminal may give the drive as c: where the modules are loaded
// from C:, and Vitest then loads itself twice and finds no test
if (isMainThread) process.chdir(realpathSync.native(process.cwd()));

const SITE = resolve(process.env.HTM_SITE ?? '../_site');
const VERSION = JSON.parse(readFileSync('package.json', 'utf-8')).version as string;

/** In development, serves the JSON files pages/build.py wrote (the databases,
 * the record files) next to the dashboard, as on the website. Not the pages:
 * those in _site/ are from the last build, not the ones being edited. */
function siteFiles(): Plugin {
  return {
    name: 'htm-site-files',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = decodeURIComponent((req.url ?? '/').split(/[?#]/)[0] ?? '/');
        const file = resolve(join(SITE, path));
        const data = extname(file) === '.json' && basename(file) !== '__data.json'; // that one is SvelteKit's
        if (!file.startsWith(SITE) || !data || !existsSync(file)) return next();
        res.setHeader('Content-Type', 'application/json');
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
      prerender: {
        // /#htm:... names the record the explorer opens, not an element of the page
        handleMissingId: ({ id, message }) => {
          if (!id.startsWith('htm:')) throw new Error(message);
        }
      }
    })
  ],
  define: {
    __DASHBOARD_VERSION__: JSON.stringify(VERSION)
  },
  test: { include: ['tests/unit/**/*.test.ts'] }
});

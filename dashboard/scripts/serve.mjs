// Serves the built site as GitHub Pages does, under /h-transport-materials/:
// npm run serve, then http://localhost:4173/h-transport-materials/next/
import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, resolve } from 'node:path';

const site = resolve(process.env.HTM_SITE ?? '../_site');
const port = Number(process.env.PORT ?? 4173);
const base = '/h-transport-materials/';
const types = {
  '.html': 'text/html; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2'
};

createServer((req, res) => {
  const path = decodeURIComponent(req.url.split(/[?#]/)[0]);
  let file = resolve(join(site, path.slice(base.length)));
  if (!path.startsWith(base) || !file.startsWith(site)) return void res.writeHead(404).end('not found');
  if (existsSync(file) && statSync(file).isDirectory()) {
    if (!path.endsWith('/')) return void res.writeHead(301, { Location: path + '/' }).end();
    file = join(file, 'index.html');
  }
  if (!existsSync(file)) return void res.writeHead(404).end('not found');
  res.writeHead(200, { 'Content-Type': types[extname(file)] ?? 'application/octet-stream' });
  createReadStream(file).pipe(res);
}).listen(port, () => console.log(`http://localhost:${port}${base}`));

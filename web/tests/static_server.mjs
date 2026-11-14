// A tiny static server for the web folder, for the page checks that use the fake backend (?mock=1): it listens on a free port of 127.0.0.1 only, serves files and nothing else, and is closed at the end.
// PTB_WEB_ROOT points it at another copy of the web folder (for example the one from before a change, to see that a check fails there).
import { createServer } from 'node:http';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

export const WEB_ROOT = process.env.PTB_WEB_ROOT || join(dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon' };

// PTB_STATIC_PORT is the first port to try (the next ones, up to 60 of them, are tried when it is busy: some suites start several servers); without it a free port is taken.
async function listen(server) {
  const first = Number(process.env.PTB_STATIC_PORT) || 0;
  if (!first) { await new Promise((r) => server.listen(0, '127.0.0.1', r)); return; }
  for (let port = first; port < first + 60; port++) {
    const got = await new Promise((resolve) => { const fail = () => resolve(false); server.once('error', fail); server.listen(port, '127.0.0.1', () => { server.off('error', fail); resolve(true); }); });
    if (got) return;
  }
  throw new Error(`no free port from ${first} on`);
}

// override(path, text) makes the server give another text for one file (for example mock/result.json with a result that is much longer); override(path, null) puts the file back.
export async function serveWeb(root = WEB_ROOT) {
  const other = new Map();
  const server = createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    const key = decodeURIComponent(u.pathname).replace(/^\//, '');
    if (other.has(key)) { res.writeHead(200, { 'content-type': TYPES[extname(key)] || 'application/octet-stream', 'cache-control': 'no-store' }); res.end(other.get(key)); return; }
    let f = normalize(join(root, decodeURIComponent(u.pathname)));
    if (!f.startsWith(root)) { res.writeHead(403).end(); return; }
    if (existsSync(f) && statSync(f).isDirectory()) f = join(f, 'index.html');
    if (!existsSync(f)) { res.writeHead(404).end('not found'); return; }
    res.writeHead(200, { 'content-type': TYPES[extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' });
    res.end(readFileSync(f));
  });
  await listen(server);
  return { url: `http://127.0.0.1:${server.address().port}/index.html?mock=1`, close: () => server.close(), override: (path, text) => (text == null ? other.delete(path) : other.set(path, text)) };
}

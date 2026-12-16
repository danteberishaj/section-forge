// Tiny static server for the rendered-audit fixture: node test/serve.mjs [port]
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.dirname(fileURLToPath(import.meta.url));
const pkg = path.dirname(root);
const types = { '.html': 'text/html', '.jpg': 'image/jpeg', '.js': 'text/javascript', '.svg': 'image/svg+xml' };
const port = Number(process.argv[2] || 4317);

createServer(async (req, res) => {
  const url = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  // /rendered-audit.js is served from the package root so the page can load the auditor.
  const file = url === '/rendered-audit.js' ? path.join(pkg, 'rendered-audit.js') : path.join(root, url === '/' ? 'fixture.html' : url);
  if (!file.startsWith(pkg)) { res.writeHead(403).end(); return; }
  try {
    const body = await readFile(file);
    res.writeHead(200, { 'content-type': types[path.extname(file)] || 'application/octet-stream' }).end(body);
  } catch { res.writeHead(404).end('not found'); }
}).listen(port, () => console.log(`fixture on http://localhost:${port}`));

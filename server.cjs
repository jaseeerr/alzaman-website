'use strict';

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { pipeline } = require('node:stream');

const RELEASE_AT = Date.parse('2026-12-01T22:22:00+04:00');
const SITE_DIR = path.join(__dirname, 'dist');
const HOLDING_PAGE = fs.readFileSync(path.join(__dirname, 'holding.html'), 'utf8');
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.txt': 'text/plain; charset=utf-8'
};

function indexSite(directory, route, files) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.name.startsWith('.')) continue;
    const diskPath = path.join(directory, entry.name);
    const urlPath = route + '/' + entry.name;
    if (entry.isDirectory()) {
      indexSite(diskPath, urlPath, files);
    } else if (entry.isFile()) {
      files.set(urlPath, diskPath);
    }
  }
}

function sendText(req, res, status, body, headers = {}) {
  res.writeHead(status, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
    'Cache-Control': 'no-store',
    ...headers
  });
  res.end(req.method === 'HEAD' ? undefined : body);
}

function createSiteServer(now = Date.now) {
  const files = new Map();
  indexSite(SITE_DIR, '', files);
  files.set('/', files.get('/index.html'));

  return http.createServer((req, res) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      return sendText(req, res, 405, 'Method not allowed.', { Allow: 'GET, HEAD' });
    }

    const remaining = RELEASE_AT - now();
    if (remaining > 0) {
      const seconds = Math.ceil(remaining / 1000);
      const holding = HOLDING_PAGE.replace('<!-- RELEASE-REFRESH -->',
        '<meta http-equiv="refresh" content="' + seconds + '">');
      return sendText(req, res, 503, holding, {
        'Content-Type': 'text/html; charset=utf-8',
        'Retry-After': String(seconds),
        'X-Robots-Tag': 'noindex, nofollow'
      });
    }

    let pathname;
    try {
      pathname = decodeURIComponent(req.url.split('?')[0]);
    } catch {
      return sendText(req, res, 400, 'Invalid request path.');
    }
    const file = files.get(pathname);
    if (!file) return sendText(req, res, 404, 'Page not found.');

    fs.stat(file, (error, stat) => {
      if (error || !stat.isFile()) return sendText(req, res, 404, 'Page not found.');
      res.writeHead(200, {
        'Content-Type': MIME[path.extname(file)] || 'application/octet-stream',
        'Content-Length': stat.size,
        'Cache-Control': 'no-cache'
      });
      if (req.method === 'HEAD') return res.end();
      pipeline(fs.createReadStream(file), res, () => {});
    });
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT || 3080);
  const host = process.env.HOST || '127.0.0.1';
  createSiteServer().listen(port, host, () => {
    console.log('Al Zaman website listening on http://' + host + ':' + port);
  });
}

module.exports = { createSiteServer, RELEASE_AT };

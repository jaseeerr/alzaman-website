'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const { once } = require('node:events');
const { createSiteServer, RELEASE_AT } = require('../server.cjs');

test('the same running origin opens at exactly 10:22 PM in Dubai', async t => {
  const cutoff = Date.UTC(2026, 11, 1, 18, 22);
  assert.equal(RELEASE_AT, cutoff);
  let now = cutoff - 60_001;
  const server = createSiteServer(() => now);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => new Promise(resolve => {
    server.close(resolve);
    server.closeAllConnections();
  }));
  const origin = 'http://127.0.0.1:' + server.address().port;
  for (const url of ['/', '/index.html?preview=1', '/styles.css', '/assets/dubai-showroom.webp', '/.git/config']) {
    const response = await fetch(origin + url);
    assert.equal(response.status, 503);
    assert.equal(response.headers.get('retry-after'), '61');
    assert.equal(response.headers.get('cache-control'), 'no-store');
    const body = await response.text();
    assert.match(body, /<meta http-equiv="refresh" content="61">/);
    assert.doesNotMatch(body, /assets\/dubai-showroom.webp/);
  }

  now = cutoff - 1;
  const head = await fetch(origin + '/', { method: 'HEAD' });
  assert.equal(head.status, 503);
  assert.equal(head.headers.get('retry-after'), '1');
  assert.equal(await head.text(), '');

  now = cutoff;
  const home = await fetch(origin + '/');
  assert.equal(home.status, 200);
  assert.match(await home.text(), /From Dubai,/);
  assert.equal(home.headers.get('retry-after'), null);
  const asset = await fetch(origin + '/assets/dubai-showroom.webp', { method: 'HEAD' });
  assert.equal(asset.status, 200);
  assert.equal(asset.headers.get('content-type'), 'image/webp');

  now = cutoff + 1;
  for (const url of ['/index.html?cached=1', '/styles.css', '/assets/al-zaman-symbol.svg']) {
    assert.equal((await fetch(origin + url)).status, 200);
  }
  for (const url of ['/unknown', '/.git/config', '/holding.html', '/server.cjs']) {
    assert.equal((await fetch(origin + url)).status, 404);
  }
  assert.equal((await fetch(origin + '/', { method: 'POST' })).status, 405);
});

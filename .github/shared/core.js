// Shared pieces for the add-on workers (plugins, languages, themes).
// Each kind has its own worker; they only share this file.

// A real install comes from a HolyArrs server (Go client), reads from the start,
// and is not from one of our own addresses.
export function realInstall(request, env) {
  const ua = request.headers.get('user-agent') || '';
  if (!ua.startsWith('Go-http-client/')) return false;
  const range = request.headers.get('range');
  if (range && !/^bytes=0-$/.test(range.trim())) return false;
  const ip = request.headers.get('cf-connecting-ip') || '';
  const own = (env.OWN_IPS || '').split(',').map((x) => x.trim()).filter(Boolean);
  const p64 = (a) => (a.includes(':') ? a.split(':').slice(0, 4).join(':') : a);
  return !own.some((o) => o === ip || (o.includes(':') && p64(o) === p64(ip)));
}

// Counts one download, once per server, file and day. Repeats the same day are
// dropped; the check uses a hash with a salt that is thrown away every day.
// seen and store are [namespace, name] pairs; also is [namespace, name, id] for
// a second total (the old shared "language-packs" count).
export async function countDownload({ request, url, env, seen, store, key, also }) {
  if (request.method !== 'GET' || !realInstall(request, env)) return;
  const day = new Date().toISOString().slice(0, 10);
  const who = (request.headers.get('cf-connecting-ip') || '') + '|' + (request.headers.get('user-agent') || '') + '|' + url.pathname;
  const first = await (await seen[0].get(seen[0].idFromName(seen[1])).fetch('https://counter/seen?day=' + day, { method: 'POST', body: who })).text();
  if (first !== 'new') return;
  const add = (ns, name, id) => ns.get(ns.idFromName(name)).fetch('https://counter/add?id=' + encodeURIComponent(id) + '&day=' + day, { method: 'POST' });
  await add(store[0], store[1], key);
  if (also) await add(also[0], also[1], also[2]);
}

// Sends the request to the real address (the storage origin of this host). A
// request that came in on another host name (a test address) is pointed at host.
export function passThrough(request, url, host) {
  const origin = url.hostname === host ? request : new Request('https://' + host + url.pathname + url.search, request);
  return fetch(origin);
}

export async function fromBucket(bucket, key, request) {
  const range = request.headers.get('range');
  const m = range && /^bytes=(\d+)-(\d*)$/.exec(range.trim());
  const opts = m ? { range: m[2] ? { offset: +m[1], length: +m[2] - +m[1] + 1 } : { offset: +m[1] } } : {};
  const obj = await bucket.get(key, opts);
  if (!obj) return new Response('Not found', { status: 404 });
  const h = new Headers();
  obj.writeHttpMetadata(h);
  h.set('etag', obj.httpEtag);
  h.set('cache-control', 'no-cache');
  h.set('accept-ranges', 'bytes');
  if (m) {
    const end = obj.range.offset + obj.range.length - 1;
    h.set('content-range', `bytes ${obj.range.offset}-${end}/${obj.size}`);
    return new Response(obj.body, { status: 206, headers: h });
  }
  return new Response(obj.body, { headers: h });
}

export async function read(ns, name) {
  return (await ns.get(ns.idFromName(name)).fetch('https://counter/read')).json();
}

export async function listIds(bucket, file) {
  const obj = await bucket.get(file);
  if (!obj) return [];
  try {
    const b = JSON.parse(atob((await obj.json()).payload));
    return (b.entries || []).filter((e) => e && e.id).map((e) => e.id);
  } catch {
    return [];
  }
}

export async function baseOf(bucket) {
  const obj = await bucket.get('stats.json');
  if (!obj) return {};
  try {
    return await obj.json();
  } catch {
    return {};
  }
}

// Builds the public stats file: lifetime downloads, last 7 days, first-listed date.
export async function build(stub, live, base, ids) {
  const listed = await (await stub.fetch('https://counter/listed', { method: 'POST', body: JSON.stringify(ids.filter((id) => !(base[id] && base[id].listed))) })).json();
  const now = new Date();
  const keep = new Set([...Array(7)].map((_, k) => new Date(now - k * 864e5).toISOString().slice(0, 10)));
  const out = {};
  for (const id of new Set([...Object.keys(base), ...Object.keys(live.totals), ...Object.keys(listed)])) {
    let week = 0;
    for (const [d, per] of Object.entries(live.days)) if (keep.has(d)) week += per[id] || 0;
    out[id] = { ...(listed[id] ? { listed: listed[id] } : {}), ...(base[id] || {}), downloads: live.totals[id] || 0, week, updated: now.toISOString().slice(0, 19) + 'Z' };
  }
  return out;
}

export function json(out) {
  return new Response(JSON.stringify(out), {
    headers: { 'content-type': 'application/json', 'cache-control': 'public, max-age=30', 'access-control-allow-origin': '*' },
  });
}

// One address for every add-on kind: api.holyarrs.com/addons/<kind>/... gives the
// same files as the kind's own host. Returns the path without the prefix, or null.
export const API_HOST = 'api.holyarrs.com';
export function addonsPath(url, kind) {
  const p = '/addons/' + kind + '/';
  return url.pathname.startsWith(p) ? url.pathname.slice(p.length - 1) : null;
}

// A file from a bucket for the /addons/ address. Versioned files (the version is in
// the name, so the bytes never change) stay in the edge cache for a year; lists
// change on every publish and are kept a minute.
export async function served(bucket, key, request, ctx, immutable) {
  const cc = immutable ? 'public, max-age=31536000, immutable' : 'public, max-age=60';
  const cacheable = immutable && request.method === 'GET' && !request.headers.get('range') && typeof caches !== 'undefined';
  const ck = cacheable ? new Request(new URL(request.url).origin + new URL(request.url).pathname) : null;
  if (cacheable) {
    const hit = await caches.default.match(ck);
    if (hit) return hit;
  }
  const res = await fromBucket(bucket, key, request);
  if (res.status === 200 || res.status === 206) res.headers.set('cache-control', cc);
  if (cacheable && res.status === 200) {
    const put = caches.default.put(ck, res.clone());
    if (ctx && ctx.waitUntil) ctx.waitUntil(put); else await put;
  }
  return res;
}

// Stores counts in SQLite. Tables: c (counts per key and day), l (first-listed
// dates), meta, seen (today's download hashes, cleared each day).
export class Counter {
  constructor(state) {
    this.ctxStorage = state.storage;
    this.sql = state.storage.sql;
    this.sql.exec('CREATE TABLE IF NOT EXISTS c (id TEXT, day TEXT, n INTEGER, PRIMARY KEY (id, day))');
    this.sql.exec('CREATE TABLE IF NOT EXISTS l (id TEXT PRIMARY KEY, at TEXT)');
    this.sql.exec('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)');
    this.sql.exec('CREATE TABLE IF NOT EXISTS seen (day TEXT, h TEXT, PRIMARY KEY (day, h))');
    if ([...this.sql.exec("SELECT v FROM meta WHERE k = 'v' AND v = '3'")].length === 0) {
      this.sql.exec('DELETE FROM c');
      this.sql.exec("INSERT OR REPLACE INTO meta VALUES ('v', '3')");
    }
  }

  async fetch(req) {
    const u = new URL(req.url);
    if (u.pathname === '/seen') return new Response(await this.seen(u.searchParams.get('day'), await req.text()));
    if (u.pathname === '/add') {
      const id = u.searchParams.get('id'), day = u.searchParams.get('day'), n = Number(u.searchParams.get('n') || 1);
      this.sql.exec('INSERT INTO c VALUES (?, ?, ?) ON CONFLICT (id, day) DO UPDATE SET n = n + excluded.n', id, day, n);
      return new Response('ok');
    }
    if (u.pathname === '/listed') {
      const at = new Date().toISOString().slice(0, 19) + 'Z';
      for (const id of await req.json()) this.sql.exec('INSERT OR IGNORE INTO l VALUES (?, ?)', String(id).slice(0, 64), at);
      const out = {};
      for (const r of this.sql.exec('SELECT id, at FROM l')) out[r.id] = r.at;
      return Response.json(out);
    }
    // Full copy of this store (backups and moving counts between names).
    if (u.pathname === '/dump') {
      const rows = (q) => [...this.sql.exec(q)].map((r) => Object.values(r));
      return Response.json({ c: rows('SELECT id, day, n FROM c'), l: rows('SELECT id, at FROM l'), meta: rows('SELECT k, v FROM meta'), seen: rows('SELECT day, h FROM seen') });
    }
    // Adds a /dump copy into this store once (tag): counts add up, dates and
    // today's once-a-day hashes are kept (hashes only while this store has no salt yet).
    if (u.pathname === '/load' && req.method === 'POST') {
      const tag = 'loaded-' + u.searchParams.get('tag');
      const d = await req.json();
      if ([...this.sql.exec('SELECT 1 FROM meta WHERE k = ?', tag)].length) return new Response('already');
      const salted = [...this.sql.exec("SELECT 1 FROM meta WHERE k LIKE 'salt-%'")].length > 0;
      this.ctxStorage.transactionSync(() => {
        for (const [id, day, n] of d.c || []) this.sql.exec('INSERT INTO c VALUES (?, ?, ?) ON CONFLICT (id, day) DO UPDATE SET n = n + excluded.n', id, day, n);
        for (const [id, at] of d.l || []) this.sql.exec('INSERT OR IGNORE INTO l VALUES (?, ?)', id, at);
        if (!salted) {
          for (const [k, v] of d.meta || []) if (k.startsWith('salt-')) this.sql.exec('INSERT OR IGNORE INTO meta VALUES (?, ?)', k, v);
          for (const [day, h] of d.seen || []) this.sql.exec('INSERT OR IGNORE INTO seen VALUES (?, ?)', day, h);
        }
        this.sql.exec('INSERT INTO meta VALUES (?, ?)', tag, new Date().toISOString());
      });
      return new Response('loaded');
    }
    const totals = {}, days = {};
    for (const r of this.sql.exec('SELECT id, day, n FROM c')) {
      totals[r.id] = (totals[r.id] || 0) + r.n;
      (days[r.day] ||= {})[r.id] = r.n;
    }
    return Response.json({ totals, days });
  }

  // Returns "new" the first time a hash is seen today. Older days and their salt are deleted.
  async seen(day, who) {
    let salt = [...this.sql.exec("SELECT v FROM meta WHERE k = 'salt-' || ?", day)][0]?.v;
    if (!salt) {
      this.sql.exec("DELETE FROM meta WHERE k LIKE 'salt-%'");
      this.sql.exec('DELETE FROM seen WHERE day <> ?', day);
      salt = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('');
      this.sql.exec("INSERT INTO meta VALUES ('salt-' || ?, ?)", day, salt);
    }
    const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(salt + '|' + who));
    const h = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
    const before = [...this.sql.exec('SELECT 1 FROM seen WHERE day = ? AND h = ?', day, h)].length;
    if (before) return 'seen';
    this.sql.exec('INSERT INTO seen VALUES (?, ?)', day, h);
    return 'new';
  }
}


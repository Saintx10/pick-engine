// SENDING AN ALERT to a phone, the open way every browser understands (Web Push: RFC 8291 for the envelope, RFC 8292 for the signature).
// Nod signs with its own key, made once and kept in the database; each message is sealed so that only that phone can open it.
const enc = new TextEncoder(), join = (...a) => { const r = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { r.set(x, i); i += x.length; } return r; };
export const b64 = (b) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""), bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const P256 = { name: "ECDH", namedCurve: "P-256" }, SIGN = { name: "ECDSA", namedCurve: "P-256" };
const hkdf = async (salt, ikm, info, n) => new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]), n * 8));

// only the browsers' own delivery services: nobody can make Nod knock anywhere else
export const known = (u, any) => { try { const x = new URL(u); return any || (x.protocol === "https:" && (/(^|\.)(fcm\.googleapis\.com|push\.services\.mozilla\.com|push\.apple\.com|notify\.windows\.com)$/.test(x.hostname) || (/\.google\.com$/.test(x.hostname) && x.pathname.startsWith("/fcm/")))); } catch { return false; } };

export async function seal(text, p256dh, auth) {
  const theirs = bytes(p256dh), secret = bytes(auth), me = await crypto.subtle.generateKey(P256, true, ["deriveBits"]), mine = new Uint8Array(await crypto.subtle.exportKey("raw", me.publicKey));
  const shared = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: await crypto.subtle.importKey("raw", theirs, P256, false, []) }, me.privateKey, 256));
  const ikm = await hkdf(secret, shared, join(enc.encode("WebPush: info\0"), theirs, mine), 32), salt = crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey("raw", await hkdf(salt, ikm, enc.encode("Content-Encoding: aes128gcm\0"), 16), "AES-GCM", false, ["encrypt"]), nonce = await hkdf(salt, ikm, enc.encode("Content-Encoding: nonce\0"), 12);
  return join(salt, new Uint8Array([0, 0, 16, 0, mine.length]), mine, new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, key, join(enc.encode(text), new Uint8Array([2])))));
}

let keys = null;
export async function identity(db) {
  if (keys) return keys; const read = () => db.prepare("SELECT v FROM marks WHERE k = 'identity'").first(); let r = await read();
  if (!r) { const k = await crypto.subtle.generateKey(SIGN, true, ["sign"]); await db.prepare("INSERT INTO marks (k, v) VALUES ('identity', ?) ON CONFLICT DO NOTHING").bind(JSON.stringify({ pub: b64(await crypto.subtle.exportKey("raw", k.publicKey)), key: await crypto.subtle.exportKey("jwk", k.privateKey) })).run(); r = await read(); }
  const { pub, key } = JSON.parse(r.v); return (keys = { pub, key: await crypto.subtle.importKey("jwk", key, SIGN, false, ["sign"]) });
}
export async function signature(id, origin, at = Date.now()) {
  const part = (x) => b64(enc.encode(JSON.stringify(x))), t = `${part({ typ: "JWT", alg: "ES256" })}.${part({ aud: origin, exp: Math.floor(at / 1000) + 12 * 3600, sub: "https://nodpicks.pages.dev" })}`;
  return `vapid t=${t}.${b64(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, id.key, enc.encode(t)))}, k=${id.pub}`;
}

// what waits is taken out in one go (so it is never sent twice), sealed and delivered. A phone that is gone is forgotten; a hiccup is tried again.
export async function drain(env, n = 35, newest = false) {        // `newest`: something has just happened and shouldn't stand in line
  const rows = (await env.DB.prepare(`DELETE FROM outbox WHERE id IN (SELECT id FROM outbox ORDER BY ${newest ? "made DESC, id DESC" : "id"} LIMIT ?) RETURNING sub, say, made`).bind(n).all()).results; if (!rows.length) return 0;
  const id = await identity(env.DB), to = new Map((await env.DB.prepare(`SELECT id, endpoint, p256dh, auth FROM subs WHERE id IN (${[...new Set(rows.map((r) => r.sub))].join()})`).all()).results.map((s) => [s.id, s])), signed = {}, gone = new Set(), back = []; let sent = 0;
  await Promise.all(rows.map(async (r) => {
    const s = to.get(r.sub); if (!s) return; const origin = new URL(s.endpoint).origin;
    let shut; try { shut = await seal(r.say, s.p256dh, s.auth); } catch { gone.add(s.id); return; }        // a lock that can't be closed never will be
    try {
      const x = JSON.parse(r.say), a = await (signed[origin] ||= signature(id, origin)), tag = x.from ? "" : String(x.tag || "").replace(/[^\w-]/g, "").slice(0, 32);                  // what may replace what, on its way: never a message from somebody, Google holds such back when there are many
      const q = await fetch(s.endpoint, { method: "POST", headers: { Authorization: a, "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", TTL: "43200", Urgency: "high", ...(tag ? { Topic: tag } : {}) }, body: shut });
      if (q.ok) sent++; else if (q.status === 404 || q.status === 410) gone.add(s.id); else { console.warn("alert refused", q.status, origin, (await q.text()).slice(0, 160)); if (q.status === 429 || q.status >= 500) back.push(r); }
    } catch (e) { console.warn("alert failed", origin, e.message); back.push(r); }
  }));
  const again = back.filter((r) => Date.now() - r.made < 3 * 36e5), jobs = [...again.map((r) => env.DB.prepare("INSERT INTO outbox (sub, say, made) VALUES (?, ?, ?)").bind(r.sub, r.say, r.made)), ...[...gone].flatMap((s) => [env.DB.prepare("DELETE FROM subs WHERE id = ?").bind(s), env.DB.prepare("DELETE FROM watch WHERE sub = ?").bind(s)])];
  if (jobs.length) await env.DB.batch(jobs); return sent;
}

// a phone that wants alerts. A new one starts clean: it may have been given the place of one that left, and nothing meant for that one is its business.
export async function phone(db, { endpoint, keys }, user, prefs) {
  const t = Date.now(), r = await db.prepare("INSERT INTO subs (endpoint, p256dh, auth, user, prefs, made) VALUES (?1, ?2, ?3, ?4, ?5, ?6) ON CONFLICT (endpoint) DO UPDATE SET p256dh = ?2, auth = ?3, user = ?4, prefs = ?5 RETURNING id, made").bind(endpoint, keys.p256dh, keys.auth, user, prefs, t).first();
  if (r.made === t) await db.batch(["DELETE FROM outbox WHERE sub = ? AND made < ?", "DELETE FROM watch WHERE sub = ? AND ? > 0"].map((q) => db.prepare(q).bind(r.id, t))); return r.id;
}

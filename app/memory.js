// THE MEMORY on this phone: every club's and nation's past per competition (machine/memory.py). Downloaded once
// into the phone's own storage, then only the files that changed after each night's run.
'use strict';
const Mem = (() => {
  const C = "bb-memory", HK = "bb-mem-h", files = {};
  let I = null, names = null;
  const norm = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/\b(fc|cf|afc|sc|ac|cd|fk|sk|bk|if|sv|club|de|the)\b/g, " ").replace(/[^a-z0-9]+/g, " ").trim();
  const open = () => "caches" in window ? caches.open(C).catch(() => null) : Promise.resolve(null);
  async function grab(f, fresh) {
    const url = "memory/" + f, c = await open();
    if (!fresh && c) { const r = await c.match(url); if (r) return r.json(); }
    const r = await fetch(url, {cache: "no-store"}).catch(() => null);
    if (!r?.ok) { const old = c && await c.match(url); return old ? old.json() : null; }
    if (c) await c.put(url, r.clone());
    return r.json();
  }
  async function ready() {
    if (I) return I;
    const c = await open(), net = await get("memory/index.json");
    if (net && c) await c.put("memory/index.json", new Response(JSON.stringify(net)));
    I = net || (c && await c.match("memory/index.json").then(r => r?.json()).catch(() => null));
    if (!I) return null;
    names = new Map();
    for (const [club, [lg, aka]] of Object.entries(I.clubs || {})) for (const n of [club, ...(aka || [])]) if (!names.has(norm(n))) names.set(norm(n), {kind: "club", key: club, lg});
    for (const n of I.nations || []) if (!names.has(norm(n))) names.set(norm(n), {kind: "nation", key: n});
    const had = json(HK, {}), todo = Object.entries(I.files || {}).filter(([f, [h]]) => had[f] !== h);
    (async () => { for (const [f, [h]] of todo) if (await grab(f, true)) { had[f] = h; store.set(HK, JSON.stringify(had)); } })();
    return I;
  }
  function find(nm) {
    const k = norm(nm); if (!names || !k) return null;
    if (names.has(k)) return names.get(k);
    let best = null;
    for (const [n, v] of names) if (n.length > 3 && (k.includes(n) || n.includes(k)) && (!best || n.length > best.n.length)) best = {n, v};
    return best?.v || null;
  }
  async function get_(nm) {
    if (!await ready()) return null;
    const w = find(nm); if (!w) return null;
    const f = w.kind === "club" ? `c-${w.lg}.json` : "nations.json", d = await (files[f] ||= grab(f, false));
    const p = d?.[w.key]; return p ? {...p, kind: w.kind} : null;
  }
  return {get: get_, ready};
})();

// THE MEMORY on this phone (19 Dec 2026): every club's and nation's past, per competition (machine/memory.py).
// Downloaded once into the phone's own app storage (Cache Storage: no permission needed), then only the files
// that changed are fetched again after each night's run. ASK answers from it here, on the phone; nothing is sent.
'use strict';
const Mem = (() => {
  const C = "bb-memory", HK = "bb-mem-h";
  let I = null, names = null;
  const files = {};
  const norm = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/\b(fc|cf|afc|sc|ac|cd|fk|sk|bk|if|sv|club|de|the)\b/g, " ").replace(/[^a-z0-9]+/g, " ").trim();
  const open = () => ("caches" in window ? caches.open(C).catch(() => null) : Promise.resolve(null));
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
    const net = await fetch("memory/index.json", {cache: "no-store"}).then(r => r.ok ? r.json() : null).catch(() => null), c = await open();
    if (net && c) await c.put("memory/index.json", new Response(JSON.stringify(net)));
    I = net || (c && await c.match("memory/index.json").then(r => r?.json()).catch(() => null)) || null;
    if (!I) return null;
    names = new Map();
    for (const [club, [lg, aka]] of Object.entries(I.clubs || {})) for (const n of [club, ...(aka || [])]) if (!names.has(norm(n))) names.set(norm(n), {kind: "club", key: club, lg});
    for (const n of I.nations || []) if (!names.has(norm(n))) names.set(norm(n), {kind: "nation", key: n});
    // the night's changes, once, in the background
    const had = JSON.parse(store.get(HK) || "{}"), now = {};
    for (const [f, [h]] of Object.entries(I.files || {})) now[f] = h;
    const todo = Object.keys(now).filter(f => had[f] !== now[f]);
    (async () => { for (const f of todo) { if (await grab(f, true)) { had[f] = now[f]; store.set(HK, JSON.stringify(had)); } } })();
    return I;
  }
  const file = async f => files[f] || (files[f] = grab(f, false));
  // a name as any source spells it ("Man United", "Manchester United", ESPN's) to the memory's own
  function find(nm) {
    if (!names) return null;
    const k = norm(nm); if (!k) return null;
    if (names.has(k)) return names.get(k);
    let best = null;
    for (const [n, v] of names) if (n.length > 3 && (k.includes(n) || n.includes(k)) && (!best || n.length > best.n.length)) best = {n, v};
    return best?.v || null;
  }
  async function get(nm) {
    if (!await ready()) return null;
    const w = find(nm); if (!w) return null;
    const d = await file(w.kind === "club" ? `c-${w.lg}.json` : "nations.json");
    const p = d?.[w.key]; return p ? {...p, kind: w.kind} : null;
  }
  // every club or nation named in a sentence, longest name first
  async function inText(q) {
    if (!await ready()) return [];
    const k = " " + norm(q) + " ", out = [];
    const hits = [...names.keys()].filter(n => n.length > 2 && k.includes(" " + n + " ")).sort((a, b) => b.length - a.length);
    for (const n of hits) { const v = names.get(n); if (!out.some(x => x.key === v.key) && !out.some(x => x.n.includes(n))) out.push({...v, n}); }
    return out.slice(0, 2);
  }
  const compName = c => I?.cups?.[c] || I?.leagues?.[c] || c;
  return {ready, get, inText, compName, index: () => I};
})();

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

// ------------------------------------------------------------ the memory on a match page
function memBlock(home, away) { return `<div data-mem="${esc(home)}|${esc(away)}"><div class="sk" style="height:120px"></div></div>`; }
const rec6 = r => r ? `${r[1]}-${r[2]}-${r[3]}` : "--";
async function fillMem() {
  for (const el of $$("[data-mem]")) {
    if (el.dataset.done) continue; el.dataset.done = "1";
    const [h, a] = el.dataset.mem.split("|"), [H, A] = await Promise.all([Mem.get(h), Mem.get(a)]);
    if (!H && !A) { el.innerHTML = ""; continue; }
    const side = (p, nm, at) => { if (!p) return `<div><b>${esc(nm)}</b><p class="dim sm">Not in the memory yet.</p></div>`;
      const c = p.comps?.[p.lg] || p, v = at === "h" ? c.h : c.a, tm = p.tm;
      return `<div><b>${crestS("", nm)}${esc(nm)}</b>
        <p class="mrow"><span>THIS SEASON</span>${rec6(p.now?.r)}</p>
        <p class="mrow"><span>${at === "h" ? "AT HOME" : "AWAY"} · LEAGUE</span>${rec6(v)}</p>
        ${tm?.n ? `<p class="mrow"><span>SCORED FIRST</span>${tm.first[1]} won of ${tm.first[0]}</p><p class="mrow"><span>LATE GOALS 76'+</span>${tm.bf[5]} for · ${tm.ba[5]} against</p>` : ""}
        ${p.club?.manager ? `<p class="mrow"><span>MANAGER</span>${esc(p.club.manager)}</p>` : ""}</div>`; };
    const m = H?.h2h?.[A?.name] || null;
    el.innerHTML = `<div class="sec"><span class="k">THE MEMORY</span><span class="k">W-D-L</span></div><div class="mem2">${side(H, h, "h")}${side(A, a, "a")}</div>
      ${m ? `<p class="note">Met ${m[0]} times in the league since ${esc(String(m[6][0] || "").slice(0, 4) || "then")}: ${esc(h)} won ${m[1]}, drew ${m[2]}, lost ${m[3]}. Last: ${esc(m[6].slice(-3).join(" · "))}.</p>` : ""}`;
  }
}

// ------------------------------------------------------------ ASK: answered from the memory, in the Machine's admin's voice
// Measured, exact, courteous. Counts in words and "x of y", never a percentage (Admin rule).
const ORD = k => k + (k % 100 >= 11 && k % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][k % 10] || "th");
const MONTH = d => d ? new Date(d.replace(/-00$/, "-01") + "T12:00:00Z").toLocaleString("en-GB", {month: "long", year: "numeric", timeZone: "UTC"}) : "";
const resW = (gf, ga) => gf > ga ? "won" : gf < ga ? "lost" : "drew";
function said5(form) { return form.slice(-5).reverse().map(([, , o, v, gf, ga]) => `${resW(gf, ga)} ${gf}-${ga} ${v === "A" ? "at" : v === "N" ? "against" : "against"} ${o}`).join(", "); }
function curSeason(p) { const s = (p.seasons || []).filter(x => x[1] === p.lg); return s.length ? s[0] : null; }
const A = {
  season(p) {
    const r = p.now?.r, s = curSeason(p), out = [];
    if (r) out.push(`${p.name} this season: ${r[0]} matches in all competitions, ${r[1]} won, ${r[2]} drawn, ${r[3]} lost. ${r[4]} scored, ${r[5]} conceded.`);
    if (s && s[0] === Math.max(...p.seasons.map(x => x[0]))) out.push(`In the ${Mem.compName(s[1])} they are ${ORD(s[2])}, ${s[9]} points from ${s[3]} games.`);
    if (p.form?.length) out.push(`The last five: ${said5(p.form)}.`);
    const all = p.r; if (r && all && r[0] >= 6) {
      const now = r[1] / r[0], then = all[1] / all[0];
      out.push(now > then + 0.08 ? `That is better than their long habit: across the memory they have won ${all[1]} of ${all[0]}.` :
        now < then - 0.08 ? `That is below their long habit: across the memory they have won ${all[1]} of ${all[0]}.` : `Much as they usually are.`);
    }
    if (p.pl?.length) out.push(`Goals come mostly from ${p.pl.slice(0, 2).map(x => `${x[0]} (${x[1]})`).join(" and ")}.`);
    return out.join(" ");
  },
  manager(p) {
    const c = p.club, e = (p.eras || []).at(-1);
    if (!c?.manager && !e) return `I don't have ${p.name}'s manager on record, I'm afraid.`;
    let t = c?.manager ? `${c.manager} has managed ${p.name}${c.manager_since ? ` since ${MONTH(c.manager_since)}` : ""}.` : "";
    if (e && (!c?.manager || e[0] === c.manager)) t += ` Under ${e[0]}: ${e[3]} matches, ${e[4]} won, ${e[5]} drawn, ${e[6]} lost.`;
    const prev = (p.eras || []).slice(-4, -1).reverse().map(x => `${x[0]} (${x[4]} won of ${x[3]})`);
    if (prev.length) t += ` Before that: ${prev.join(", ")}.`;
    return t.trim();
  },
  venue(p, where) {
    const c = p.comps?.[p.lg] || p, v = where === "home" ? c.h : c.a;
    return v ? `${p.name} ${where === "home" ? "at home" : "away"} in the ${Mem.compName(p.lg)}, as far back as the memory goes: ${v[0]} matches, ${v[1]} won, ${v[2]} drawn, ${v[3]} lost, ${v[4]} scored and ${v[5]} conceded.` : `Not enough on record, I'm afraid.`;
  },
  timing(p) {
    const tm = p.tm, ht = p.ht, out = [];
    if (tm?.n) out.push(`In the ${tm.n} matches I have minute by minute: they scored first ${tm.first[0]} times and won ${tm.first[1]} of those; they conceded first ${tm.cfirst[0]} times and still avoided defeat in ${tm.cfirst[1]}. Late goals, from the 76th minute: ${tm.bf[5]} for, ${tm.ba[5]} against.`);
    if (ht) out.push(`At half time, ahead ${ht[0]} times: won ${ht[1]}. Behind ${ht[4]} times: avoided defeat ${ht[5]}. Of their goals, ${ht[6]} came before the break and ${ht[7]} after.`);
    return out.join(" ") || `I have no minute-by-minute record for ${p.name} yet.`;
  },
  discipline(p) {
    const d = p.dc; if (!d) return `No cards or corners on record for ${p.name}.`;
    return `${p.name}, per match: ${d[0] ?? "--"} yellow cards${d[1] ? `, a red about once in ${Math.round(1 / d[1])} matches` : ""}; ${d[2] ?? "--"} corners won and ${d[3] ?? "--"} conceded; ${d[4] ?? "--"} shots taken, ${d[5] ?? "--"} faced.`;
  },
  history(p) {
    const s = (p.seasons || []).filter(x => x[1] === p.lg || I_TOP.includes(x[1])), best = [...s].sort((a, b) => a[2] - b[2])[0], worst = [...s].sort((a, b) => b[2] - a[2])[0];
    let t = `The memory holds ${p.name} from ${p.first}: ${p.r[0]} matches, ${p.r[1]} won, ${p.r[2]} drawn, ${p.r[3]} lost.`;
    if (s.length) t += ` ${s.length} league seasons on record; the best, ${ORD(best[2])} in ${best[0]}; the worst, ${ORD(worst[2])} in ${worst[0]}.`;
    const cups = Object.entries(p.comps || {}).filter(([c]) => Mem.index()?.cups?.[c]).map(([c, v]) => `${Mem.compName(c)} ${v.r[1]} won of ${v.r[0]}`);
    if (cups.length) t += ` In the cups: ${cups.join("; ")}.`;
    return t;
  },
  scorers(p) {
    if (p.kind === "nation") return p.pl?.length ? `${p.name}'s scorers, all time: ${p.pl.slice(0, 4).map(x => `${x[0]} ${x[1]}`).join(", ")}. Lately: ${(p.pl_now || []).slice(0, 3).map(x => `${x[0]} ${x[1]}`).join(", ") || "nobody stands out"}.` : `No scorers on record.`;
    return p.pl?.length ? `This season for ${p.name}: ${p.pl.slice(0, 4).map(x => `${x[0]}, ${x[1]} in ${x[2]} games`).join("; ")}.` : `I don't have this season's scorers for ${p.name} yet.`;
  },
  market(p) {
    const m = p.mk; if (!m) return `No bookmaker prices on record for ${p.name}.`;
    return `Against the bookmakers' closing prices, ${m[0]} matches: ${m[1] >= 0 ? `they did ${m[1].toFixed(0)} wins better than the prices expected` : `they did ${(-m[1]).toFixed(0)} wins worse than the prices expected`}. As favourites, ${m[2][1]} won of ${m[2][0]}. As outsiders, ${m[3][1]} won and ${m[3][2]} drawn of ${m[3][0]}.`;
  },
  h2h(a, b) {
    const m = a.h2h?.[b.name] || null;
    if (!m) return `${a.name} and ${b.name} haven't met in the league within the memory, as far as I can tell.`;
    return `${a.name} against ${b.name}: ${m[0]} meetings, ${a.name} won ${m[1]}, ${m[2]} drawn, ${b.name} won ${m[3]}. Goals ${m[4]}-${m[5]}. The last few: ${m[6].slice(-4).join(", ")}.`;
  },
  nation(p) {
    const y = (p.years || []).at(-1), out = [`${p.name}, internationals since ${p.first}: ${p.r[0]} played, ${p.r[1]} won, ${p.r[2]} drawn, ${p.r[3]} lost.`];
    if (y) out.push(`In ${y[0]}: ${y[1]} played, ${y[2]} won, ${y[3]} drawn, ${y[4]} lost.`);
    if (p.form?.length) out.push(`The last five: ${said5(p.form)}.`);
    return out.join(" ");
  }
};
const I_TOP = ["E0", "SP1", "I1", "D1", "F1"];
const OPEN = ["Very well.", "Of course.", "Let me see.", "Here is what the record says.", "Certainly."];
async function askMemory(q) {
  const t = String(q || "").toLowerCase(), who = await Mem.inText(q);
  if (!Mem.index()) return "The memory hasn't arrived on this phone yet. Give it a moment, and ask again.";
  if (!who.length) return "I'm afraid I don't recognise a club or a country in that. Try a name, as in: how is Arsenal's season going?";
  const [a, b] = await Promise.all(who.map(w => Mem.get(w.key)));
  if (!a) return "I know the name, but its record hasn't reached this phone yet. A moment, please.";
  const say = x => `${OPEN[(t.length + a.name.length) % OPEN.length]} ${x}`;
  if (b && /\bv\b|vs|versus|against|meet|h2h|head/.test(t)) return say(A.h2h(a, b));
  if (a.kind === "nation") return say(/scor|goal/.test(t) ? A.scorers(a) : /late|first|minute/.test(t) ? A.timing(a) : A.nation(a));
  if (/manager|coach|boss|gaffer/.test(t)) return say(A.manager(a));
  if (/\bhome\b/.test(t)) return say(A.venue(a, "home"));
  if (/\baway\b|on the road/.test(t)) return say(A.venue(a, "away"));
  if (/first|late|minute|comeback|half|behind|ahead/.test(t)) return say(A.timing(a));
  if (/card|book|corner|shot|discipline/.test(t)) return say(A.discipline(a));
  if (/history|ever|all.time|record|best|worst|cup/.test(t)) return say(A.history(a));
  if (/scor|goal|player|striker/.test(t)) return say(A.scorers(a));
  if (/price|odds|bookmaker|favourite|underdog|big game/.test(t)) return say(A.market(a));
  return say(A.season(a));
}

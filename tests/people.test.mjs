// The profile server, tried like a stranger would try it. Needs a local copy running: tests/people.sh
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import http from "node:http"; import crypto from "node:crypto"; import { DatabaseSync } from "node:sqlite"; import { daily, ended, morning, news } from "../people/alerts.js"; import { fair, rating } from "../people/folk.js"; import { heard } from "../people/desk.js";
const B = process.env.NOD || "http://localhost:8799", board = JSON.parse(fs.readFileSync(process.env.BOARD || "public/board.json"));
const key = (n) => n.toString(16).padStart(64, "0"), tag = Date.now().toString(36).slice(-5);
class P { constructor(n) { this.n = `${n}_${tag}`; } async ask(m, path, body, h = {}) { const r = await fetch(`${B}/api/${path}`, { method: m, headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...(this.c ? { Cookie: this.c } : {}), ...h }, body: body && JSON.stringify(body) }); const s = r.headers.get("set-cookie"); if (s) { this.set = s; this.c = s.split(";")[0]; } return { s: r.status, ...(await r.json()) }; } get(p) { return this.ask("GET", p); } post(p, b = {}) { return this.ask("POST", p, b); } }
const open = board.picks.filter((p) => Date.parse(p.kickoff) > Date.now() && p.claims?.length), legs = (n = 2, at = 0) => open.slice(at, at + n).map((p) => [p.id, p.claims[0].bet]);
const ada = new P("Ada"), ben = new P("ben"), cy = new P("cy");

test("a profile: made once, strict names, a safe cookie", async () => {
  assert.equal((await ada.get("me")).me, null); assert.equal((await ada.get("slips")).s, 401);
  for (const [n, s] of [["a", 400], ["has space", 400], ["<b>x</b>", 400], ["admin", 409], ["x".repeat(17), 400]]) assert.equal((await ada.post("join", { name: n, key: key(1) })).s, s, n);
  assert.equal((await ada.post("join", { name: ada.n, key: "short" })).s, 400);
  const r = await ada.post("join", { name: ada.n, key: key(1) }); assert.equal(r.s, 200); assert.equal(r.me.name, ada.n); assert.match(ada.set, /HttpOnly/); assert.match(ada.set, /Secure/); assert.match(ada.set, /SameSite=Lax/);
  assert.equal((await new P("x").post("join", { name: ada.n.toUpperCase(), key: key(2) })).s, 409);
  for (const p of [ben, cy]) assert.equal((await p.post("join", { name: p.n, key: key(1) })).s, 200);
});
test("signing in: right, wrong, too often", async () => {
  const x = new P("x"); assert.equal((await x.post("in", { name: ada.n.toLowerCase(), key: key(1) })).me.name, ada.n); assert.equal((await x.get("me")).me.name, ada.n); await x.post("out"); assert.equal((await x.get("me")).me, null);
  const y = new P("y"); assert.equal((await y.post("in", { name: "nobody_here", key: key(1) })).s, 403); let last; for (let i = 0; i < 9; i++) last = await y.post("in", { name: ben.n, key: key(9) }); assert.equal(last.s, 429);
});
test("only this app may change things", async () => {
  assert.equal((await ada.ask("POST", "follow", { name: ben.n, on: true }, { Origin: "https://evil.example" })).s, 403); assert.equal((await ada.ask("POST", "follow", { name: ben.n, on: true }, { "Content-Type": "text/plain" })).s, 403);
  assert.equal((await ada.get("nothing")).s, 404); assert.equal((await ada.ask("DELETE", "me")).s, 404);
});
let sid;
test("a slip is built from the card, not from the phone", async () => {
  const r = await ada.post("slips", { legs: legs() }); assert.equal(r.s, 200); sid = r.slip.sid; const p = open.find((x) => x.id === r.slip.legs[0].id); assert.equal(r.slip.legs[0].odds, p.claims[0].odds); assert.equal(r.slip.proved, true); assert.equal(r.slip.legs.length, 2);
  assert.equal((await ada.post("slips", { legs: legs() })).slip.sid, sid);                                       // the same slip twice is one slip
  assert.equal((await ada.post("slips", { legs: [[open[0].id, "made.up"]] })).s, 409); assert.equal((await ada.post("slips", { legs: [["1", "x"]] })).s, 409); assert.equal((await ada.post("slips", { legs: [legs(1)[0], legs(1)[0]] })).s, 409); assert.equal((await ada.post("slips", { legs: "x" })).s, 400);
});
test("following, the feed, and a hidden profile", async () => {
  assert.equal((await ben.post("follow", { name: ada.n, on: true })).s, 200); assert.equal((await ben.post("follow", { name: ben.n, on: true })).s, 400);
  assert.ok((await ben.get("feed")).slips.some((s) => s.sid === sid && s.by === ada.n)); const u = await ben.get(`u/${ada.n}`); assert.equal(u.person.following, true); assert.equal(u.person.followers, 1); assert.equal(u.slips.length, 1);
  assert.equal((await ada.get("circle")).followers[0].name, ben.n); assert.ok((await cy.get(`find?q=${ada.n.slice(0, 5)}`)).people.some((p) => p.name === ada.n));
  await ada.post("set", { hidden: true }); assert.equal((await ben.get("feed")).slips.length, 0); assert.equal((await ben.get(`u/${ada.n}`)).slips.length, 0); assert.equal((await ada.get(`u/${ada.n}`)).slips.length, 1); assert.equal((await new P("z").get(`s/${sid}`)).slip.by, undefined); await ada.post("set", { hidden: false });
});
test("sending, once each, and blocking", async () => {
  assert.equal((await ada.post("send", { sid, to: [ben.n, cy.n] })).sent, 2); await ada.post("send", { sid, to: [cy.n] }); assert.equal((await cy.get("me")).me.unread, 1); const b = await cy.get("inbox"); assert.equal(b.slips.length, 1); assert.equal(b.slips[0].from, ada.n); assert.equal(b.slips[0].fresh, true); assert.equal((await cy.get("me")).me.unread, 0);
  assert.equal((await ada.post("send", { sid, to: [] })).s, 400); assert.equal((await ada.post("send", { sid: "nope", to: [cy.n] })).s, 404);
  await cy.post("block", { name: ada.n, on: true }); assert.equal((await ada.post("send", { sid, to: [cy.n] })).s, 404); assert.equal((await ada.get(`u/${cy.n}`)).s, 404); assert.equal((await cy.get("inbox")).slips.length, 0); assert.equal((await cy.get(`u/${ada.n}`)).person.blocked, true);
  await cy.post("block", { name: ada.n, on: false }); assert.equal((await ada.get(`u/${cy.n}`)).s, 200);
});
test("old slips come along but are never shown or counted, and strange ones are cleaned", async () => {
  const r = await ben.post("old", { slips: [{ day: "2026-12-26", legs: [{ id: "1", bet: "x", say: "<img src=x>", odds: 2, home: "A", away: "B", kickoff: "2026-12-26T15:00+01:00", sport: "football", logo_h: "javascript:alert(1)", result: "won" }] }, { day: "x" }, null] }); assert.equal(r.s, 200); assert.ok(r.sids[0]); assert.equal(r.sids[1], null);
  assert.equal((await ben.get("slips")).slips[0].legs[0].logo_h, null); assert.equal((await ada.get(`u/${ben.n}`)).slips.length, 0); assert.equal((await ben.get("me")).me.won, 0);
});
test("a link for anyone, without a profile", async () => { const z = new P("z"), r = await z.post("share", { legs: legs(1, 2) }); assert.equal(r.s, 200); assert.equal((await new P("w").get(`s/${r.slip.sid}`)).slip.legs.length, 1); assert.equal((await z.get("s/zzz")).s, 404); const h = await (await fetch(`${B}/s/${sid}`)).text(); assert.match(h, /og:title" content="Nod slip at/); });
test("password, recovery code, leaving", async () => {
  assert.equal((await ben.post("password", { old: key(5), key: key(6) })).s, 403); const other = new P("o"); await other.post("in", { name: ben.n, key: key(1) }); const okay = await ben.post("password", { old: key(1), key: key(6) }); assert.equal(okay.s, 200); assert.equal((await other.get("me")).me, null); assert.equal((await ben.get("me")).me.name, ben.n);
  const c = (await ben.post("code")).code; assert.match(c, /^\w{4}-\w{4}-\w{4}-\w{4}$/); const y = new P("y"); assert.equal((await y.post("reset", { name: ben.n, code: "AAAA", key: key(7) })).s, 403); assert.equal((await y.post("reset", { name: ben.n, code: c.toLowerCase(), key: key(7) })).me.name, ben.n); assert.equal((await y.post("reset", { name: ben.n, code: c, key: key(8) })).s, 403); assert.equal((await ben.get("me")).me, null);
  assert.equal((await y.post("delete", { key: key(1) })).s, 403); assert.equal((await y.post("delete", { key: key(7) })).s, 200); assert.equal((await ada.get(`u/${ben.n}`)).s, 404); assert.equal((await ada.get("me")).me.followers, 0);
  const st = { climbs: [{ stake: 1000 }] }; await ada.post("state", { state: st }); assert.deepEqual(JSON.parse((await ada.get("slips")).state), st);
  await ada.post("drop", { sid }); assert.equal((await ada.get(`s/${sid}`)).s, 404);
});

test("slips mark themselves when somebody looks", async () => {
  const days = fs.readdirSync("public/claims").sort().slice(-5), found = days.map((f) => [f.slice(0, 10), Object.entries(JSON.parse(fs.readFileSync(`public/claims/${f}`)))]).filter(([, x]) => x.length > 3).at(-1), [d, m] = found, w = m.filter(([, x]) => Object.values(x.claims).includes("won")).slice(0, 2), l = m.find(([, x]) => Object.values(x.claims).includes("lost"));
  const leg = ([id, x], r) => ({ id, bet: Object.entries(x.claims).find(([, v]) => v === r)[0], say: "x", odds: 1.5, home: "A", away: "B", kickoff: `${d}T01:00+01:00` }), z = new P("mark"); await z.post("join", { name: z.n, key: key(3) });
  await z.post("old", { slips: [{ day: d, legs: w.map((x) => leg(x, "won")) }, { day: d, legs: [leg(w[0], "won"), leg(l, "lost")] }] }); const s = (await z.get("slips")).slips; assert.deepEqual(s.map((x) => x.state).sort(), ["lost", "won"]); assert.ok(s.every((x) => x.legs.every((y) => y.result && y.final)));
});

// a phone, and the company that delivers to it
class Phone { constructor() { this.dh = crypto.createECDH("prime256v1"); this.pub = this.dh.generateKeys(); this.auth = crypto.randomBytes(16); this.got = []; this.code = 201; this.srv = http.createServer((q, r) => { const c = []; q.on("data", (x) => c.push(x)); q.on("end", () => { if (this.code < 300) this.got.push({ h: q.headers, ...JSON.parse(this.open(Buffer.concat(c))) }); r.writeHead(this.code, { Connection: "close" }).end(); }); }); this.srv.unref(); }
  async on() { await new Promise((r) => this.srv.listen(0, "127.0.0.1", r)); this.endpoint = `http://127.0.0.1:${this.srv.address().port}/push`; return this; }
  sub() { return { endpoint: this.endpoint, keys: { p256dh: this.pub.toString("base64url"), auth: this.auth.toString("base64url") } }; }
  open(b) { const salt = b.subarray(0, 16), n = b[20], theirs = b.subarray(21, 21 + n), body = b.subarray(21 + n), hk = (s, k, i, l) => Buffer.from(crypto.hkdfSync("sha256", k, s, i, l)), ikm = hk(this.auth, this.dh.computeSecret(theirs), Buffer.concat([Buffer.from("WebPush: info\0"), this.pub, theirs]), 32), d = crypto.createDecipheriv("aes-128-gcm", hk(salt, ikm, "Content-Encoding: aes128gcm\0", 16), hk(salt, ikm, "Content-Encoding: nonce\0", 12)); d.setAuthTag(body.subarray(-16)); const t = Buffer.concat([d.update(body.subarray(0, -16)), d.final()]); assert.equal(t.at(-1), 2); return t.subarray(0, -1).toString(); }
  async hears(n, ms = 4000) { const t = Date.now(); while (this.got.length < n && Date.now() - t < ms) await new Promise((r) => setTimeout(r, 50)); assert.equal(this.got.length, n, this.got.map((x) => x.title).join("; ")); return this.got.at(-1); } }
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

test("alerts: a follower, a slip, once each, signed, and only what was asked for", async () => {
  const f = await new Phone().on(), dee = new P("Dee"), eve = new P("Eve"); for (const p of [dee, eve]) await p.post("join", { name: p.n, key: key(1) });
  assert.equal((await dee.post("alerts", { sub: { endpoint: "nonsense", keys: {} } })).s, 400); assert.equal((await dee.post("alerts", { sub: f.sub() })).s, 200);
  await eve.post("follow", { name: dee.n, on: true }); const a = await f.hears(1); assert.equal(a.title, `${eve.n} follows you`); assert.equal(a.url, `/#/u/${eve.n}`); assert.match(a.h.authorization, /^vapid t=/); assert.equal(a.h["content-encoding"], "aes128gcm");
  const [, h, p, sig, k] = a.h.authorization.match(/t=([\w-]+)\.([\w-]+)\.([\w-]+), k=([\w-]+)/), raw = Buffer.from(k, "base64url"), pub = crypto.createPublicKey({ key: { kty: "EC", crv: "P-256", x: raw.subarray(1, 33).toString("base64url"), y: raw.subarray(33).toString("base64url") }, format: "jwk" }); assert.ok(crypto.verify("sha256", Buffer.from(`${h}.${p}`), { key: pub, dsaEncoding: "ieee-p1363" }, Buffer.from(sig, "base64url"))); assert.equal(JSON.parse(Buffer.from(p, "base64url")).aud, f.endpoint.replace("/push", "")); assert.equal((await dee.get("alertkey")).key, k);
  await eve.post("follow", { name: dee.n, on: false }); await eve.post("follow", { name: dee.n, on: true }); await wait(500); await f.hears(1);                       // no knocking again and again
  const s = (await eve.post("slips", { legs: legs() })).slip.sid; await eve.post("send", { sid: s, to: [dee.n] }); await eve.post("send", { sid: s, to: [dee.n] }); const b = await f.hears(2); assert.match(b.title, /sent you a slip/); assert.match(b.body, /^2 matches at \d/); assert.equal(b.url, `/#/s/${s}`);
  const m = (await dee.get("me")).me; assert.equal(m.unread, 2); assert.match(m.last, /sent you/); assert.equal((await dee.get("notes")).notes.length, 2); assert.equal((await dee.get("me")).me.unread, 0);
  await dee.post("alerts", { sub: f.sub(), prefs: { people: false } }); const g = new P("Gus"); await g.post("join", { name: g.n, key: key(1) }); await g.post("follow", { name: dee.n, on: true }); await wait(600); await f.hears(2); assert.equal((await dee.get("notes")).notes.length, 3);
  await dee.post("alerts", { sub: f.sub() }); f.code = 410; await eve.post("follow", { name: g.n, on: true }); const g2 = new P("Hal"); await g2.post("join", { name: g2.n, key: key(1) }); await g2.post("follow", { name: dee.n, on: true }); await wait(700); f.code = 201; const s2 = (await eve.post("slips", { legs: legs(1, 2) })).slip.sid; await eve.post("send", { sid: s2, to: [dee.n] }); await wait(600); await f.hears(2);       // a phone that is gone is forgotten
  await dee.post("alerts", { sub: f.sub() }); await dee.post("out", { endpoint: f.endpoint }); await g.post("send", { sid: s, to: [dee.n] }); await wait(500); await f.hears(2);              // signed out: this phone is nobody's
  f.srv.close();
});
test("alerts: a slip as it goes, how it ends, with a profile and without one", async () => {
  const found = fs.readdirSync("public/claims").sort().slice(-5).map((x) => [x.slice(0, 10), Object.entries(JSON.parse(fs.readFileSync(`public/claims/${x}`)))]).filter(([d, x]) => x.length > 3 && Date.now() - Date.parse(`${d}T20:00Z`) < 64 * 36e5 && Date.parse(`${d}T20:00Z`) < Date.now()).at(-1); if (!found) return console.log("no recent results to try with");
  const [d, m] = found, w = m.filter(([, x]) => Object.values(x.claims).includes("won")).slice(0, 3), l = m.find(([, x]) => Object.values(x.claims).includes("lost")), ko = `${d}T21:00+01:00`, later = new Date(Date.now() + 36e5).toISOString();
  const leg = ([id, x], r, say, k = ko) => ({ id, bet: Object.entries(x.claims).find(([, v]) => v === r)[0], say, odds: 1.5, home: "Lions", away: "Bears", kickoff: k }), f = await new Phone().on(), z = new P("Zed"); await z.post("join", { name: z.n, key: key(1) }); await z.get("tick"); await wait(300); await z.post("alerts", { sub: f.sub() });          // the morning's own alert first, so it isn't counted here
  await z.post("old", { slips: [{ day: d, legs: [leg(w[0], "won", "First"), leg(w[1], "won", "Second", later)] }] }); await z.get("slips"); await z.get("tick"); let a = await f.hears(1); assert.equal(a.title, "1 of 2 landed"); assert.equal(a.body, "First is in. 1 to go at 2.25."); await z.get("slips"); await wait(300); await f.hears(1);
  await z.post("old", { slips: [{ day: d, legs: [leg(w[0], "won", "First"), leg(w[2], "won", "Second")] }] }); await z.get("slips"); await wait(200); await z.post("follow", { name: "nobody_xx", on: true });
  const e = new P("Eli"); await e.post("join", { name: e.n, key: key(1) }); await e.post("follow", { name: z.n, on: true }); await wait(900); const t = f.got.map((x) => x.title); assert.ok(t.includes("Your slip landed"), t.join()); assert.equal(f.got.find((x) => x.title === "Your slip landed").body, "All 2 at 2.25. Well picked.");
  await z.post("old", { slips: [{ day: d, legs: [leg(w[0], "won", "First"), leg(l, "lost", "Third")] }] }); await z.get("slips"); await e.post("send", { sid: (await e.post("slips", { legs: legs() })).slip.sid, to: [z.n] }); await wait(900); const lost = f.got.find((x) => x.title === "Your slip missed"); assert.match(lost.body, /^Third didn't land \(Lions v Bears, \d+-\d+\)\. 1 of 2 did\.$/);
  const y = new P("y"), q = await new Phone().on(); await y.post("alerts", { sub: q.sub() }); const sid = (await y.post("share", { legs: legs(1) })).slip.sid; assert.equal((await y.post("watch", { sid, endpoint: q.endpoint, label: "climb" })).s, 200); assert.equal((await y.post("watch", { sid: "zz", endpoint: q.endpoint })).s, 404); assert.equal((await y.post("silence", { endpoint: q.endpoint })).s, 200); assert.equal((await y.post("watch", { sid, endpoint: q.endpoint })).s, 404); f.srv.close(); q.srv.close();
});
test("alerts: the words", () => {
  const L = (...r) => r.map((result, i) => ({ say: `Pick ${i + 1}`, result, home: "A", away: "B", final: result ? "2-1" : null })), n = (state, legs, fresh = legs, c) => news({ state, legs, odds: 5.018 }, fresh, c);
  assert.deepEqual(n("won", L("won")), { title: "Your slip landed", body: "Pick 1 at 5.02. Well picked." }); assert.equal(n("won", L("won", "void", "won")).body, "2 landed, 1 called off at 5.02. Well picked."); assert.equal(n("won", L("won", "won"), undefined, true).title, "Step landed"); assert.equal(n("lost", L("lost"), undefined, true).title, "The climb is over"); assert.equal(n("void", L("void")).title, "Your slip was called off"); assert.equal(n("open", L("won", "void", null), [L("won", "void")[1]]).body, "Pick 2 is called off. 1 to go at 5.02.");
  const b = { day: "2026-12-29", picks: board.picks, features: board.features }, x = morning(b); assert.match(x.both.body, /^One Fifty: .+ v .+ at 1\.\d\d\. The Six/); assert.equal(morning({ picks: [], features: { fifty: null, six: [1, 2, 3] } }).six.body, "Only 3 good enough today."); assert.equal(morning({ picks: [], features: { fifty: null, six: [1] } }).both, null); for (const y of Object.values(x)) assert.ok(!/%|undefined|null/.test(y.title + y.body));
});
test("alerts: the morning, once, at eight, to those who want it", async () => {
  const db = new DatabaseSync(":memory:"); db.exec(fs.readFileSync("people/schema.sql", "utf8")); const st = (q, a = []) => ({ bind: (...x) => st(q, x), first: async () => db.prepare(q).get(...a) ?? null, all: async () => ({ results: db.prepare(q).all(...a) }), run: async () => ({ meta: { changes: Number(db.prepare(q).run(...a).changes) } }), _: () => db.prepare(q).run(...a) });
  let day = board.day; const env = { DB: { prepare: (q) => st(q), batch: async (l) => l.map((x) => x._()) }, SITE: { fetch: async () => new Response(JSON.stringify({ ...board, day })) } }, at = (h, d = board.day) => Date.parse(`${d}T${h}+01:00`), out = () => db.prepare("SELECT sub, say FROM outbox ORDER BY sub").all().map((r) => [r.sub, JSON.parse(r.say).title]);
  for (const [i, p] of ["slips,people,fifty,six", "fifty", "six", "slips"].entries()) db.prepare("INSERT INTO subs (endpoint, p256dh, auth, prefs, made) VALUES (?, '', '', ?, 0)").run(`e${i}`, p);
  await daily(env, at("07:55")); assert.equal(out().length, 0); await daily(env, at("08:00")); await daily(env, at("08:05")); assert.deepEqual(out(), [[1, "Today's picks are ready"], [2, "One Fifty is ready"], [3, "The Six is ready"]]);
  const next = new Date(Date.parse(`${day}T12:00Z`) + 864e5).toISOString().slice(0, 10); await daily(env, at("08:00", next)); assert.equal(out().length, 3); day = next; await daily(env, at("09:20", next)); assert.equal(out().length, 6);          // not before the new card is there
});
test("alerts go only to the browsers' own services", async () => {
  const { known } = await import("../people/push.js"); for (const u of ["https://fcm.googleapis.com/fcm/send/x", "https://jmt17.google.com/fcm/send/x", "https://updates.push.services.mozilla.com/wpush/v2/x", "https://web.push.apple.com/x", "https://db5p.notify.windows.com/w/?token=x"]) assert.ok(known(u), u);
  for (const u of ["http://fcm.googleapis.com/x", "https://evil.example/fcm.googleapis.com", "https://fcm.googleapis.com.evil.example/x", "https://drive.google.com/x", "https://127.0.0.1/x", "nope"]) assert.ok(!known(u), u);
});

const file = () => { const dir = `${fs.readFileSync("/tmp/nod-try", "utf8").trim()}/v3/d1/miniflare-D1DatabaseObject`, db = new DatabaseSync(`${dir}/${fs.readdirSync(dir).find((f) => /^[0-9a-f]+\.sqlite$/.test(f))}`); db.exec("PRAGMA busy_timeout = 5000"); return db; };
test("the rating: what the odds expected is 6, and it takes a lot to leave it", () => {
  const run = (l) => rating(l.reduce((a, [o, w]) => { const p = fair(o, 1); a[w ? "won" : "lost"]++; a.e += p; a.v += p * (1 - p); return a; }, { won: 0, lost: 0, e: 0, v: 0 })), of = (n, o, w) => [...Array(n)].map((_, i) => [o, i < w]);
  assert.equal(run(of(2, 2, 2)), null); assert.ok(Math.abs(run(of(100, 2, 47)) - 6) < .2); assert.ok(run(of(3, 1.3, 3)) < 7.5, "three safe ones aren't greatness"); assert.ok(run(of(5, 100, 0)) > 5, "missing long shots costs little"); assert.ok(run(of(5, 1.3, 0)) < 3); assert.ok(run(of(40, 2, 28)) > run(of(8, 2, 6))); assert.ok(run(of(200, 1.5, 200)) <= 10 && run(of(200, 1.5, 0)) >= 1);
});
test("everybody's slips, who picks best, and nobody throws their misses away", async () => {
  const db = file(), g = new P("Gia"), h = new P("Hugo"), z = new P("z"); for (const p of [g, h]) await p.post("join", { name: p.n, key: key(1) }); const a = (await g.post("slips", { legs: legs(2) })).slip;
  let l = (await h.get("latest")).slips.find((s) => s.sid === a.sid); assert.equal(l.by, g.n); assert.equal(l.nods, 0); assert.equal(l.user, undefined); assert.equal((await g.get("latest")).slips.some((s) => s.sid === a.sid), false, "your own aren't news to you"); assert.ok((await z.get("latest")).slips.some((s) => s.sid === a.sid), "a stranger may look");
  // three finished ones: a rating. One is thrown away: gone from sight, still in the rating
  const id = db.prepare("SELECT id FROM users WHERE name = ?").get(g.n).id, old = (i, st, o) => { const sid = crypto.randomBytes(5).toString("hex"); db.prepare("INSERT INTO slips (id, user, day, made, odds, legs, bets, proved, state, fair) VALUES (?, ?, '2026-12-20', ?, ?, ?, ?, 1, ?, ?)").run(sid, id, Date.now() - 6 * 864e5 - i, o, JSON.stringify([{ id: `${i}`, bet: "x", say: "x", odds: o, home: "A", away: "B", kickoff: "2026-12-20T15:00+01:00", result: st }]), `t${i}${tag}`, st, fair(o, 1)); return sid; };
  const bad = old(1, "lost", 1.5); old(2, "won", 3); assert.equal((await h.get(`u/${g.n}`)).person.rating, null); assert.equal((await h.get(`u/${g.n}`)).person.toRate, 1); old(3, "lost", 2); const r = (await h.get(`u/${g.n}`)).person; assert.ok(r.rating > 1 && r.rating < 10); assert.equal((await g.get("me")).me.rating, r.rating); assert.equal((await h.get("best")).people.find((p) => p.name === g.n).rating, r.rating);
  assert.equal((await g.post("drop", { sid: bad })).counts, true); assert.equal((await g.get(`s/${bad}`)).s, 404); assert.ok(!(await g.get("slips")).slips.some((s) => s.sid === bad)); assert.equal((await h.get(`u/${g.n}`)).person.rating, r.rating); assert.equal((await h.get(`u/${g.n}`)).person.lost, 2);
  await g.post("set", { hidden: true }); assert.ok(!(await h.get("latest")).slips.some((s) => s.by === g.n)); assert.ok(!(await h.get("best")).people.some((p) => p.name === g.n)); assert.equal((await h.get(`u/${g.n}`)).person.rating, null); await g.post("set", { hidden: false });
  // a nod: once each, never your own, and taken back
  assert.equal((await z.post("nod", { sid: a.sid, on: true })).s, 401); assert.equal((await g.post("nod", { sid: a.sid, on: true })).s, 400); assert.equal((await h.post("nod", { sid: a.sid, on: true })).nods, 1); assert.equal((await h.post("nod", { sid: a.sid, on: true })).nods, 1); l = (await h.get(`s/${a.sid}`)).slip; assert.equal(l.nodded, true); assert.match((await g.get("notes")).notes[0].title, /gave you a nod/); assert.equal((await h.post("nod", { sid: a.sid, on: false })).nods, 0); assert.equal((await h.post("nod", { sid: "0000000000", on: true })).s, 404);
  assert.equal((await g.post("drop", { sid: a.sid })).counts, false); db.close();
});
test("messages: to anybody, no following needed, and nobody can be pestered", async () => {
  const [i, j, k] = ["Ina", "Jude", "Kay"].map((n) => new P(n)); for (const p of [i, j, k]) await p.post("join", { name: p.n, key: key(1) }); const say = (a, b, text) => a.post("write", { to: b.n, text });
  assert.equal((await new P("z").get("chats")).s, 401); assert.equal((await i.get(`chat/${j.n}`)).why, "");
  assert.equal((await say(i, j, "  <b>hi</b>\n\n\n\nthere ")).s, 200); assert.equal((await say(i, j, " ")).s, 400); assert.equal((await say(i, j, "x".repeat(501))).s, 400); assert.equal((await say(i, i, "me")).s, 400); assert.equal((await say(i, { n: "nobody_xx" }, "hi")).s, 404);
  await say(i, j, "two"); await say(i, j, "three"); assert.equal((await j.get("me")).me.mail, 3); let c = (await j.get("chats")).chats; assert.equal(c[0].with, i.n); assert.equal(c[0].fresh, 3); assert.equal((await i.get(`chat/${j.n}`)).said.at(-1).seen, false); const t = await j.get(`chat/${i.n}`); assert.equal(t.said[0].text, "<b>hi</b>\n\nthere"); assert.equal(t.said[0].mine, false); assert.equal((await j.get("me")).me.mail, 0); assert.equal((await i.get(`chat/${j.n}`)).said.at(-1).seen, true);
  for (let n = 4; n <= 10; n++) assert.equal((await say(i, j, `${n}`)).s, 200); const no = await say(i, j, "eleven"); assert.equal(no.s, 403); assert.match(no.error, /answer/);
  assert.equal((await say(j, i, "hello")).s, 200); assert.equal((await say(i, j, "four")).s, 200);
  assert.deepEqual((await k.get(`chat/${i.n}`)).said, [], "nobody reads another's"); assert.equal((await k.get("chats")).chats.length, 0);
  // a slip sent is in the conversation; one that was removed says so
  const s = (await i.post("slips", { legs: legs(1, 1) })).slip; await i.post("send", { sid: s.sid, to: [j.n] }); let last = (await j.get(`chat/${i.n}`)).said.at(-1); assert.equal(last.slip, s.sid); assert.equal(last.legs, 1); await i.post("drop", { sid: s.sid }); last = (await j.get(`chat/${i.n}`)).said.at(-1); assert.equal(last.legs, null);
  // messages switched off: only those already talking go on
  await j.post("set", { dm: false }); assert.equal((await j.get("me")).me.dm, false); assert.equal((await j.get("me")).me.hidden, false); await k.post("follow", { name: j.n, on: true }); assert.equal((await say(k, j, "hey")).s, 403); assert.equal((await say(i, j, "still here")).s, 200);
  // reported: the owner gets what they wrote, and only that. Blocked: silence both ways
  assert.equal((await j.post("report", { name: i.n, why: "Asking for money" })).s, 200); const db = file(), r = db.prepare("SELECT * FROM reports ORDER BY made DESC LIMIT 1").get(); assert.equal(r.why, "Asking for money"); assert.ok(r.said.includes("still here") && !r.said.includes("hello")); db.close();
  await j.post("block", { name: i.n, on: true }); assert.equal((await say(i, j, "hey")).s, 404); assert.equal((await say(j, i, "hey")).s, 404); assert.equal((await i.get("chats")).chats.length, 0); assert.equal((await i.get(`chat/${j.n}`)).s, 404);
  await i.post("delete", { key: key(1) }); const e = file(); assert.equal(e.prepare("SELECT count(*) n FROM msgs WHERE a NOT IN (SELECT id FROM users) OR b NOT IN (SELECT id FROM users)").get().n, 0); e.close();
});
test("alerts: a message, and a new slip from somebody you follow, but not every slip", async () => {
  const m = new P("Mo"), n = new P("Nia"), ph = await new Phone().on(); for (const p of [m, n]) await p.post("join", { name: p.n, key: key(1) }); await n.get("tick"); await wait(300); await n.post("alerts", { sub: ph.sub(), prefs: { fifty: false, six: false } }); await n.post("follow", { name: m.n, on: true });
  await m.post("slips", { legs: legs(2) }); let a = await ph.hears(1); assert.equal(a.title, `${m.n} has a new slip`); assert.match(a.url, /#\/s\//); await m.post("slips", { legs: legs(1, 1) }); await wait(500); assert.equal(ph.got.length, 1);
  await m.post("write", { to: n.n, text: "Take the under" }); a = await ph.hears(2); assert.equal(a.title, m.n); assert.equal(a.body, "Take the under"); assert.equal(a.url, `/#/chat/${m.n}`); assert.ok(!(await n.get("notes")).notes.some((x) => x.body === "Take the under")); ph.srv.close();
});
test("a slip brought along with every result on it gets its verdict", async () => {
  const o = new P("Ola"); await o.post("join", { name: o.n, key: key(1) }); const l = (id, result) => ({ id, bet: "x", say: "x", odds: 2, home: "A", away: "B", kickoff: "2026-12-26T15:00+01:00", sport: "football", result }); await o.post("old", { slips: [{ day: "2026-12-26", legs: [l("1", "won"), l("2", "won")] }, { day: "2026-12-26", legs: [l("1", "won"), l("3", "lost")] }] });
  assert.deepEqual((await o.get("slips")).slips.map((s) => s.state).sort(), ["lost", "won"]);
});
test("what is counted about a phone: known things only, cleaned, never tied together", () => {
  const w = heard({ what: ["open", "zzz"], screen: "card", phone: { make: "Samsung<script>", model: "SM-A155F", system: "Android 14", browser: "Chrome", from: "evil" } }, { country: "NG", region: "Lagos", city: "Ikeja" }); assert.ok(w.includes("place:NG|Lagos|Ikeja") && w.includes("make:Samsungscript") && w.includes("model:SM-A155F") && w.includes("screen:card") && w.includes("land:NG")); assert.ok(!w.some((x) => /zzz|evil|</.test(x)));
  assert.deepEqual(heard({ what: ["slip"], phone: { make: "x" } }, { country: "NG" }), ["slip"], "a place is counted once a day, with the first opening"); assert.deepEqual(heard({ screen: "nowhere" }), []); assert.deepEqual(heard({}), []);
});

test("a message can answer another, and be felt about; never one from somewhere else", async () => {
  const [a, b, c] = ["Remi", "Sade", "Tolu"].map((n) => new P(n)); for (const p of [a, b, c]) await p.post("join", { name: p.n, key: key(1) });
  const first = (await a.post("write", { to: b.n, text: "who do you like?" })).said.at(-1), back = (await b.post("write", { to: a.n, text: "the Hawks", re: first.id })).said.at(-1); assert.deepEqual(back.re, { id: first.id, mine: false, text: "who do you like?" });
  assert.equal((await a.get(`chat/${b.n}`)).said.at(-1).re.mine, true); assert.equal((await c.post("write", { to: b.n, text: "psst", re: first.id })).said.at(-1).re, undefined, "somebody else's message can't be quoted");
  assert.equal((await c.post("feel", { with: a.n, msg: first.id, e: "\u{1F525}" })).s, 404); assert.equal((await b.post("feel", { with: a.n, msg: first.id, e: "<b>" })).s, 400);
  let m = (await b.post("feel", { with: a.n, msg: first.id, e: "\u{1F525}" })).said[0]; assert.deepEqual(m.felt, [["\u{1F525}", 1]]); assert.equal(m.my, "\u{1F525}"); await a.post("feel", { with: b.n, msg: first.id, e: "\u{1F525}" }); assert.deepEqual((await a.get(`chat/${b.n}`)).said[0].felt, [["\u{1F525}", 2]]); m = (await b.post("feel", { with: a.n, msg: first.id, e: null })).said[0]; assert.deepEqual(m.felt, [["\u{1F525}", 1]]); assert.equal(m.my, undefined);
  await a.post("unsay", { with: b.n, msg: first.id }); assert.deepEqual((await b.get(`chat/${a.n}`)).said.at(-1).re, { gone: true });
  // the same in a group; and what was said before you came in is never shown, not even in an answer
  await b.post("follow", { name: a.n, on: true }); const g = (await a.post("group", { name: "Hawks", people: [b.n] })).group, one = (await a.post("say", { id: g.id, text: "secret" })).group.said.at(-1); const two = (await b.post("say", { id: g.id, text: "wow", re: one.id })).group.said.at(-1); assert.equal(two.re.by, a.n); assert.equal(two.re.text, "secret");
  await c.post("enter", { link: g.link }); await new Promise((r) => setTimeout(r, 5)); const late = (await b.post("say", { id: g.id, text: "again", re: one.id })).group; assert.equal(late.said.at(-1).re.text, "secret"); assert.deepEqual((await c.get(`group/${g.id}`)).group.said.at(-1).re, { gone: true });
  assert.equal((await c.post("feel", { id: g.id, msg: one.id, e: "\u{1F44D}" })).s, 404); assert.equal((await b.post("feel", { id: g.id, msg: one.id, e: "\u{1F44D}" })).group.said.find((x) => x.id === one.id).my, "\u{1F44D}");
  // a quick look: the newest thing waiting
  const p = await a.get("peek"); assert.equal(p.new.room, g.id); assert.match(p.new.body, /again/); assert.ok(p.mail >= 1); assert.equal((await new P("z").get("peek")).s, 401);
});
test("a picture: a small photo and nothing else; gone with its owner", async () => {
  const a = new P("Uche"), z = new P("Zack"); for (const p of [a, z]) await p.post("join", { name: p.n, key: key(1) }); const jpg = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), crypto.randomBytes(900)]), pic = (b) => a.post("pic", { data: b.toString("base64") });
  assert.equal((await pic(Buffer.from("<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>".repeat(9)))).s, 400); assert.equal((await pic(Buffer.concat([jpg, Buffer.alloc(95000)]))).s, 400); assert.equal((await a.post("pic", { data: "%%%" })).s, 400); assert.equal((await new P("q").post("pic", { data: "x" })).s, 401);
  const { at } = await pic(jpg); assert.ok(at); assert.equal((await z.get("pics")).pics[a.n.toLowerCase()], at); const r = await fetch(`${B}/api/pic/${a.n}`); assert.equal(r.headers.get("content-type"), "image/jpeg"); assert.equal(r.headers.get("x-content-type-options"), "nosniff"); assert.deepEqual(Buffer.from(await r.arrayBuffer()), jpg); assert.equal((await fetch(`${B}/api/pic/${z.n}`)).status, 404);
  await a.post("set", { hidden: true }); assert.equal((await new P("q").get("pics")).pics[a.n.toLowerCase()], undefined); assert.ok((await z.get("pics")).pics[a.n.toLowerCase()]); await a.post("pic", { off: true }); assert.equal((await fetch(`${B}/api/pic/${a.n}`)).status, 404); await pic(jpg); await a.post("delete", { key: key(1) }); const e = file(); assert.equal(e.prepare("SELECT count(*) n FROM pics WHERE user NOT IN (SELECT id FROM users)").get().n, 0); e.close();
});
test("a new name: with the password, once a week, and the old one stays theirs", async () => {
  const a = new P("Vera"), z = new P("Wale"); for (const p of [a, z]) await p.post("join", { name: p.n, key: key(1) }); const was = a.n, next = `Vee_${tag}`; await z.post("write", { to: was, text: "yo" });
  assert.equal((await a.post("name", { name: next, old: key(9), key: key(2) })).s, 403); assert.equal((await a.post("name", { name: z.n, old: key(1), key: key(2) })).s, 409); assert.equal((await a.post("name", { name: "admin", old: key(1), key: key(2) })).s, 409); assert.equal((await a.post("name", { name: "no spaces", old: key(1), key: key(2) })).s, 400);
  const r = await a.post("name", { name: next, old: key(1), key: key(2) }); assert.equal(r.s, 200); assert.equal(r.me.name, next); assert.equal((await a.get("me")).me.name, next); assert.equal((await z.get(`u/${was}`)).person.name, next); assert.equal((await z.get("chats")).chats[0].with, next); assert.equal((await z.post("write", { to: was, text: "still you?" })).s, 200);
  assert.equal((await new P("x").post("join", { name: was, key: key(3) })).s, 409); assert.equal((await new P("x").post("in", { name: next, key: key(2) })).s, 200); assert.equal((await new P("x").post("in", { name: was, key: key(1) })).s, 403);
  assert.equal((await a.post("name", { name: `Vex_${tag}`, old: key(2), key: key(4) })).s, 429); assert.equal((await a.post("name", { name: next.toUpperCase(), old: key(2), key: key(5) })).me.name, next.toUpperCase());                       // only the size of the letters: any time
});
test("what several people have on is counted by person, before kick-off only", async () => {
  const ps = ["Xena", "Yemi", "Zara"].map((n) => new P(n)); for (const p of ps) { await p.post("join", { name: p.n, key: key(1) }); await p.post("slips", { legs: legs(1, 3) }); } const h = (await new P("q").get("latest")).hot, [id, bet] = legs(1, 3)[0], x = h.find((y) => y.id === id && y.bet === bet); assert.ok(x && x.n >= 3 && x.say); assert.ok(h.length <= 3); assert.ok(!JSON.stringify(h).includes("Xena"));
});
test("alerts: four moments a day at most, each once, never at night", async () => {
  const db = new DatabaseSync(":memory:"); db.exec(fs.readFileSync("people/schema.sql", "utf8")); const st = (q, a = []) => ({ bind: (...x) => st(q, x), first: async () => db.prepare(q).get(...a) ?? null, all: async () => ({ results: db.prepare(q).all(...a) }), run: async () => ({ meta: { changes: Number(db.prepare(q).run(...a).changes) } }), _: () => db.prepare(q).run(...a) });
  const day = "2026-12-20", was = "2026-12-19", six = [1, 2, 3, 4, 5, 6].map((n) => ({ id: `${n}`, bet: "home", say: `Side ${n} to win`, odds: 1.5 })), pick = (n, t) => ({ id: `${n}`, sport: "football", kickoff: `${day}T${t}+01:00`, home: `Side ${n}`, away: "Others", pick: `Side ${n} to win`, bet: "home", odds: 1.5 }), b = { day, picks: [pick(1, "15:00"), ...[2, 3, 4, 5, 6].map((n) => pick(n, "21:30"))], features: { six, fifty: null } };
  const res = (r) => ({ day: was, six: ["1", "2", "3"], picks: ["1", "2", "3"].map((id, i) => ({ id, result: r[i] })) }); let results = { days: [res(["won", "won", null])] }; assert.equal(ended(results, was), null); assert.equal(ended({ days: [res(["won", "lost", "void"])] }, was).title, "The Six: 1 of 2 landed");
  const env = { DB: { prepare: (q) => st(q), batch: async (l) => l.map((x) => x._()) }, SITE: { fetch: async (u) => new Response(JSON.stringify(/results/.test(u) ? results : b)) } }, out = () => db.prepare("SELECT say FROM outbox ORDER BY id").all().map((r) => JSON.parse(r.say).title); db.prepare("INSERT INTO subs (endpoint, p256dh, auth, prefs, made) VALUES ('e', '', '', 'six,news', 0)").run();
  const all = async (from, to) => { for (let t = Date.parse(`${from}+01:00`); t < Date.parse(`${to}+01:00`); t += 3e5) await daily(env, t); }; await all(`${day}T00:00`, `${day}T08:00`); assert.deepEqual(out(), []); await all(`${day}T08:00`, `${day}T12:00`); assert.deepEqual(out(), ["The Six is ready"]);
  results = { days: [res(["won", "won", "lost"])] }; await all(`${day}T12:00`, `${day}T13:00`); assert.equal(out().at(-1), "The Six: 2 of 3 landed"); await all(`${day}T13:00`, `${day}T18:00`); assert.deepEqual(out().slice(2), ["First of The Six at 15:00"]); await all(`${day}T18:00`, `${day}T23:55`); assert.deepEqual(out().slice(3), ["5 matches still to play tonight"]);
});

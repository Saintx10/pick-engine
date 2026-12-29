// The profile server, tried like a stranger would try it. Needs a local copy running: tests/people.sh
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import http from "node:http"; import crypto from "node:crypto"; import { DatabaseSync } from "node:sqlite"; import { daily, morning, news } from "../people/alerts.js";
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

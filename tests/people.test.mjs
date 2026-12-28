// The profile server, tried like a stranger would try it. Needs a local copy running: tests/people.sh
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs";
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

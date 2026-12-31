// Groups, tried like friends would use them and like a stranger would try to get in. Needs a local copy running: tests/people.sh
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs";
const B = process.env.NOD || "http://localhost:8799", board = JSON.parse(fs.readFileSync(process.env.BOARD || "public/board.json")), tag = Date.now().toString(36).slice(-5), key = "1".padStart(64, "0");
class P { constructor(n) { this.n = `${n}_${tag}`; } async ask(m, path, body) { const r = await fetch(`${B}/api/${path}`, { method: m, headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...(this.c ? { Cookie: this.c } : {}) }, body: body && JSON.stringify(body) }), s = r.headers.get("set-cookie"); if (s) this.c = s.split(";")[0]; return { s: r.status, ...(await r.json()) }; } get(p) { return this.ask("GET", p); } post(p, b = {}) { return this.ask("POST", p, b); } }
const [ann, bob, cat, dan, eve] = ["ann", "bob", "cat", "dan", "eve"].map((n) => new P(n)), open = board.picks.filter((p) => Date.parse(p.kickoff) > Date.now() && p.claims?.length); let g;

test("a group: only people who follow you are added, nobody else", async () => {
  for (const p of [ann, bob, cat, dan, eve]) { assert.equal((await p.post("join", { name: p.n, key })).s, 200); await p.get("chat/nod"); }
  await bob.post("follow", { name: ann.n, on: true }); await cat.post("follow", { name: ann.n, on: true }); await cat.post("set", { dm: false });
  assert.equal((await new P("x").post("group", { name: "No profile" })).s, 401); assert.equal((await ann.post("group", { name: " " })).s, 400);
  const r = await ann.post("group", { name: "  Saturday \u202e people <b>  ", people: [bob.n, cat.n, dan.n, "nobody"] }); assert.equal(r.s, 200); g = r.group; assert.equal(g.name, "Saturday people <b>"); assert.equal(g.own, true);
  assert.deepEqual(g.people.map((p) => p.name).sort(), [ann.n, bob.n].sort()); assert.equal(g.people[0].owner, true); assert.match(g.link, /^[0-9a-f]{16}$/);      // cat takes no messages, dan doesn't follow
  assert.equal((await bob.get("me")).me.unread, 2 - 1); assert.match((await bob.get("notes")).notes[0].title, /added you to Saturday/);
});
test("words, a slip and a booking code; what is new is counted", async () => {
  assert.equal((await ann.post("say", { id: g.id, text: "who's on tonight?" })).group.said.at(-1).text, "who's on tonight?"); assert.equal((await bob.get("me")).me.mail, 1);
  const c = (await bob.get("chats")).groups[0]; assert.equal(c.fresh, 1); assert.equal(c.people, 2); assert.equal(c.last.by, ann.n); assert.equal((await bob.get(`group/${g.id}`)).group.said.at(-1).mine, false); assert.equal((await bob.get("me")).me.mail, 0);
  const k = await bob.post("say", { id: g.id, code: "bc7-k2 f" }); assert.equal(k.group.said.at(-1).text, "Code BC7K2F"); for (const x of ["", "ab", "<b>hello", "x".repeat(13)]) assert.equal((await bob.post("say", { id: g.id, code: x })).s, 400, x);
  const s = (await ann.post("slips", { legs: open.slice(0, 2).map((p) => [p.id, p.claims[0].bet]) })).slip, m = (await ann.post("say", { id: g.id, sid: s.sid })).group.said.at(-1); assert.equal(m.slip, s.sid); assert.equal(m.legs, 2); assert.equal((await ann.post("say", { id: g.id, sid: "0000000000" })).s, 404);
  assert.equal((await ann.post("say", { id: g.id, text: "  " })).s, 400); assert.equal((await ann.post("say", { id: g.id, text: "x".repeat(501) })).s, 400);
});
test("a stranger can't read, write, change or guess", async () => {
  for (const [m, p, b] of [["GET", `group/${g.id}`], ["POST", "say", { id: g.id, text: "hi" }], ["POST", "bring", { id: g.id, people: [dan.n] }], ["POST", "manage", { id: g.id, end: true }], ["POST", "leave", { id: g.id }], ["POST", "quiet", { id: g.id, on: true }]]) assert.equal((await dan.ask(m, p, b)).s, 404, p);
  assert.equal((await dan.get("group/' OR 1=1")).s, 404); assert.equal((await dan.get("chats")).groups.length, 0); assert.equal((await bob.post("manage", { id: g.id, name: "Mine now" })).s, 403); assert.equal((await dan.get("invite/0000000000000000")).s, 404);
});
test("by the link: they see what is said from then on, never what was said before", async () => {
  const i = await new P("y").get(`invite/${g.link}`); assert.equal(i.group.name, g.name); assert.equal(i.group.people, 2); assert.equal(i.group.id, undefined); assert.equal((await dan.post("enter", { link: g.link })).id, g.id); await dan.post("enter", { link: g.link });
  const d = (await dan.get(`group/${g.id}`)).group; assert.equal(d.people.length, 3); assert.deepEqual(d.said.map((x) => x.kind), ["in"]); assert.equal((await dan.get(`invite/${g.link}`)).group.id, g.id); await cat.post("enter", { link: g.link }); assert.equal((await cat.get(`group/${g.id}`)).group.people.length, 4);
  const h = await (await fetch(`${B}/g/${g.link}`)).text(); assert.match(h, /og:title" content="You're invited to a group on Nod"/); assert.ok(!h.includes("Saturday"));
});
test("quiet, blocked, reported", async () => {
  await cat.post("quiet", { id: g.id, on: true }); await dan.post("say", { id: g.id, text: "send me money" }); assert.equal((await cat.get("me")).me.mail, 0); assert.equal((await cat.get("chats")).groups[0].fresh, 1);
  assert.equal((await bob.post("report", { name: dan.n, why: "Asking for money" })).s, 200); await bob.post("block", { name: dan.n, on: true }); const s = (await bob.get(`group/${g.id}`)).group; assert.ok(!s.said.some((x) => x.by === dan.n)); assert.ok(!s.people.some((p) => p.name === dan.n)); assert.ok((await ann.get(`group/${g.id}`)).group.said.some((x) => x.text === "send me money"));
});
test("taken back: your own, or anybody's if you run the group; a chat only for yourself", async () => {
  const last = async (p) => (await p.get(`group/${g.id}`)).group.said.at(-1); await cat.post("say", { id: g.id, text: "wrong group" }); const m = await last(cat); assert.equal((await dan.post("unsay", { id: g.id, msg: m.id })).s, 404); assert.equal((await eve.post("unsay", { id: g.id, msg: m.id })).s, 404); assert.ok(!(await cat.post("unsay", { id: g.id, msg: m.id })).group.said.some((x) => x.id === m.id)); assert.notEqual((await last(ann)).id, m.id);
  await dan.post("say", { id: g.id, text: "buy my tips" }); const n = await last(ann); assert.equal(n.text, "buy my tips"); assert.equal((await ann.post("unsay", { id: g.id, msg: n.id })).s, 200); assert.notEqual((await last(dan)).id, n.id); const sys = (await ann.get(`group/${g.id}`)).group.said.find((x) => x.kind); assert.equal((await ann.post("unsay", { id: g.id, msg: sys.id })).s, 404);
  await bob.post("write", { to: ann.n, text: "one" }); const w = (await bob.post("write", { to: ann.n, text: "two" })).said; assert.equal((await ann.post("unsay", { with: bob.n, msg: w[1].id })).s, 404); assert.deepEqual((await bob.post("unsay", { with: ann.n, msg: w[1].id })).said.map((x) => x.text), ["one"]); assert.equal((await ann.get(`chat/${bob.n}`)).said.length, 1);
  await bob.post("write", { to: ann.n, text: "three" }); assert.equal((await ann.get("me")).me.mail, 1); await ann.post("wipe", { name: bob.n }); assert.equal((await ann.get("me")).me.mail, 0); assert.equal((await ann.get("chats")).chats.filter((c) => c.with !== "nod").length, 0); assert.equal((await ann.get(`chat/${bob.n}`)).said.length, 0); assert.equal((await bob.get(`chat/${ann.n}`)).said.length, 2);
  await bob.post("write", { to: ann.n, text: "four" }); assert.deepEqual((await ann.get(`chat/${bob.n}`)).said.map((x) => x.text), ["four"]);
});
test("put out, and the old link is dead; leaving hands the group on; the last one out ends it", async () => {
  const r = await ann.post("manage", { id: g.id, out: dan.n }); assert.equal(r.s, 200); assert.notEqual(r.group.link, g.link); assert.equal((await dan.get(`group/${g.id}`)).s, 404); assert.equal((await dan.post("enter", { link: g.link })).s, 404);
  await dan.post("follow", { name: ann.n, on: true }); assert.equal((await ann.post("bring", { id: g.id, people: [dan.n] })).s, 400);                    // out once: only the link brings them back
  await eve.post("follow", { name: bob.n, on: true }); assert.equal((await bob.post("bring", { id: g.id, people: [eve.n] })).added, 1);
  assert.equal((await ann.post("manage", { id: g.id, name: "Sunday people" })).group.said.at(-1).kind, "name"); await ann.post("leave", { id: g.id }); const b = (await bob.get(`group/${g.id}`)).group; assert.equal(b.own, true); assert.equal(b.name, "Sunday people");
  assert.equal((await bob.post("delete", { key })).s, 200); const c = (await cat.get(`group/${g.id}`)).group; assert.equal(c.people.length, 2); assert.equal(c.own, true); assert.ok(!c.said.some((x) => x.by === bob.n));      // a deleted person takes their words along
  await cat.post("leave", { id: g.id }); await eve.post("leave", { id: g.id }); assert.equal((await eve.get("chats")).groups.length, 0); assert.equal((await eve.get(`invite/${r.group.link}`)).s, 404);
});

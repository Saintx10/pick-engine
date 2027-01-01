// NOD ITSELF, as somebody you can write to: a name of its own in everybody's messages. It says hello to every new profile; what people answer is read and
// answered by the owner, in the owner's app (desk/). Nobody can sign in as it: it has no password.
const now = () => Date.now(), one = (db, q, ...x) => db.prepare(q).bind(...x).first();
export const NOD = "nod";
export async function self(db) {
  const got = await one(db, "SELECT id FROM users WHERE key = 'nod'"); if (got) return got.id;
  await db.prepare("INSERT INTO users (name, key, salt, hash, made, hidden) VALUES ('nod', 'nod', '-', '-', ?, 1) ON CONFLICT DO NOTHING").bind(now()).run(); return (await one(db, "SELECT id FROM users WHERE key = 'nod'")).id;
}
export const HELLO = (name) => `Welcome to Nod, ${name}.\n\nNew picks land every midnight: The Six and One Fifty are on Today. Want your own slip? Say your odds under Build. Got a friend here? Climb together and watch every step land.\n\nStuck, or have an idea? Answer right here. A real person reads it.`;
export const greet = async (db, u) => { const id = await self(db); await db.prepare("INSERT INTO msgs (a, b, text, made, extra) SELECT ?1, ?2, ?3, ?4, ?5 WHERE NOT EXISTS (SELECT 1 FROM msgs WHERE a = ?1 AND b = ?2)").bind(id, u.id, HELLO(u.name), now(), JSON.stringify({ go: [["See today's picks", "#/today"], ["Make a slip", "#/tailor"]] })).run(); };
// some of them: gone quiet, new, never saved a slip, can't be reached by an alert
const D = 864e5; export const SOME = { all: () => "1", quiet: (t) => `coalesce((SELECT max(seen) FROM sessions s WHERE s.user = u.id), 0) < ${t - 3 * D}`, fresh: (t) => `u.made > ${t - 3 * D}`, slipless: () => "NOT EXISTS (SELECT 1 FROM slips s WHERE s.user = u.id)", silent: () => "NOT EXISTS (SELECT 1 FROM subs s WHERE s.user = u.id)" };
export const some = async (db) => (await db.prepare(`SELECT ${Object.entries(SOME).map(([k, f]) => `sum(${f(now())}) "${k}"`).join(", ")} FROM users u WHERE u.key != 'nod'`).first());
// the same words to all of them, or some, or only to those Nod has never written to
export const everyone = async (db, text, fresh = false, who = "all") => { const id = await self(db); return (await db.prepare(`INSERT INTO msgs (a, b, text, made) SELECT ?1, u.id, replace(?2, '{name}', u.name), ?3 FROM users u WHERE u.id != ?1 AND ${(SOME[who] || SOME.all)(now())}${fresh ? " AND NOT EXISTS (SELECT 1 FROM msgs m WHERE m.a = ?1 AND m.b = u.id)" : ""}`).bind(id, text, now()).run()).meta.changes; };                       // whoever has the chat open sees it at their next look
// every conversation Nod has, answered or not: those with something unread first, then the ones who wrote, then the rest
export async function mail(db) {
  const id = await self(db); return (await db.prepare(`SELECT u.name, x.made at, x.text last, x.a = ?1 mine, x.seen, (SELECT count(*) FROM msgs m WHERE m.a = u.id AND m.b = ?1 AND m.seen = 0) fresh, EXISTS (SELECT 1 FROM msgs m WHERE m.a = u.id AND m.b = ?1) wrote
    FROM (SELECT max(id) top, CASE WHEN a = ?1 THEN b ELSE a END who FROM msgs WHERE a = ?1 OR b = ?1 GROUP BY who) t JOIN msgs x ON x.id = t.top JOIN users u ON u.id = t.who ORDER BY fresh > 0 DESC, wrote DESC, x.id DESC LIMIT 300`).bind(id).all()).results;
}

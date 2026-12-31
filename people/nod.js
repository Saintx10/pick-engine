// NOD ITSELF, as somebody you can write to: a name of its own in everybody's messages. It says hello to every new profile; what people answer is read and
// answered by the owner, in the owner's app (desk/). Nobody can sign in as it: it has no password.
const now = () => Date.now(), one = (db, q, ...x) => db.prepare(q).bind(...x).first();
export const NOD = "nod";
export async function self(db) {
  const got = await one(db, "SELECT id FROM users WHERE key = 'nod'"); if (got) return got.id;
  await db.prepare("INSERT INTO users (name, key, salt, hash, made, hidden) VALUES ('nod', 'nod', '-', '-', ?, 1) ON CONFLICT DO NOTHING").bind(now()).run(); return (await one(db, "SELECT id FROM users WHERE key = 'nod'")).id;
}
export const HELLO = (name) => `Welcome to Nod, ${name}.\n\nNew picks land every midnight: The Six and One Fifty are on Today. Want your own slip? Say your odds under Build. Got a friend here? Climb together and watch every step land.\n\nStuck, or have an idea? Answer right here. A real person reads it.`;
export const greet = async (db, u) => { const id = await self(db); await db.prepare("INSERT INTO msgs (a, b, text, made) SELECT ?1, ?2, ?3, ?4 WHERE NOT EXISTS (SELECT 1 FROM msgs WHERE a = ?1 AND b = ?2)").bind(id, u.id, HELLO(u.name), now()).run(); };
// the same words to everybody with a profile, or only to those Nod has never written to
export const everyone = async (db, text, fresh = false) => { const id = await self(db); return (await db.prepare(`INSERT INTO msgs (a, b, text, made) SELECT ?1, u.id, replace(?2, '{name}', u.name), ?3 FROM users u WHERE u.id != ?1${fresh ? " AND NOT EXISTS (SELECT 1 FROM msgs m WHERE m.a = ?1 AND m.b = u.id)" : ""}`).bind(id, text, now()).run()).meta.changes; };
// who has written to Nod, the newest first; `fresh`: not read yet
export async function mail(db) { const id = await self(db); return (await db.prepare("SELECT u.name, max(m.made) at, sum(m.seen = 0 AND m.b = ?1) fresh, (SELECT text FROM msgs z WHERE (z.a = u.id AND z.b = ?1) OR (z.a = ?1 AND z.b = u.id) ORDER BY z.id DESC LIMIT 1) last, (SELECT z.a = ?1 FROM msgs z WHERE (z.a = u.id AND z.b = ?1) OR (z.a = ?1 AND z.b = u.id) ORDER BY z.id DESC LIMIT 1) mine FROM msgs m JOIN users u ON u.id = m.a WHERE m.b = ?1 GROUP BY u.id ORDER BY fresh > 0 DESC, at DESC LIMIT 100").bind(id).all()).results; }

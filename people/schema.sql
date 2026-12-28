-- People: who has a profile, what they saved, who follows whom, what was sent. Kept in Cloudflare D1, database "nod".
-- No email, no phone number. The password never leaves the phone: what arrives is already scrambled, and is scrambled again here.
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, key TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, hash TEXT NOT NULL, code TEXT, made INTEGER NOT NULL, hidden INTEGER NOT NULL DEFAULT 0, state TEXT);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user INTEGER NOT NULL, seen INTEGER NOT NULL) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user);
CREATE TABLE IF NOT EXISTS slips (id TEXT PRIMARY KEY, user INTEGER, day TEXT NOT NULL, made INTEGER NOT NULL, odds REAL NOT NULL, legs TEXT NOT NULL, bets TEXT NOT NULL, proved INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'open') WITHOUT ROWID;
CREATE UNIQUE INDEX IF NOT EXISTS slips_once ON slips (user, day, bets);
CREATE INDEX IF NOT EXISTS slips_user ON slips (user, made);
CREATE TABLE IF NOT EXISTS follows (a INTEGER NOT NULL, b INTEGER NOT NULL, made INTEGER NOT NULL, PRIMARY KEY (a, b)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS follows_b ON follows (b);
CREATE TABLE IF NOT EXISTS sent (id INTEGER PRIMARY KEY, slip TEXT NOT NULL, a INTEGER NOT NULL, b INTEGER NOT NULL, made INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0, UNIQUE (slip, a, b));
CREATE INDEX IF NOT EXISTS sent_b ON sent (b, made);
CREATE TABLE IF NOT EXISTS blocks (a INTEGER NOT NULL, b INTEGER NOT NULL, PRIMARY KEY (a, b)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS tries (k TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS tries_k ON tries (k, at);

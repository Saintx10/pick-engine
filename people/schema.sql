-- People: who has a profile, what they saved, who follows whom, what was sent. Kept in Cloudflare D1, database "nod".
-- No email, no phone number. The password never leaves the phone: what arrives is already scrambled, and is scrambled again here.
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, key TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, hash TEXT NOT NULL, code TEXT, made INTEGER NOT NULL, hidden INTEGER NOT NULL DEFAULT 0, state TEXT, dm INTEGER NOT NULL DEFAULT 1, shy INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user INTEGER NOT NULL, seen INTEGER NOT NULL) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user);
CREATE TABLE IF NOT EXISTS slips (id TEXT PRIMARY KEY, user INTEGER, day TEXT NOT NULL, made INTEGER NOT NULL, odds REAL NOT NULL, legs TEXT NOT NULL, bets TEXT NOT NULL, proved INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'open', fair REAL NOT NULL DEFAULT 0, gone INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
CREATE UNIQUE INDEX IF NOT EXISTS slips_once ON slips (user, day, bets);
CREATE INDEX IF NOT EXISTS slips_user ON slips (user, made);
CREATE TABLE IF NOT EXISTS follows (a INTEGER NOT NULL, b INTEGER NOT NULL, made INTEGER NOT NULL, PRIMARY KEY (a, b)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS follows_b ON follows (b);
CREATE TABLE IF NOT EXISTS sent (id INTEGER PRIMARY KEY, slip TEXT NOT NULL, a INTEGER NOT NULL, b INTEGER NOT NULL, made INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0, UNIQUE (slip, a, b));
CREATE INDEX IF NOT EXISTS sent_b ON sent (b, made);
CREATE TABLE IF NOT EXISTS blocks (a INTEGER NOT NULL, b INTEGER NOT NULL, PRIMARY KEY (a, b)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS tries (k TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS tries_k ON tries (k, at);
-- A nod: "I like this slip". Messages between two people (people/folk.js). And what somebody reported to the owner.
CREATE TABLE IF NOT EXISTS nods (slip TEXT NOT NULL, user INTEGER NOT NULL, made INTEGER NOT NULL, PRIMARY KEY (slip, user)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS msgs (id INTEGER PRIMARY KEY, a INTEGER NOT NULL, b INTEGER NOT NULL, text TEXT NOT NULL, slip TEXT, made INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0, re INTEGER, extra TEXT, media TEXT, edited INTEGER, till INTEGER);
CREATE INDEX IF NOT EXISTS msgs_ab ON msgs (a, b, id);
CREATE INDEX IF NOT EXISTS msgs_b ON msgs (b, seen);
CREATE TABLE IF NOT EXISTS reports (a INTEGER NOT NULL, b INTEGER NOT NULL, why TEXT NOT NULL, said TEXT NOT NULL, made INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (a, b)) WITHOUT ROWID;
-- Alerts. A phone that wants them, what it wants, which slips it follows without a profile, what is waiting to go out, and what was said.
CREATE TABLE IF NOT EXISTS subs (id INTEGER PRIMARY KEY, endpoint TEXT NOT NULL UNIQUE, p256dh TEXT NOT NULL, auth TEXT NOT NULL, user INTEGER, prefs TEXT NOT NULL, made INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS subs_user ON subs (user);
CREATE TABLE IF NOT EXISTS watch (slip TEXT NOT NULL, sub INTEGER NOT NULL, label TEXT NOT NULL DEFAULT '', PRIMARY KEY (slip, sub)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY, sub INTEGER NOT NULL, say TEXT NOT NULL, made INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, user INTEGER NOT NULL, ref TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, url TEXT NOT NULL, made INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS notes_user ON notes (user, made);
CREATE TABLE IF NOT EXISTS marks (k TEXT PRIMARY KEY, v TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS slips_open ON slips (state, made);
-- The owner's side (people/desk.js, desk/). Counts per day, with no names and no phones in them; what went wrong on somebody's phone; the owner's own sign-ins.
CREATE TABLE IF NOT EXISTS counts (day TEXT NOT NULL, what TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (day, what)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS problems (k TEXT PRIMARY KEY, said TEXT NOT NULL, place TEXT NOT NULL, phone TEXT NOT NULL, n INTEGER NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL, mark TEXT, state TEXT) WITHOUT ROWID;
-- The helpers (people/helpers.js): what each of them did, one line a day for the same thing. On a problem, `mark` is the release it came from, `state` how far the repair is.
CREATE TABLE IF NOT EXISTS chores (day TEXT NOT NULL, who TEXT NOT NULL, what TEXT NOT NULL, how TEXT NOT NULL, n INTEGER NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (day, who, what)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS chores_at ON chores (at);
-- What the owner and the helpers said to each other in the owner's app (people/talk.js). offers: the buttons under an answer
CREATE TABLE IF NOT EXISTS words (id INTEGER PRIMARY KEY, who TEXT NOT NULL, mine INTEGER NOT NULL, text TEXT NOT NULL, offers TEXT, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS words_who ON words (who, id);
CREATE TABLE IF NOT EXISTS desk (token TEXT PRIMARY KEY, phone TEXT NOT NULL, made INTEGER NOT NULL, seen INTEGER NOT NULL) WITHOUT ROWID;
-- Groups (people/group.js): the room, who sits in it (gone: they left, and can only come back by the link), what was said. `kind` marks what the app itself says: made, in, out, name.
CREATE TABLE IF NOT EXISTS rooms (id TEXT PRIMARY KEY, name TEXT NOT NULL, owner INTEGER, link TEXT NOT NULL UNIQUE, made INTEGER NOT NULL, pic TEXT, picat INTEGER, about TEXT, hush INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS seats (room TEXT NOT NULL, user INTEGER NOT NULL, made INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0, told INTEGER NOT NULL DEFAULT 0, toldat INTEGER NOT NULL DEFAULT 0, quiet INTEGER NOT NULL DEFAULT 0, gone INTEGER NOT NULL DEFAULT 0, boss INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (room, user)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS seats_user ON seats (user);
CREATE TABLE IF NOT EXISTS lines (id INTEGER PRIMARY KEY, room TEXT NOT NULL, a INTEGER NOT NULL, text TEXT NOT NULL, slip TEXT, kind TEXT NOT NULL DEFAULT '', made INTEGER NOT NULL, re INTEGER, extra TEXT, media TEXT, edited INTEGER, till INTEGER);
CREATE INDEX IF NOT EXISTS lines_room ON lines (room, id);
-- A chat somebody deleted for themselves: nothing up to this message is shown to them again. The other person keeps theirs.
CREATE TABLE IF NOT EXISTS wipes (user INTEGER NOT NULL, other INTEGER NOT NULL, upto INTEGER NOT NULL, PRIMARY KEY (user, other)) WITHOUT ROWID;
-- `re` on a message or a line: the one it answers. What people feel about one (k: m for a message, l for a line in a group).
CREATE TABLE IF NOT EXISTS feels (k TEXT NOT NULL, msg INTEGER NOT NULL, user INTEGER NOT NULL, e TEXT NOT NULL, PRIMARY KEY (k, msg, user)) WITHOUT ROWID;
-- A picture instead of the dots: small, made on the phone. And the names people had before: for sixty days nobody else can take one, and it still leads to them.
CREATE TABLE IF NOT EXISTS pics (user INTEGER PRIMARY KEY, data TEXT NOT NULL, made INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS olds (key TEXT PRIMARY KEY, user INTEGER NOT NULL, made INTEGER NOT NULL) WITHOUT ROWID;
-- Climbs people are on together (people/climbs.js): the climb as it stands, and who is on it. asked, in, no, out; `shut`: 1 they have finished looking at it, 2 they deleted it from their own list.
CREATE TABLE IF NOT EXISTS climbs (id TEXT PRIMARY KEY, lead INTEGER NOT NULL, link TEXT NOT NULL UNIQUE, data TEXT NOT NULL, made INTEGER NOT NULL, changed INTEGER NOT NULL) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS climbs_changed ON climbs (changed);
CREATE TABLE IF NOT EXISTS mates (climb TEXT NOT NULL, user INTEGER NOT NULL, state TEXT NOT NULL, made INTEGER NOT NULL, shut INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (climb, user)) WITHOUT ROWID;
-- Who has played which step (`n`: its place in the climb, from 0), and when they said so.
CREATE TABLE IF NOT EXISTS plays (climb TEXT NOT NULL, n INTEGER NOT NULL, user INTEGER NOT NULL, made INTEGER NOT NULL, PRIMARY KEY (climb, n, user)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS mates_user ON mates (user);
-- Call the score (people/calls.js): the day's five matches with Nod's own score and how they ended; what people said, and the points it brought.
CREATE TABLE IF NOT EXISTS fives (day TEXT PRIMARY KEY, games TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS calls (user INTEGER NOT NULL, day TEXT NOT NULL, game TEXT NOT NULL, h INTEGER NOT NULL, a INTEGER NOT NULL, made INTEGER NOT NULL, pts INTEGER, PRIMARY KEY (user, day, game)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS calls_day ON calls (day, game);
-- What Nod told phones, how many it went to and how many tapped it: which words bring people back.
CREATE TABLE IF NOT EXISTS told (id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, kind TEXT NOT NULL, at INTEGER NOT NULL, phones INTEGER NOT NULL DEFAULT 0, taps INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS told_at ON told (at);
-- CHATS (people/chat.js). On a message or a line: `extra` is what it is beside words (a poll, a sticker, buttons, passed on), `media` a voice note or a photo, `till` when it fades.
-- media: kept as text, ninety days at most. ways: how one person keeps one chat (u and the other's id, g and the group's; * is every chat): pinned, muted until, put away, marked, a private name, its look.
CREATE TABLE IF NOT EXISTS media (id TEXT PRIMARY KEY, user INTEGER NOT NULL, kind TEXT NOT NULL, type TEXT NOT NULL, secs REAL, wave TEXT, w INTEGER, h INTEGER, size INTEGER NOT NULL, data TEXT, made INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS media_made ON media (made);
CREATE INDEX IF NOT EXISTS msgs_media ON msgs (media) WHERE media IS NOT NULL;
CREATE INDEX IF NOT EXISTS lines_media ON lines (media) WHERE media IS NOT NULL;
CREATE TABLE IF NOT EXISTS ways (user INTEGER NOT NULL, chat TEXT NOT NULL, pin INTEGER NOT NULL DEFAULT 0, mute INTEGER NOT NULL DEFAULT 0, arch INTEGER NOT NULL DEFAULT 0, mark INTEGER NOT NULL DEFAULT 0, nick TEXT, look TEXT, PRIMARY KEY (user, chat)) WITHOUT ROWID;
-- here: when somebody was last seen, and where they are typing. stirs: a number that moves whenever anything in a conversation changes, so that a phone only asks for it then.
CREATE TABLE IF NOT EXISTS here (user INTEGER PRIMARY KEY, at INTEGER NOT NULL, typing TEXT, tat INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS stirs (chat TEXT PRIMARY KEY, v INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS votes (k TEXT NOT NULL, msg INTEGER NOT NULL, user INTEGER NOT NULL, o INTEGER NOT NULL, PRIMARY KEY (k, msg, user)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS stars (user INTEGER NOT NULL, k TEXT NOT NULL, msg INTEGER NOT NULL, made INTEGER NOT NULL, PRIMARY KEY (user, k, msg)) WITHOUT ROWID;
-- holds: the message pinned to the top of a conversation. fades: how long messages last in it. moves: a profile on its way from the browser into the app, ten minutes at most.
CREATE TABLE IF NOT EXISTS holds (chat TEXT PRIMARY KEY, msg INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS fades (chat TEXT PRIMARY KEY, ms INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS moves (token TEXT PRIMARY KEY, user INTEGER, data TEXT NOT NULL, made INTEGER NOT NULL) WITHOUT ROWID;
-- looked for at every knock: without these the whole table is read each time
CREATE INDEX IF NOT EXISTS msgs_till ON msgs (till) WHERE till IS NOT NULL;
CREATE INDEX IF NOT EXISTS msgs_made ON msgs (made);
CREATE INDEX IF NOT EXISTS tries_at ON tries (at);

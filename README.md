# Nod

Live at https://nodpicks.pages.dev (Cloudflare Pages: `public/`, with `functions/` handing over the day's data).

The app (`public/`) and the brain behind it (`brain/`). The brain picks; the app only shows and arranges what the brain said.

Football: one pick for every match in the top 11 leagues, MLS, Argentina, Brazil, Mexico, the European cups and the national teams.
And, thought about the same way: basketball (NBA), hockey (NHL), American football (NFL, college), tennis (ATP) and rugby (URC, Premiership, Top 14, Super Rugby, the cups, Six Nations and tests). Men's competitions only, in every sport.
Free data only. It runs by itself. It argues its way to a pick; it does not hand out percentages.

| Step | File | What it does |
|---|---|---|
| Collect | `brain/collect.py` | every free match we can reach since 2005, in one table that grows nightly |
| People and minutes | `brain/people.py` | line-ups, benches, who is missing, referees, and the minute of goals, cards and corners, since 2018 (`store/people/`) |
| Know the markets | `brain/markets.py` | every market on SportyBet and Football.com, its rule, and what makes it win (`store/markets.json`) |
| Know the clubs | `brain/clubs.py`, `brain/portrait.py` | managers and every change, founding, ground, official champions, neighbours, the table; and a portrait of each club in words (`store/clubs/portraits.json`) |
| Understand | `brain/mind.py` | four minds; each keeps a memory of every club in two parts, its lasting character and its current form |
| Decide | `brain/choose.py` | makes claims, tries to break them, and keeps the one at 1.30 or more that is hardest to break and is really about this match |
| Learn | `brain/study.py`, `brain/learn.py` | every night, once a sport's day has been played, its minds study all of history again with that day in it, before the next picks; new minds take over only if they read recent matches no worse. `exam` tests them on matches they have never seen |
| The features | `brain/features.py` | The Six and One Fifty, chosen once a day, football first; other sports only fill what football can't |
| The night | `brain/run.py` | collect, grade, think, explain, publish `public/board.json` for the app |
| The other sports | `brain/games.py`, `brain/sense.py`, `brain/tonight.py` | collect, understand and pick basketball, hockey, American football, tennis and rugby (below) |
| Every market | `brain/every.py` | the score of each match, always one in which its pick lands, and the brain's answer in every other market that agrees with that score. Kept apart from the picks, because only a pick has passed an exam (`public/more/<day>.json`, a month of them; one match at a time is handed over by `functions/more/`) |
| The players | `brain/players.py` | points, shots, yards, goals: what each player is about to do, learned from every game of his since 2023 (`store/players/`), and what the sites sell on him |
| The final look | `brain/run.py --late` | through the day: marks finished matches, reads the prices again, and when the line-ups are out asks if the pick still stands |

## How it thinks
1. It pictures the match: goals in each half, corners, bookings, shots, fouls. From that picture it can judge every claim it knows how to make.
2. Four minds that studied apart must all believe a claim, with their own eyes and again after hearing the bookmakers.
3. Each mind then calls up the past matches that felt most like this one, as a jury. Every jury must confirm that is how they mostly went.
4. Of the claims still standing and on sale at 1.30 or more, the pick is the one hardest to break that also says something about this match, not just about football.
5. It says why, what speaks against it, and what would change its mind. Where no claim survives, it calls the match open.

## The other sports
The same way of thinking, a brain for each. `games.py` keeps every game since 2001 (tennis: 2009) with the score of every period and the
prices of the day; `sense.py` gives every team or player a character and a form, pictures the score of the whole game and of its first
parts, and argues: four minds, twice each, then the jury of the 64 most similar games; `tonight.py` finds the games, reads the prices,
picks and marks. All their markets on the site are in `store/games/<sport>_markets.json`; `worked_out` says which it can judge.
A leaning of its own over a whole year is taken out before it speaks (`heal`). What it measures against moves with the times: how much is scored these days, and how far scores swing. A sport's subjects speak only
once they have passed the exam (`store/games/<sport>_exam.json`). A day runs until eight the next morning: that is when America plays.
To add a sport: its leagues in `games.py`, its picture and claims in `sense.py`, its name and icon in `public/js/ui.js` and `icons.js`.

    python -m brain.games base <sport>      its whole past
    python -m brain.sense exam <sport>      then its exam
    python -m brain.sense full <sport>      then everything, for real

## Rules it keeps
- Nobody tells it what matters. No ratings, no formula for form or home advantage, no favourite bet type. The one rule from outside: no pick is on sale below 1.30.
- Nothing shown carries a percentage: not the pick, not the reasons, not the record (so many landed, so many missed).
- It never sees a match's result, or anything later, before it speaks (`tests/test_brain.py::test_no_peeking`).
- It may only pick from subjects it has proved itself on in the exam, and only bets the site offers for that match.
- A pick is never changed once made. The final look is written beside it. Every pick is graded.

## The app
Plain files in `public/`, nothing to build. Installs on a phone and opens from the phone, not from the internet: `public/sw.js` keeps the whole app there (every release fetched whole, in the background), and the last card known is on screen while the newest one is on its way.

| Feature | What it is |
|---|---|
| Full Card | every match today and tonight, each with its pick, one sport at a time or all together |
| The Six | the six football picks hardest to argue against; other sports only when there isn't enough football; when there are fewer it says so |
| One Fifty | one pick a day at 1.50 to 1.65, or two together when no single one will do |
| History | the slips you saved, and every pick ever made |
| A match | the score Nod sees, why in sentences (`public/js/story.js`), the two sides next to each other, the players, every market; and one tap to ask a friend about it (`public/js/match.js`) |
| You against Nod | five scores to call every day, football first. Nod's own is shown after yours; points and a table from Monday to Sunday (`public/js/calls.js`, `people/calls.js`) |
| New year | on 1 and 2 January the dots write the old year, go up as fireworks and land as the new one, once a day (`public/js/newyear.js`). It comes back every year by itself |
| A word | 249 lines to live by, dealt to the end before any comes back (`public/js/words.js`) |
| Live | while football is on, the brain reads the commentary of every match once a minute (shots, where from, corners, red cards) and says so when it sees more than the score and the price do. The reader is a small formula in `store/live/reader.json`, tried on matches it had never seen. `brain/live.py` runs on GitHub for as long as matches last (`live.yml`), gives its news away on the branch `live`, and the alarm carries it into the app and to the phones (`people/live.js`, `public/js/watch.js`) |
| Boom | any odds, from the prices closest to fair. A bookmaker's cut is small on some questions and a quarter of the price on others, and every match on a slip pays it again. The brain reads every question of every match, works out what each answer should pay, and keeps the best paid ones it agrees with itself; the phone puts together the way to the odds asked for that gives the least away. Five of its own a day, with their own record (`brain/boom.py`, `store/boom`, `public/js/boom.js`) |
| Tailor | say the odds you want, and one sport or a mix of them all (Climb asks too), and the surest slip that comes to it is cut from what the brain stands behind, on the phone. If you want a say in it: exactly so many matches, about these odds from each one, or both ("10 x 1.30" can be typed), the only way a match under 1.30 gets on (`public/js/tailor.js`) |
| Climb | a plan for a stake: so much, at such odds, for so many steps. It makes each step's slip, follows it, and works the next one out from what really came back (`public/js/climb.js`) |
| Climb together | any number of people on one climb, also one that is already on its way: they are asked, say yes or no (or come in by a link), see every step. Whoever started it picks each one; everybody gets it with an alert, taps "I've played it", and all see who has and who hasn't yet (`public/js/rope.js`; the server's side is `people/climbs.js`; the sums both use are `public/js/ladder.js`) |
| People | everybody's slips, who picks best, following, nods, ratings out of 10 (`public/js/people.js`; the server's side is `people/folk.js`) |
| Chats | the list (find, pin, mute, put away, drafts) and a conversation: words, voice notes, photos, stickers, polls, slips, codes; answer, react, change, pass on, save, pin, fade; who is here and typing (`public/js/chat.js`, `voice.js`, `stickers.js`; the server's side is `people/chat.js`). How a chat looks is each person's own (`chatlook.js`). Voice notes and photos live in `media`, ninety days or until there is no more room |
| Groups | friends in one conversation, sharing slips and booking codes. Only people who follow you can be added; anyone else comes in by the link. A picture, a few words on what it is, helpers, and a switch for who may write (`public/js/group.js`; the server's side is `people/group.js`) |
| Sound | very quiet music that changes by itself (4,096 pieces, each written on the phone from its own number: `public/js/tunes.js`) and small sounds under the finger, made on the phone from sums, off with one button (`public/js/sound.js`) |
| You | a profile (optional): your rating, what happened while you were away, alerts; light or dark, six themes; your picture (made small on the phone, kept in `pics`) and your name (once a week; the old one stays yours for sixty days, in `olds`); the tour of the real app (`public/js/me.js`, `look.js`, `guide.js`) |
| What just happened | while Nod is open, a message or a result drops from the top and can be answered there (`public/js/island.js`) |

Colour means one thing: how a pick stands. Green is landed or landing, red is missed or not landing, grey is void. While a match is on, the phone
reads the score from ESPN's free pages every half minute (tennis: every few minutes, its page is heavy) and `public/js/live.js` judges every kind of bet; the brain's own marking has the last
word. Every screen is one page with one scroll.
People: the server is `functions/api/[[path]].js` on Cloudflare Pages, the data is in the D1 database `nod` (`people/schema.sql`). A profile is a name and a
password, nothing else; the password is stretched on the phone and never sent. Slips are built from Nod's own card, so nobody can make up a price, and only
those made before kick-off are shown or counted. Colours are tokens at the top of `public/app.css`: a theme may tint anything but yellow (still going), green (landed), red (missed) and grey (void).
Icons are Phosphor's and the rolling number is NumberFlow (both MIT). Badges belong to their clubs and are shown straight from ESPN's pages, never kept here. To add a feature: one entry in the list at the bottom of `public/js/screens.js`.
The Android app (`android/`, built as `public/nod.apk`) shows the site on the whole screen without a browser, and does what only an app can: alerts that
are Nod's own (Google's service on the phone hands them straight to it, closed with a key only that phone has; `Alerts.java`, `Box.java`), answered without
opening it, the microphone, pictures, the back button. `public/js/phone.js` is the page's side of it. Until version 4 it was the browser in a frame (package
`app.nod.picks`); `public/js/move.js` brings a profile over from there. It must be signed with the same key every time; the key is not in here. The site vouches for
both in `public/.well-known/assetlinks.json`. `.github/workflows/app.yml` tries a build on a phone that isn't there.
Whatever belongs to a day (One Fifty, The Six, the matches, You against Nod) stays until its own matches are over; only then the next day's takes its place (`before` in board.json).
Nod also writes by itself when somebody joins (`greet`) and every time a slip of theirs lands (`cheer`), both in `people/nod.js`. What people answer is read in the owner's app.

## The helpers

Five of them look after Nod when nobody is there (`people/helpers.js`, let in every ten minutes by the alarm on Cloudflare):

| | does |
|---|---|
| Keeper | starts again whatever is late: the card, prices, results, the night's study |
| Postman | what Nod writes by itself, messages that wait for their hour (the mark `later`), alerts that got stuck |
| Doctor | faults on people's phones: clears the cured, hands the rest to Mender |
| Mender | writes a small repair with a free mind on Cloudflare; `mend.yml` tries it on a copy with every test; the owner says yes or no in the owner's app. `tests/mend.py` is what a repair may never touch |
| Guard | `guard.yml` opens the real site after every release (`tests/live.py`). Broken twice: the code goes back to the tag `good` |
| Steward | once a day: how long the robot's key lasts, room for data, runs that failed, how many phones the free plans still carry |
| Coach | `study.yml` on Wednesdays: every sport sits its exam again on all games since, and may only pick from what it keeps its word on. The outcome is `public/exams.json` |
| Chief, Writer | only talk |

The owner talks to them in his app (`people/talk.js`): each has a handbook, sees the facts of its work fresh at every question, and answers from those alone. What a helper would like done is a button;
nothing happens without his tap, and a repair never goes live without his yes. What he tells them to remember is the mark `house`. To try a changed handbook on the real facts: put `[["coach", "a question"]]` in the
mark `lesson`; two minutes later the answers are in the table `words`, under `try-coach`.

Everything they do is one line in the owner's app, under Helpers, where each can be told to rest.

Every morning from eight Nod writes to everybody what is up (`letter` in `people/alerts.js`). The server looks at everything that waits every two minutes.
Prices come from Football.com's public pages, which carry the same prices as SportyBet; each is matched by the exact market, line and side.

## Who is missing
Every league: worked out from the line-ups themselves. A regular who has dropped out of the squad is probably still out, and the longer
he has been gone the surer that is (the brain measures this itself). Someone sent off last time is out. Premier League: the league's own
injury list as well. Before kickoff: the real line-ups. (Tried and thrown out: betting sites keep offering injured players, so they tell us nothing.)

## Knowing the clubs
How they play (possession, long balls, crosses, tackles, shots, corners, fouls), how they fare (home, away, against the strong and the weak,
after scoring first or going behind), who manages them and since when, titles, neighbours, key men, who is missing, what is at stake.
Twenty-nine ways of teaching it this were tried side by side. Raw style numbers from every match made its judgement worse; a settled
portrait of each club, weighed fresh before each match, made it better, most of all on shots, corners, bookings and goals.
Sources: ESPN match pages, Wikipedia season pages (read slowly, one at a time), Wikidata, football-data.co.uk.

## Booking codes (`brain/codes.py`, `people/codes.js`)
"Get the SportyBet code" puts a whole slip on SportyBet's own page. The brain writes down what each match and answer is called there (`public/codes.json`, `store/outcomes.json`); when somebody taps, the app's server asks SportyBet
for the code, the way their "Book bet" button does. No account, no money, nothing about who asked. If SportyBet closes that door, the button says so and everything else goes on.

## Knowing a stranger (`brain/tour.py`)
Tennis is full of players seen once or twice. Each now comes with his world ranking and points of that week, age, height, hand, and a strength of his own, everywhere and on each ground. Sat side by side on the same 8,971 men's
matches since July 2024: the winner named right 5,789 times before, 5,883 after; picks 6,267 landed and 2,704 missed before, 6,309 and 2,662 after. Tried for the other sports and left out, because the prices they hear already tell it:
players missing in basketball, the goalkeeper and missing skaters in hockey, a change of quarterback, a rating of each side, earlier meetings. Rugby has neither old prices nor line-ups for free. Nod keeps the tennis and
rugby prices it sees (`*_odds_new.csv`) and listens to them by itself after 1,500 matches (`DEAF` in `brain/sense.py`). A new tournament's ground is judged by its season until its number is written in `brain/tour.py`.

## The exam (`store/exam.json`)
Studied up to 30 June 2024, then faced every league match to 23 December 2026: 9,439 picks at 1.30 or more landed, 4,146 missed. The Six: 2,601 landed, 1,060 missed.
The One Fifty: 460 landed, 271 missed. Prices in the exam are worked out, because nobody keeps the old ones for most of these markets.
Good judgement is not proof of a profit: past prices have not shown one.

## What wakes it
Nod itself can be written to: `people/nod.js` greets every new profile from the name `nod`; what people answer is read, and answered, in the owner's app. What goes out to phones, and how many tapped it, is in `told`.

Alerts: `people/alerts.js` decides what to say and to whom (what happens to you; up to nine moments a day for everybody, never two within fifty minutes; and one word a day for you alone, such as a step that waits; never between ten at night and eight), `people/push.js` seals and sends it, `public/js/alerts.js` is the switches on the phone. Every five minutes
the alarm knocks on `/api/tick`, which reads new results and sends what is waiting.

Your own slip is `public/js/build.js`: tap a price anywhere. The worlds (themes) are at the top of `public/app.css`, their globes in `public/js/orb.js`. The stars behind every page are `#sky`. A match is drawn by `ring` (both badges, lit when the pick lands) and `pair` (the teams and the score) in `public/js/ui.js`; The Six sit on `path` in `public/js/screens.js`.

A bet is always said so that it stands alone: `told` in `public/js/names.js` adds the half and what is counted ("Derby County (+0.5) in the first half"). `ht` is the score at half-time, shown beside picks on a half.

What goes out to phones is squeezed by `build.mjs` (Cloudflare runs it before each release); `public/board.json` carries only what the app shows. This project is public, so its robot is free; were it private, GitHub would allow
2,000 minutes a month; `brain/clock.py` counts them and the owner's app shows them.

The owner's app is `desk/`, a Cloudflare Pages project of its own on its own address, with one password and no way in from Nod. `people/desk.js` is what it knows:
counts per day (never who), whether everything is running, and what may be done. Nod tells it things through `public/js/pulse.js`.

Cloudflare (`alarm/index.js`, `wrangler.jsonc`) starts the night run at 00:10 and 07:45 Lagos and the final looks on time. GitHub's own
timers are only a backup: they can be hours late. `app/build.sh` must stay: Cloudflare runs it before every deploy.

## If you are new here
Nod runs by itself and its first maker may be gone. Everything needed is in this project; nothing depends on a person or a paid service.
- **Where it lives.** GitHub Actions runs the brain. Cloudflare has the worker `the-machine` (the alarm and the helpers), the Pages projects `nodpicks` (the app) and `nod-desk` (the owner's app), and the database `nod`. Both accounts are the owner's. A push to `main` releases everything.
- **Secrets.** One: `GH_TOKEN` on `the-machine`, a GitHub token that may start this project's Actions. When it ends no new picks are made; Steward warns a month ahead and knows the steps. The Android signing key is with the owner, never here.
- **Before changing anything** run the tests below. After a push, Guard opens the real site and goes back a version if it is broken.
- **Tell people.** The owner's rule: every improvement people can see is announced. Give `people/news.js` the next id and plain words, in the same push; Postman sends it once, by day.
- **People's things** are in the database only. `people/schema.sql` may be run again at any time: it only adds.
- **The owner can't get in.** "Forgot password" at the door sends a link to phones that have the desk's alerts on. None left? Make 64 random letters a-f0-9, put `{"h":"<their sha-256>","until":<milliseconds, soon>}` in the mark `claim`, and give him `https://nod-desk.pages.dev/#claim=<the 64 letters>`.
- **What can break from outside.** Football.com (prices, `brain/markets.py`), ESPN (fixtures, results, line-ups) or football-data.co.uk changing their pages; the free minds the helpers think with being replaced (`MINDS` in `people/helpers.js`).
- **Growing.** The first limit is Cloudflare's free 5 million database rows read a day, somewhere past a hundred busy phones. Workers Paid lifts it.

## Run
    pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r brain/requirements.txt
    python -m brain.run               # today
    python -m brain.people 2018       # any match pages we don't hold yet
    python -m brain.markets           # read every market again
    python -m brain.learn exam        # the exam again
    python -m pytest -q               # the brain
    node --test tests/tailor.test.mjs # Tailor, and the live colours
    python tests/walk.py              # opens the app and walks through every screen
    tests/people.sh                   # a local copy with its own empty database, on port 8799; then, beside it:
    node --test tests/people.test.mjs # the profile server, tried like a stranger would
    node --test tests/groups.test.mjs # groups; and python tests/groups.py for the screens
    node --test tests/climbs.test.mjs # climbing together; and python tests/climbs.py for the screens
    python tests/sound.py             # the music: how loud, how quick to make, off when told
    python tests/friends.py           # two mates and a stranger, on real screens
    python tests/alerts.py            # the alert switches, and an alert arriving
    node --test tests/desk.test.mjs   # the owner's app: breaking in, then using it
    node --test tests/helpers.test.mjs tests/talk.test.mjs   # the helpers, and talking to them
    node --test tests/codes.test.mjs; tests/step.py            # booking codes, a climb's step made by hand, a climb in a group
    node --test tests/calls.test.mjs  # You against Nod; and python tests/extras.py for the match page, asking a friend, the dials
    python tests/desk.py              # the owner's app on real screens
    node tests/alerts.mjs             # a real alert, sent and received through Mozilla's own service

`store/people/`, `store/prices.csv` and `store/offers/` only ever grow. Never delete them.

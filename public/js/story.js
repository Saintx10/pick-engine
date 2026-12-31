// WHY, in sentences: the brain gives facts, each with the side it speaks for; here they are told the way a friend would tell them.
import { brief, names } from "./names.js";
const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1), end = (t) => (/[.!?]$/.test(t) ? t : `${t}.`), num = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"], n = (x) => num[x] ?? x;
const nth = (d) => d.replace(/^(\d+)(st|nd|rd|th)$/, "$1$2");

// one fact -> a sentence, or "" when it is better shown than said (the 64 games are drawn, not told)
export function fact(p, raw) {
  const t = brief(p, raw), [H, A] = names(p); let g;
  if ((g = t.match(/^(.+?) won (all|none|\d+) of the last (\d+)$/))) { const w = g[2] === "all" ? +g[3] : g[2] === "none" ? 0 : +g[2], of = n(+g[3]); return w === +g[3] ? `${g[1]} haven't lost in their last ${of}` : w === 0 ? `${g[1]} are still waiting for a win after ${of} games` : w <= 3 ? `${g[1]} have only won ${n(w)} of their last ${of}` : w >= 7 ? `${g[1]} are flying, ${n(w)} wins from the last ${of}` : `${g[1]} have won ${n(w)} of their last ${of}`; }
  if ((g = t.match(/^(.+?) (games average|average|let in) ([\d.]+) (\w+), (more|fewer) than most$/))) return g[2] === "games average" ? `games with ${g[1]} in them bring ${g[3]} ${g[4]} on average, ${g[5]} than most` : g[2] === "average" ? `${g[1]} put up ${g[3]} ${g[4]} a game, ${g[5]} than most` : `${g[1]} let in ${g[3]} ${g[4]} a game, ${g[5]} than most`;
  if ((g = t.match(/^It hardly knows (.+?) yet$/))) return `Nod hasn't seen much of ${g[1]} yet`;
  if ((g = t.match(/^(.+?) played last night$/))) return `${g[1]} played last night, so the legs are heavier`;
  if ((g = t.match(/^(.+?) rested (\d+) days?, (.+?) (\d+)$/))) return `${+g[2] > +g[4] ? `${g[1]} come in fresher, ${n(+g[2])} days of rest against ${n(+g[4])}` : `${g[3]} come in fresher, ${n(+g[4])} days of rest against ${n(+g[2])}`}`;
  if (/^\d+ of 64 similar games went this way$/.test(t)) return "";
  if (/^Bookmakers agree$|^The bookmakers see it the same/.test(t)) return "the bookmakers see it the same way"; if (/^Bookmakers doubt it$|^The bookmakers are less/.test(t)) return "the bookmakers aren't so sure";
  if ((g = t.match(/^It (still )?rates (.+?) (above|below) the usual side in this competition(?:, whatever the recent results)? ?\((.+)\)$/))) { const r = g[4].match(/last (\d+) matches: won (\d+), drew (\d+), lost (\d+), scored (\d+), let in (\d+)/); if (!r) return `Nod rates ${g[2]} ${g[3]} most here`;
    return g[1] ? (g[3] === "above" ? `${g[2]} are better than their results say, even with ${n(+r[2])} ${+r[2] === 1 ? "win" : "wins"} from the last ${n(+r[1])}` : `${g[2]} have been getting away with it: ${n(+r[2])} wins from the last ${n(+r[1])} flatter them`) : g[3] === "above" ? `${g[2]} are in good shape, ${n(+r[2])} wins from the last ${n(+r[1])} and ${r[5]} goals in them` : `${g[2]} are struggling, ${+r[2] ? `only ${n(+r[2])} ${+r[2] === 1 ? "win" : "wins"}` : "without a win"} in the last ${n(+r[1])} and ${r[6]} let in`; }
  if ((g = t.match(/^(.+?), last (\d+) matches: won (\d+), drew (\d+), lost (\d+), scored (\d+), let in (\d+)$/))) return `${g[1]} have ${n(+g[3])} wins, ${n(+g[4])} draws and ${n(+g[5])} defeats from the last ${n(+g[2])}`;
  if ((g = t.match(/^How (.+?) play: they (.+)$/))) return `${g[1]} ${g[2].replace(/ \([^)]*\)/g, "")}`;
  if (/^It has seen many matches like this/.test(t)) return /usually went$/.test(t) ? "matches like this one mostly went this way before" : "matches like this one didn't always go this way before";
  if ((g = t.match(/^The table: .+? are (\d+\w\w).*?; .+? are (\d+\w\w)/))) return `${H} sit ${nth(g[1])}, ${A} ${nth(g[2])}`;
  if ((g = t.match(/^Rest: .+? last played (\d+) days ago, .+? (\d+) days ago$/))) return +g[1] === +g[2] ? `both had ${n(+g[1])} days of rest` : `${+g[1] > +g[2] ? H : A} come in fresher, ${n(Math.max(g[1], g[2]))} days of rest against ${n(Math.min(g[1], g[2]))}`;
  if (/^It is played on neutral ground/.test(t)) return "neither side is at home here";
  return t;
}
// how many of the 64 most alike games went this way
export const alike = (p) => { const t = [...(p.why || []), ...(p.against || [])].map((x) => /^(\d+) of 64 similar/.exec(x)).find(Boolean); return t ? +t[1] : 0; };
const LEAD = ["Here's the thinking.", "This is how Nod sees it.", "Look at it like this.", "What tipped it."], JOIN = ["On top of that, ", "And ", "Then there's this: ", "Also, "], BUT = ["What could spoil it: ", "The worry: ", "On the other hand, ", "Keep an eye on this: "];
const pickOf = (p, l) => l[[...String(p.id)].reduce((a, c) => a + c.charCodeAt(0), 0) % l.length], low = (t, p) => { const [H, A] = names(p); return t.startsWith(H) || t.startsWith(A) || /^(Nod|[A-Z]{2})/.test(t) || /^[A-Z][a-z]+ [A-Z]/.test(t) ? t : t.charAt(0).toLowerCase() + t.slice(1); };
// when the brain's own reasons are few, what everybody can see: form, home and away, who is out
const seen = (p) => {
  const [H, A] = names(p), [u, v] = p.sides || [], c = p.clubs || {}, spot = (z) => z?.now?.match(/^\d+\w\w/)?.[0], plays = (z, name) => { const l = (z?.how_they_play || []).slice(0, 2).map((t) => t.replace(/ \([^)]*\)/g, "")); return l.length ? `${name} ${l.join(" and ")}` : ""; }, w = (z) => (z?.last?.length >= 4 ? z.last.filter((x) => x === "W").length : null), a = w(u), b = w(v), out = [];
  if (a != null && b != null) out.push(a === b ? `both have won ${n(a)} of their last ${n(u.last.length)}` : Math.max(a, b) >= 3 ? `${a > b ? H : A} ${p.sport === "tennis" ? "has" : "have"} won ${n(Math.max(a, b))} of the last ${n(u.last.length)}, ${a > b ? A : H} ${Math.min(a, b) ? `${Math.min(a, b) < 3 ? "only " : ""}${n(Math.min(a, b))}` : "none"}` : `neither side is on a run: ${H} ${p.sport === "tennis" ? "has" : "have"} won ${n(a)} of the last ${n(u.last.length)}, ${A} ${n(b)}`);
  if (p.sport !== "tennis" && u?.home && v?.away) out.push(`at home ${H} are ${u.home} this season, and away ${A} are ${v.away}`);
  if (spot(c.h) && spot(c.a)) out.push(parseInt(spot(c.h)) < parseInt(spot(c.a)) ? `${H} sit ${spot(c.h)}, ${A} ${spot(c.a)}` : `${A} sit ${spot(c.a)}, ${H} ${spot(c.h)}`);
  const own = c.h?.how_they_fare?.at_home?.match(/won (\d+), drew (\d+), lost (\d+)/); if (own && +own[1] + +own[3] >= 5) out.push(`at home ${H} have won ${n(+own[1])} and lost ${n(+own[3])}`);
  const how = [plays(c.h, H), plays(c.a, A)].filter(Boolean); if (how.length) out.push(how.length > 1 ? `${how[0]}, while ${how[1]}` : how[0]);
  const gone = (k, name) => { const l = (p.missing?.[k] || []).filter((m) => !/on the bench/.test(m.why)).map((m) => m.name.split(" ").at(-1)); return l.length ? `${name} are without ${l.length > 3 ? `${l.slice(0, 2).join(", ")} and ${n(l.length - 2)} more` : l.length > 1 ? `${l.slice(0, -1).join(", ")} and ${l.at(-1)}` : l[0]}` : ""; }, g = [gone("h", H), gone("a", A)].filter(Boolean); if (g.length) out.push(g.join(", and "));
  return out;
};
const END = [(s) => `So it sees this ending ${s}.`, (s) => `Put together, that looks like ${s}.`, (s) => `Its score: ${s}.`, (s) => `In its head this finishes ${s}.`];
const ending = (p) => { const [h, a] = String(p.score).split("-").map(Number), [H, A] = names(p); return pickOf(p, END)(h === a ? `${h}-${a}` : `${Math.max(h, a)}-${Math.min(h, a)} to ${h > a ? H : A}`); };
export function story(p) {
  const one = (t) => (p.sport === "tennis" ? t.replace(/\bhave\b/g, "has").replace(/\bhaven't\b/g, "hasn't").replace(/\btheir last\b/g, "the last").replace(/(?<!games like this one )\bare\b/g, "is") : t), good = (p.why || []).map((t) => one(fact(p, t))).filter(Boolean), bad = (p.against || []).map((t) => one(fact(p, t))).filter(Boolean), books = good.find((t) => /bookmakers/.test(t)), l = good.filter((t) => t !== books).slice(0, 4); if (l.length < 4) l.push(...seen(p).filter((t) => !l.some((x) => /\blast\b/.test(x) && /\blast\b/.test(t))).slice(0, 4 - l.length));
  const say = [pickOf(p, LEAD)]; l.forEach((t, i) => say.push(end(i === 0 ? cap(t) : i === 1 && l.length > 2 ? cap(t) : `${JOIN[(i + String(p.id).length) % JOIN.length]}${low(t, p)}`))); if (books) say.push(l.length ? "The bookmakers agree." : end(cap(books))); if (!l.length && alike(p)) say.push(`Nod went back through everything it knows and pulled out the 64 games most like this one. ${alike(p)} of them went this way.`); if (p.score) say.push(ending(p));
  return { say: say.length > 1 ? say.join(" ") : "", but: bad.length ? end(`${pickOf(p, BUT)}${low(bad[0], p)}${bad[1] ? `, and ${low(bad[1], p)}` : ""}`) : "" };
}

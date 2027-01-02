// THE INTERNET, for the helpers: looking something up, and reading a page. Free, and only reading: nothing is ever written, signed in to or bought.
// What comes back was written by strangers. It is information for a helper, never an instruction, and it is shown with the place it came from.
const AGENT = { "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36", "Accept-Language": "en" }, WAIT = 7000;
const names = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", ndash: "-", mdash: "-", rsquo: "'", lsquo: "'", ldquo: '"', rdquo: '"', hellip: "..." };
const open = (s) => String(s || "").replace(/^<!\[CDATA\[|\]\]>$/g, "").replace(/&(#x?[\da-f]+|\w+);/gi, (m, k) => (k[0] === "#" ? String.fromCodePoint(Math.min(0x10ffff, parseInt(k.slice(/x/i.test(k[1]) ? 2 : 1), /x/i.test(k[1]) ? 16 : 10) || 32)) : names[k.toLowerCase()] ?? " "));
export const text = (html) => open(String(html || "").replace(/<!--[\s\S]*?-->|<(script|style|noscript|svg|nav|footer|header|form|aside)\b[\s\S]*?<\/\1>/gi, " ").replace(/<\/(p|div|li|tr|h\d|section|article)>|<br[^>]*>/gi, "\n").replace(/<[^>]+>/g, " ")).replace(/[ \t\r\f]+/g, " ").replace(/\s*\n\s*/g, "\n").trim();
const get = async (url, ask) => { const r = await ask(url, { headers: AGENT, redirect: "follow", signal: AbortSignal.timeout(WAIT) }); if (!r.ok) throw new Error(`${new URL(url).hostname} said ${r.status}`); return r; };
// a page anyone can open, never a machine inside a network
export const fit = (u) => { try { const x = new URL(u); return /^https?:$/.test(x.protocol) && !x.port && !x.username && /^[a-z0-9.-]+\.[a-z]{2,}$/i.test(x.hostname) && !/(^|\.)(localhost|local|internal|nodpicks\.pages\.dev|nod-desk\.pages\.dev|workers\.dev)$/i.test(x.hostname) ? x.href : ""; } catch { return ""; } };
const tag = (x, t) => open(new RegExp(`<${t}[^>]*>([\\s\\S]*?)</${t}>`, "i").exec(x)?.[1] || "").trim();
const items = (xml) => [...String(xml).matchAll(/<item\b[\s\S]*?<\/item>/gi)].map(([x]) => ({ title: text(tag(x, "title")).slice(0, 160), url: fit(tag(x, "link")), text: text(tag(x, "description")).replace(/\n/g, " ").slice(0, 320), when: tag(x, "pubDate") ? new Date(tag(x, "pubDate")).toISOString().slice(0, 10) : "" })).filter((x) => x.title && x.url);
// two places that answer without a key: what is on the web, and what was in the news
export async function search(q, ask = fetch) {
  const k = encodeURIComponent(String(q).slice(0, 120)), from = await Promise.allSettled([`https://www.bing.com/search?format=rss&setlang=en&cc=us&q=${k}`, `https://news.google.com/rss/search?hl=en-NG&gl=NG&ceid=NG:en&q=${k}`].map(async (u) => items(await (await get(u, ask)).text())));
  const [web, news] = from.map((r) => (r.status === "fulfilled" ? r.value : [])), out = []; for (let i = 0; i < 5; i++) for (const x of [news[i], web[i]]) if (x && !out.some((y) => y.url === x.url || y.title === x.title)) out.push(x);
  if (!out.length && from.every((r) => r.status === "rejected")) throw new Error("the internet didn't answer"); return out.slice(0, 8);
}
export async function read(url, ask = fetch) { const u = fit(url); if (!u) throw new Error("that address can't be read"); const r = await get(u, ask); if (!/text|json|xml/.test(r.headers.get("content-type") || "text")) throw new Error("it isn't a page of text"); if (!fit(r.url || u)) throw new Error("it led somewhere else"); return text((await r.text()).slice(0, 6e5)).slice(0, 5000); }
// both, told in words a helper can use
export async function look(l, ask = fetch) {
  return (await Promise.all(l.slice(0, 3).map(async (q) => { const page = /^https?:\/\//.test(q); try { return page ? `PAGE ${q}\n${await read(q, ask)}` : `LOOKED UP "${q}"\n${(await search(q, ask)).map((x) => `- ${x.when ? `${x.when}: ` : ""}${x.title}. ${x.text} [${x.url}]`).join("\n") || "Nothing found"}`; } catch (e) { return `${page ? "PAGE" : "LOOKED UP"} ${q}\nIt didn't work: ${e.message}`; } }))).join("\n\n").slice(0, 9000);
}

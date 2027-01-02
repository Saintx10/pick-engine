// BOOKING CODES: a slip of Nod's, put on SportyBet's own page by SportyBet. Nod asks for the code the way their site does when somebody presses "Book bet":
// no account, no money, nothing about who asked. What each match and answer is called over there is in codes.json, written by brain/codes.py.
import { file } from "./alerts.js";
const SHOP = "https://www.sportybet.com/api/ng/orders/share", PAGE = "https://www.sportybet.com/ng/?shareCode=", SOON = 6e4;
export const CODE = /^[A-Z0-9]{4,12}$/, MOST = 40;
// what goes on the page, and how many can't: started, or not sold there
export function basket(sheet, legs, t = Date.now()) {
  const on = [], seen = new Set(); let gone = 0;
  for (const [id, bet] of legs) { const m = Object.hasOwn(sheet, id) && sheet[id], x = m && Object.hasOwn(m.b, bet) && m.b[bet]; if (!x || seen.has(id) || Date.parse(m.k) < t + SOON) { gone++; continue; } seen.add(id); on.push({ eventId: m.e, marketId: x[0], specifier: x[1] || null, outcomeId: x[2] }); }
  return { on, gone };
}
export async function book(env, legs, ask = fetch) {
  const sheet = await file(env, "codes.json"); if (!sheet) return { wrong: "SportyBet's matches can't be read right now. Try again in a minute." };
  const { on, gone } = basket(sheet, legs); if (!on.length) return { wrong: legs.length === 1 ? "That one has started, or SportyBet doesn't sell it" : "Every match on it has started" };
  if (env.TRY) return { code: "TRY7K2", url: `${PAGE}TRY7K2`, n: on.length, gone };
  const r = await ask(SHOP, { method: "POST", headers: { "Content-Type": "application/json", "User-Agent": "nod/1.0 (+https://nodpicks.pages.dev)" }, body: JSON.stringify({ selections: on }), signal: AbortSignal.timeout(12e3) }).catch(() => null), code = r?.ok && (await r.json().catch(() => null))?.data?.shareCode;
  return CODE.test(code || "") ? { code, url: PAGE + code, n: on.length, gone } : { wrong: "SportyBet didn't give a code this time. Try again in a minute." };
}

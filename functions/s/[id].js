// A slip's own address, as sent on WhatsApp: the app, with the slip's odds in the preview.
const safe = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
export const page = async (env, request, title, text) => { const r = await env.ASSETS.fetch(new URL("/", request.url)), h = await r.text(), headers = new Headers(r.headers); headers.delete("ETag"); headers.set("Cache-Control", "no-cache"); return new Response(h.replace(/(property="og:title" content=")[^"]*/, `$1${safe(title)}`).replace(/(property="og:description" content=")[^"]*/, `$1${safe(text)}`), { headers }); };
export async function onRequest({ request, env, params }) {
  let s = null; try { s = /^[0-9a-f]{10}$/.test(params.id) && await env.DB.prepare("SELECT odds, legs FROM slips WHERE id = ?").bind(params.id).first(); } catch { /* then without a preview */ }
  const legs = s ? JSON.parse(s.legs) : [];
  return page(env, request, s ? `Nod slip at ${s.odds.toFixed(2)}` : "Nod", legs.length ? legs.slice(0, 4).map((l) => l.say).join(", ") + (legs.length > 4 ? ` and ${legs.length - 4} more` : "") : "One pick for every match, every day.");
}

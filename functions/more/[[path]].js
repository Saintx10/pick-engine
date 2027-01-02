// What Nod says about one match beside its pick: the score, every other market, the players. The robot writes a day in one file; a phone asks for one match of it.
export const onRequest = async ({ request, env, params }) => {
  const [day, id] = params.path || [], no = (s) => new Response("{}", { status: s, headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=60" } }); if (!/^\d{4}-\d\d-\d\d$/.test(day || "") || !/^[\w.-]{1,40}$/.test(id || "")) return no(404);
  let r = null; for (const from of [env.SITE, env.ASSETS]) try { const x = await from.fetch(new URL(`/more/${day}.json`, request.url)); if (x.ok) { r = await x.json(); break; } } catch { /* then the other one */ }
  const x = r && Object.hasOwn(r, id) ? r[id] : null; if (!x) return no(404); const lean = (l) => (l || []).map(({ key, who, ...q }) => q);
  return new Response(JSON.stringify({ ...x, m: lean(x.m), p: lean(x.p), ...(x.b ? { b: lean(x.b) } : {}), ...(x.s ? { s: { key: x.s.key, odds: x.s.odds, r: x.s.r } } : {}) }), { headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=120" } });
};

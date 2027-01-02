// What Nod sees in the matches being played, as of the last two minutes (people/live.js)
export const onRequest = async ({ env }) => { let v = null; try { v = (await env.DB.prepare("SELECT v FROM marks WHERE k = 'live'").first())?.v; } catch { /* then nothing is on */ } return new Response(v || "{}", { headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=20" } }); };

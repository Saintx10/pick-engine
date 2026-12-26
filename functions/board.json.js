// The app's own address (Cloudflare Pages) keeps only the app. What changes through the day is asked of the worker that already has it.
export const onRequest = async ({ request, env }) => { try { const r = await env.SITE.fetch(request); if (r.ok) return r; } catch { /* then the copy that came with the app */ } return env.ASSETS.fetch(request); };

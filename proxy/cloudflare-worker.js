// CORS-прокси для инструмента подбора кодов ТН ВЭД (Cloudflare Workers).
// Пропускает запросы ТОЛЬКО к перечисленным хостам. Использование: https://<worker>/?url=<закодированный адрес>
// Переменная окружения ALLOWED_ORIGIN — адрес вашей страницы (например, https://login.github.io); без неё — "*".
const ALLOW = ["llm.api.cloud.yandex.net", "ai.api.cloud.yandex.net", "data.nalog.ru", "www.tws.by", "hts.usitc.gov"];
export default {
  async fetch(req, env) {
    const origin = env.ALLOWED_ORIGIN || "*";
    const cors = { "Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
      "Access-Control-Allow-Headers": "authorization,content-type,openai-project,x-folder-id", "Access-Control-Max-Age": "86400" };
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    const reqOrigin = req.headers.get("Origin");
    if (origin !== "*" && reqOrigin && reqOrigin !== origin) return new Response("Forbidden origin", { status: 403, headers: cors });
    let target;
    try { target = new URL(new URL(req.url).searchParams.get("url")); } catch { return new Response("Bad url", { status: 400, headers: cors }); }
    if (target.protocol !== "https:" || !ALLOW.includes(target.hostname)) return new Response("Host not allowed", { status: 403, headers: cors });
    const h = new Headers();
    for (const k of ["authorization", "content-type", "openai-project", "x-folder-id"]) { const v = req.headers.get(k); if (v) h.set(k, v); }
    h.set("User-Agent", "Mozilla/5.0 (tnved-proxy)");
    const r = await fetch(target, { method: req.method, headers: h, body: req.method === "POST" ? await req.arrayBuffer() : undefined });
    const out = new Headers(r.headers); Object.entries(cors).forEach(([k, v]) => out.set(k, v));
    return new Response(r.body, { status: r.status, headers: out });
  },
};

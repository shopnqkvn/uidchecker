/**
 * UID Checker — CORS relay cho GitHub Pages (Cloudflare Worker).
 *
 * Vì sao cần: info.botshiff.com không trả header Access-Control-Allow-Origin,
 * nên trình duyệt chặn fetch trực tiếp từ https://<user>.github.io.
 * Worker này đứng giữa, gọi hộ và tự gắn CORS.
 *
 * Cách deploy (miễn phí):
 *   1. https://dash.cloudflare.com  ->  Workers & Pages  ->  Create  ->  Worker
 *   2. Dán toàn bộ tệp này vào editor, bấm Deploy
 *   3. Lấy URL dạng https://uid-check.<tên>.workers.dev
 *   4. Trong index.html:  const PROXY_BASE = "https://uid-check.<tên>.workers.dev/info";
 *
 * Gọi:  GET /info?uid=123456789
 *       GET /?uid=123456789
 */

const UPSTREAM = "https://info.botshiff.com/info";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type,Accept",
  "Access-Control-Max-Age": "86400",
};

function json(body, status = 200, extra = {}) {
  return new Response(typeof body === "string" ? body : JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      ...CORS,
      ...extra,
    },
  });
}

export default {
  async fetch(request) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS });
    }
    if (request.method !== "GET") {
      return json({ error: "Chỉ hỗ trợ GET." }, 405);
    }

    const uid = (url.searchParams.get("uid") || "").trim();
    if (!/^[0-9]{5,15}$/.test(uid)) {
      return json(
        { error: "UID không hợp lệ. Chỉ chấp nhận dãy số từ 5–15 ký tự." },
        400
      );
    }

    const target = UPSTREAM + "?uid=" + encodeURIComponent(uid);
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 15000);

    try {
      const upstream = await fetch(target, {
        headers: {
          Accept: "application/json",
          "User-Agent": "Mozilla/5.0 (compatible; uid-checker-worker)",
        },
        cf: { cacheTtl: 30, cacheEverything: true },
        signal: ctrl.signal,
      });
      const text = await upstream.text();
      return new Response(text, {
        status: upstream.status,
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": "no-store",
          ...CORS,
        },
      });
    } catch (e) {
      return json(
        { error: "Không gọi được máy chủ nguồn: " + (e && e.message ? e.message : e) },
        502
      );
    } finally {
      clearTimeout(timer);
    }
  },
};

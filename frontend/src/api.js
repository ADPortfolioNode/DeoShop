// DeoShop API base — dynamic WiFi fix (SBA PR #42 pattern,
// Deo 2027-01-01): a private-LAN page origin (192.168/10/
// 172.16-31, the WiFi share link on a phone) ALWAYS uses
// same-origin /api through the frontend proxy (nginx in Docker,
// Vite in native mode), ignoring any baked VITE_API_BASE_URL or
// backend_host. A baked loopback base is ignored on any non-
// loopback origin too — the phone must never call itself.
// Nothing is invented: with no usable baked base, /api is
// same-origin, which is how DeoShop is served.

export function isPrivateLanHost(hostname) {
  const h = String(hostname || "").trim().toLowerCase();
  if (/^192\.168\.\d{1,3}\.\d{1,3}$/.test(h)) return true;
  if (/^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(h)) return true;
  const m = h.match(/^172\.(\d{1,3})\.\d{1,3}\.\d{1,3}$/);
  return Boolean(m && Number(m[1]) >= 16 && Number(m[1]) <= 31);
}

const LOOPBACK = /^(127\.\d{1,3}\.\d{1,3}\.\d{1,3}|::1|\[::1\])$/;

export function resolveApiUrl(path, opts = {}) {
  const p = String(path || "");
  if (!p.startsWith("/api")) return p;
  const hostname = String(opts.hostname || "").trim().toLowerCase();
  if (isPrivateLanHost(hostname)) return p; // WiFi: same-origin, baked ignored
  let base = String(opts.bakedApiBase || "").trim();
  if (!base && opts.backendHost) {
    const bh = String(opts.backendHost).trim();
    base = /^https?:\/\//i.test(bh) ? bh : "http://" + bh;
  }
  if (!base) return p;
  let host = "";
  try { host = new URL(base).hostname.toLowerCase(); } catch { return p; }
  if (LOOPBACK.test(host) && !LOOPBACK.test(hostname)) return p;
  return base.replace(/\/+$/, "").replace(/\/api$/, "") + p;
}

export function apiUrl(path) {
  const env = import.meta.env || {};
  return resolveApiUrl(path, {
    hostname: typeof window !== "undefined" ? window.location.hostname : "",
    bakedApiBase: env.VITE_API_BASE_URL,
    backendHost: env.VITE_BACKEND_HOST || env.backend_host,
  });
}

// Demo režim bez serveru (GitHub Pages): napodobí API hubu v prohlížeči.
// Data jsou jen v localStorage tohoto prohlížeče; admin a displej se propojí přes BroadcastChannel.
(() => {
  const PRODUCTS = [
    { id: "n95", name: "Natural 95", vpower: false },
    { id: "n95vp", name: "Natural 95 V-Power", vpower: true },
    { id: "diesel", name: "Diesel", vpower: false },
    { id: "dieselvp", name: "Diesel V-Power", vpower: true },
  ];
  const MIN = 25, MAX = 60, MAX_CHANGE = 3;
  const KEY = "shellqa-demo-db";
  const channel = "BroadcastChannel" in window ? new BroadcastChannel("shellqa-demo") : null;

  const pad = (n) => String(n).padStart(2, "0");
  const isoLocal = (d) =>
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

  function seed() {
    const t1 = new Date(Date.now() - 2 * 864e5), t2 = new Date(Date.now() - 864e5);
    const history = [];
    let id = 0;
    const start = { n95: 3709, n95vp: 4109, diesel: 3589, dieselvp: 3989 };
    const now = { n95: 3690, n95vp: 4090, diesel: 3569, dieselvp: 3969 };
    for (const p of PRODUCTS) history.push({ id: ++id, changed_at: isoLocal(t1), product: p.id, old_cents: null, new_cents: start[p.id], user: "Demo", source: "manual", totem_status: "OK" });
    for (const p of PRODUCTS) history.push({ id: ++id, changed_at: isoLocal(t2), product: p.id, old_cents: start[p.id], new_cents: now[p.id], user: "Demo", source: "ocr", totem_status: "OK" });
    return { prices: now, updated_at: isoLocal(t2), history: history.reverse(), nextId: id + 1 };
  }

  function load() {
    try { const db = JSON.parse(localStorage.getItem(KEY)); if (db && db.prices) return db; } catch {}
    const db = seed(); save(db); return db;
  }
  function save(db) { localStorage.setItem(KEY, JSON.stringify(db)); }
  const state = (db = load()) => ({ type: "prices", products: PRODUCTS, prices: { ...db.prices }, updated_at: db.updated_at });

  function warnings(next, old) {
    const out = {};
    for (const [pid, cents] of Object.entries(next)) {
      if (cents == null) continue;
      const kc = cents / 100;
      if (kc < MIN || kc > MAX) { out[pid] = `Cena ${kc.toFixed(2)} Kč je mimo rozsah ${MIN}–${MAX} Kč`; continue; }
      const prev = old[pid];
      if (prev != null && Math.abs(cents - prev) / 100 > MAX_CHANGE) {
        const d = (cents - prev) / 100;
        out[pid] = `Změna o ${d > 0 ? "+" : ""}${d.toFixed(2)} Kč oproti aktuální ceně – zkontrolujte`;
      }
    }
    return out;
  }
  const toCents = (prices) => Object.fromEntries(Object.entries(prices || {}).map(([k, v]) => [k, Math.round(v * 100)]));

  const json = (body, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const broadcast = () => { const s = state(); listeners.forEach((fn) => fn(s)); channel && channel.postMessage(s); };

  async function handle(method, path, params, init) {
    const body = () => { try { return JSON.parse(init.body || "{}"); } catch { return {}; } };

    if (path === "/api/prices" && method === "GET") return json(state());

    if (path === "/api/check" && method === "POST")
      return json({ warnings: warnings(toCents(body().prices), load().prices) });

    if (path === "/api/prices" && method === "POST") {
      const b = body();
      const unknown = Object.keys(b.prices || {}).filter((k) => !PRODUCTS.some((p) => p.id === k));
      if (unknown.length) return json({ detail: "Neznámé produkty: " + unknown.join(", ") }, 400);
      const next = toCents(b.prices);
      const bad = warnings(next, {});
      if (Object.keys(bad).length) return json({ detail: Object.values(bad).join("; ") }, 400);
      if (b.send_to_totem !== false) await wait(900); // ať je vidět „vysílám…“
      const db = load(), now = isoLocal(new Date()), ids = [];
      for (const [pid, cents] of Object.entries(next)) {
        if (db.prices[pid] !== cents) {
          db.history.unshift({ id: db.nextId, changed_at: now, product: pid, old_cents: db.prices[pid] ?? null, new_cents: cents,
            user: (b.user || "").trim() || "?", source: b.source || "manual", totem_status: b.send_to_totem !== false ? "OK (demo)" : null });
          ids.push(db.nextId++);
        }
        db.prices[pid] = cents;
      }
      db.updated_at = now;
      save(db);
      broadcast();
      const totem = b.send_to_totem !== false ? { ok: true, message: "Odvysíláno na totem (demo)" } : { ok: null, message: "Neodesíláno na totem" };
      return json({ state: state(db), totem, changed: ids.length });
    }

    if (path === "/api/totem/resend" && method === "POST") { await wait(900); return json({ ok: true, message: "Odvysíláno na totem (demo)" }); }
    if (path === "/api/totem/status") return json({ ok: true, message: "Demo – totem je simulovaný" });

    if (path === "/api/ocr" && method === "POST") {
      await wait(700);
      const cur = load().prices, prices = {}, lines = [];
      for (const p of PRODUCTS) {
        const kc = Math.round((cur[p.id] ?? 3700) + 30) / 100; // demo účtenka: +0,30 Kč
        prices[p.id] = kc;
        lines.push(`${p.name.toUpperCase().padEnd(22)} ${kc.toFixed(2).replace(".", ",")} Kč/l`);
      }
      return json({ prices, missing: [], warnings: {}, text: "SHELL ŠLAPANICE\nZMĚNA CEN (DEMO ÚČTENKA)\n\n" + lines.join("\n") });
    }

    if (path === "/api/history") {
      const limit = Number(params.get("limit")) || 100;
      return json(load().history.slice(0, limit));
    }
    return json({ detail: "Not Found (demo)" }, 404);
  }

  const realFetch = window.fetch.bind(window);
  window.fetch = (input, init = {}) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.href);
    const i = url.pathname.indexOf("/api/");
    if (url.origin !== location.origin || i < 0) return realFetch(input, init);
    return handle((init.method || "GET").toUpperCase(), url.pathname.slice(i), url.searchParams, init);
  };

  // Náhrada WebSocketu /ws: pošle stav po připojení a při každé změně (i z jiné karty).
  const listeners = new Set();
  channel && (channel.onmessage = (e) => listeners.forEach((fn) => fn(e.data)));
  window.addEventListener("storage", (e) => e.key === KEY && listeners.forEach((fn) => fn(state())));

  class DemoSocket {
    constructor() {
      this.readyState = 0;
      this._fn = (s) => this.onmessage && this.onmessage({ data: JSON.stringify(s) });
      setTimeout(() => {
        this.readyState = 1;
        listeners.add(this._fn);
        this.onopen && this.onopen();
        this._fn(state());
      });
    }
    send() {}
    close() { this.readyState = 3; listeners.delete(this._fn); }
  }
  window.WebSocket = DemoSocket;

  // Štítek „demo“ s možností vrátit data na začátek
  addEventListener("DOMContentLoaded", () => {
    const tag = document.createElement("div");
    tag.style.cssText = "position:fixed;bottom:8px;right:8px;z-index:99;background:#1d1d1b;color:#fff;font:600 12px system-ui,sans-serif;padding:6px 10px;border-radius:999px;opacity:.85;cursor:default";
    tag.innerHTML = 'DEMO bez serveru · <a href="#" style="color:#FFD500">obnovit data</a>';
    tag.querySelector("a").onclick = (e) => { e.preventDefault(); localStorage.removeItem(KEY); load(); broadcast(); location.reload(); };
    document.body.appendChild(tag);
  });
})();

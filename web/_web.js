/* Ally shared web helpers — status/config API, header chrome, formatting.
   Styling lives in /glass.css. Used by every page. */
(function () {
  const state = { status: null, config: null };

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  function fmtUptime(s) {
    if (s == null) return "–";
    const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
    if (d) return d + "d " + h + "h";
    if (h) return h + "h " + m + "m";
    return m + "m";
  }

  function num(n) {
    return n == null ? "–" : Number(n).toLocaleString();
  }

  function inviteUrl(id) {
    return "https://discord.com/oauth2/authorize?client_id=" + id + "&scope=bot+applications.commands&permissions=117824";
  }

  async function fetchStatus() {
    try {
      const r = await fetch("/api/status", { cache: "no-store" });
      return await r.json();
    } catch (e) {
      return { online: false };
    }
  }

  async function fetchConfig() {
    try {
      const r = await fetch("/api/config", { cache: "no-store" });
      return await r.json();
    } catch (e) {
      return { host: "127.0.0.1", port: 8000, url: window.location.origin, title: "Ally Dashboard" };
    }
  }

  function applyConfig(cfg) {
    state.config = cfg;
    document.querySelectorAll("[data-config]").forEach((el) => {
      const key = el.getAttribute("data-config");
      const val = cfg[key];
      if (val == null) return;
      if (el.hasAttribute("data-config-href")) el.setAttribute("href", String(val));
      else el.textContent = String(val);
    });
  }

  function setAvatar(id, url, size, css) {
    const el = document.getElementById(id);
    if (!el) return;
    if (el.tagName === "IMG") { el.src = url + (url.includes("?") ? "&" : "?") + "size=" + size; return; }
    const img = new Image();
    img.id = id;
    img.className = "ava";
    img.alt = "";
    if (css) img.style.cssText = css;
    img.onload = () => { const cur = document.getElementById(id); if (cur) cur.replaceWith(img); };
    img.src = url + (url.includes("?") ? "&" : "?") + "size=" + size;
  }

  function paintChrome(s) {
    state.status = s;
    const online = !!s.online;
    const pill = document.getElementById("statusPill");
    if (pill) {
      pill.className = "pill " + (online ? "on" : "off");
      const txt = document.getElementById("statusText");
      if (txt) txt.textContent = online ? "Online" : "Offline";
    }
    const name = s.display_name || s.name || "Ally";
    const navName = document.getElementById("navName");
    if (navName) navName.textContent = name;
    if (s.avatar) setAvatar("navAva", s.avatar, 68, "width:36px;height:36px");
    document.querySelectorAll("[data-invite]").forEach((a) => { if (s.id) a.href = inviteUrl(s.id); });
    document.querySelectorAll("[data-field]").forEach((el) => {
      const f = el.getAttribute("data-field");
      let v = s[f];
      if (f === "uptime") v = fmtUptime(s.uptime_s);
      else if (f === "latency") v = s.latency_ms != null ? s.latency_ms + " ms" : "–";
      else if (f === "members" || f === "servers" || f === "commands_count") v = num(v);
      else if (v == null || v === "") v = "–";
      el.textContent = v;
    });
    // mark active nav link
    const path = location.pathname.replace(/\.html$/, "") || "/";
    document.querySelectorAll(".nav a").forEach((a) => {
      const target = a.getAttribute("href");
      a.classList.toggle("on", target === path || (target === "/" && (path === "/" || path === "/_web")));
    });
  }

  async function tick(callback) {
    const s = await fetchStatus();
    paintChrome(s);
    if (callback) callback(s);
    return s;
  }

  async function start(callback, ms) {
    applyConfig(await fetchConfig());
    await tick(callback);
    setInterval(() => tick(callback), ms || 5000);
  }

  // Pointer-following specular glow on glass cards (fine pointers only).
  function enableSpotlight() {
    if (!window.matchMedia || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    document.addEventListener("pointermove", (e) => {
      const target = e.target && e.target.closest ? e.target.closest(".card, .srv, .cmd, .cfg-row") : null;
      if (!target) return;
      const r = target.getBoundingClientRect();
      target.style.setProperty("--mx", (((e.clientX - r.left) / r.width) * 100).toFixed(1) + "%");
      target.style.setProperty("--my", (((e.clientY - r.top) / r.height) * 100).toFixed(1) + "%");
    }, { passive: true });
  }

  enableSpotlight();

  window.AllyWeb = { fetchStatus, fetchConfig, applyConfig, fmtUptime, num, inviteUrl, escapeHtml, setAvatar, start, tick, state };
})();

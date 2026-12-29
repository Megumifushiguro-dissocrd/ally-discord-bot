/* Ally shared web helpers — styles, status/config API, header, formatting.
   Used by _web.html, features.html, commands.html, dashboard.html and servers.html. */
(function () {
  const CSS = `
:root{--bg:#05060a;--panel:#0b0e15;--panel2:#10141f;--line:rgba(255,255,255,.08);--text:#eef2fb;--dim:#8b94a8;--blue:#5865f2;--blue2:#8ea0ff;--glow:rgba(88,101,242,.35);--green:#34d399;--red:#f87171;--yellow:#fbbf24;--r:20px}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;min-height:100vh;overflow-x:hidden}
.bg{position:fixed;inset:0;z-index:-1;background:radial-gradient(900px 480px at 85% -10%,rgba(88,101,242,.22),transparent 60%),radial-gradient(700px 420px at -10% 35%,rgba(124,139,255,.10),transparent 60%)}
.bg:after{content:"";position:absolute;inset:0;background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:64px 64px;-webkit-mask-image:radial-gradient(ellipse at 50% 0%,#000 10%,transparent 70%);mask-image:radial-gradient(ellipse at 50% 0%,#000 10%,transparent 70%)}
a{color:inherit}
.wrap{max-width:1040px;margin:0 auto;padding:0 18px}
header{position:sticky;top:0;z-index:20;background:rgba(5,6,10,.72);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.bar{display:flex;align-items:center;gap:12px;padding:13px 0}
.logo{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.04em;font-size:19px;text-decoration:none}
.ava{width:34px;height:34px;border-radius:50%;border:1px solid var(--line);object-fit:cover;background:linear-gradient(135deg,#5865f2,#8b5cf6);display:inline-grid;place-items:center;font-weight:700;color:#fff;flex:none;font-size:14px}
.nav{display:flex;gap:16px;margin-left:auto;white-space:nowrap}
.nav a{color:var(--dim);text-decoration:none;font-size:14px;font-weight:600;padding:4px 0;border-bottom:2px solid transparent}
.nav a:hover{color:var(--text)}
.nav a.on{color:#fff;border-bottom-color:var(--blue)}
.pill{display:inline-flex;align-items:center;gap:7px;font-size:12px;font-weight:700;letter-spacing:.06em;padding:6px 12px;border-radius:99px;border:1px solid var(--line);background:var(--panel);color:var(--dim);flex:none}
.pill .dot{width:8px;height:8px;border-radius:50%;background:#64748b}
.pill.on{color:#a7f3d0;border-color:rgba(52,211,153,.4);background:rgba(52,211,153,.1)}
.pill.on .dot{background:var(--green);box-shadow:0 0 10px var(--green);animation:pulse 2s infinite}
.pill.off{color:#fca5a5;border-color:rgba(248,113,113,.4)}
.pill.off .dot{background:var(--red)}
@keyframes pulse{50%{opacity:.4}}
.hero{text-align:center;padding:60px 0 26px}
.hero.left{text-align:left;padding:40px 0 20px}
.chip{display:inline-flex;align-items:center;gap:8px;padding:6px 14px;border:1px solid var(--line);border-radius:99px;background:var(--panel);font-size:13px;color:var(--dim);margin-bottom:20px}
.hero h1{font-size:clamp(36px,9vw,68px);line-height:1.04;margin:0;font-weight:800;letter-spacing:-.03em}
.hero h1 span{background:linear-gradient(180deg,#aab4ff,#5865f2);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{max-width:580px;margin:16px auto 26px;color:var(--dim);font-size:16px}
.hero.left p{margin-left:0}
.cta{display:flex;gap:12px;justify-content:center;flex-wrap:wrap}
.hero.left .cta{justify-content:flex-start}
.btn{display:inline-flex;align-items:center;gap:8px;padding:11px 20px;border-radius:99px;font-weight:600;font-size:14px;text-decoration:none;border:1px solid var(--line);color:var(--text);background:var(--panel);transition:.2s;cursor:pointer}
.btn:hover{transform:translateY(-1px);border-color:rgba(255,255,255,.22)}
.btn.primary{background:var(--blue);border-color:var(--blue);color:#fff;box-shadow:0 10px 34px var(--glow)}
.btn.primary:hover{background:#6772f5}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:34px 0 8px}
.stat{padding:20px;border:1px solid var(--line);border-radius:var(--r);background:linear-gradient(180deg,var(--panel2),var(--panel))}
.stat b{display:block;font-size:29px;line-height:1.1;font-weight:800;letter-spacing:-.02em;word-break:break-word}
.stat small{color:var(--dim);font-size:11px;letter-spacing:.16em;text-transform:uppercase}
.chat{margin:40px auto 10px;max-width:640px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel);overflow:hidden;text-align:left}
.chat .head{padding:12px 18px;border-bottom:1px solid var(--line);font-size:12px;color:var(--dim);letter-spacing:.1em;text-transform:uppercase}
.msg{display:flex;gap:12px;padding:16px 18px}.msg+.msg{border-top:1px solid var(--line)}
.msg .av{width:38px;height:38px;border-radius:50%;background:#1b2030;display:grid;place-items:center;font-weight:700;flex:none}
.msg .av.bot{background:linear-gradient(135deg,#5865f2,#8b5cf6)}
.msg .who{font-weight:600;font-size:14px}
.msg .tag{font-size:10px;background:var(--blue);color:#fff;border-radius:4px;padding:1px 5px;margin-left:6px;vertical-align:middle;font-weight:700}
.msg .txt{color:var(--dim);font-size:14px;margin-top:2px}
.msg .card{margin-top:8px;border-left:3px solid var(--blue);background:var(--panel2);border-radius:0 10px 10px 0;padding:10px 14px;font-size:14px;color:var(--text)}
section{padding:42px 0 6px}
section h2{font-size:clamp(24px,5vw,36px);margin:0 0 6px;font-weight:800;letter-spacing:-.02em}
section>p.sub{color:var(--dim);margin:0 0 22px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px}
.card{padding:20px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel);transition:.2s}
.card:hover{transform:translateY(-3px);border-color:rgba(88,101,242,.45);box-shadow:0 18px 40px -22px var(--glow)}
.card .ic{width:42px;height:42px;border-radius:12px;display:grid;place-items:center;background:rgba(88,101,242,.14);color:var(--blue2);font-size:20px;margin-bottom:14px}
.card h3{margin:0 0 4px;font-size:17px}.card p{margin:0;color:var(--dim);font-size:14px}
.card code,.notice code,.step code{font:600 12px ui-monospace,Menlo,Consolas,monospace;color:var(--blue2);background:rgba(88,101,242,.12);padding:2px 6px;border-radius:5px}
.cmd-tools{display:flex;gap:10px;margin-bottom:16px;flex-wrap:wrap}
.cmd-tools input,.cmd-tools select{flex:1;min-width:170px;padding:12px 18px;border-radius:99px;background:var(--panel);border:1px solid var(--line);color:var(--text);font-size:14px;outline:0}
.cmd-tools select{flex:0 1 190px;cursor:pointer}
.cmd-tools input:focus,.cmd-tools select:focus{border-color:var(--blue)}
.cmd-group{margin-bottom:18px}
.cmd-group h3{font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin:0 0 8px;font-weight:700}
.cmd-list{display:grid;gap:8px}
.cmd{display:flex;gap:12px;align-items:baseline;padding:12px 16px;border:1px solid var(--line);border-radius:14px;background:var(--panel);flex-wrap:wrap}
.cmd code{font:600 13px ui-monospace,Menlo,Consolas,monospace;color:var(--blue2);background:rgba(88,101,242,.12);padding:3px 8px;border-radius:6px;white-space:nowrap}
.cmd span{color:var(--dim);font-size:13px}
.cog-chips{display:flex;gap:8px;flex-wrap:wrap}
.cog-chip{padding:6px 12px;border-radius:99px;border:1px solid var(--line);background:var(--panel);font-size:12px;font-weight:600;color:var(--dim)}
.cog-chip.on{color:#fff;border-color:var(--blue);background:rgba(88,101,242,.2);cursor:pointer}
.srv-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}
.srv{padding:20px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel);display:flex;gap:14px;align-items:center;text-decoration:none;transition:.2s}
.srv:hover{transform:translateY(-3px);border-color:rgba(88,101,242,.45)}
.srv img,.srv .s-initial{width:52px;height:52px;border-radius:16px;object-fit:cover;flex:none;background:linear-gradient(135deg,#5865f2,#8b5cf6);display:grid;place-items:center;font-weight:800;font-size:20px}
.srv b{display:block;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:180px}
.srv small{color:var(--dim);font-size:12px}
.empty{padding:28px;border:1px dashed var(--line);border-radius:var(--r);color:var(--dim);text-align:center}
.notice{padding:16px 18px;border:1px solid var(--line);border-left:3px solid var(--blue);border-radius:0 14px 14px 0;background:var(--panel);color:var(--dim);font-size:14px}
.steps{display:grid;gap:10px}
.step{display:flex;gap:14px;padding:16px 18px;border:1px solid var(--line);border-radius:16px;background:var(--panel)}
.step .n{width:28px;height:28px;border-radius:50%;background:rgba(88,101,242,.16);color:var(--blue2);display:grid;place-items:center;font-weight:700;flex:none;font-size:13px}
.step b{display:block;margin-bottom:2px}.step p{margin:0;color:var(--dim);font-size:14px}
.cfg-list{display:grid;gap:8px}
.cfg-row{display:flex;justify-content:space-between;gap:14px;padding:12px 16px;border:1px solid var(--line);border-radius:12px;background:var(--panel);font-size:13px;flex-wrap:wrap}
.cfg-row span{color:var(--dim)}
.cfg-row code{font:600 13px ui-monospace,Menlo,Consolas,monospace;color:var(--blue2);word-break:break-all}
footer{padding:44px 0 36px;text-align:center;color:var(--dim);font-size:12px;letter-spacing:.08em;border-top:1px solid var(--line);margin-top:44px}
footer a{color:var(--blue2);text-decoration:none}
@media (max-width:640px){
  .bar{padding-bottom:10px}
  .nav{order:3;width:100%;margin-left:0;justify-content:space-between;gap:8px;border-top:1px solid var(--line);padding-top:9px}
  .nav a{font-size:13px}
  .hero{padding:42px 0 18px}
  .cmd code{white-space:normal;word-break:break-word}
}
`;
  const style = document.createElement("style");
  style.textContent = CSS;
  document.head.appendChild(style);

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
    if (s.avatar) setAvatar("navAva", s.avatar, 68, "width:34px;height:34px");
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

  window.AllyWeb = { fetchStatus, fetchConfig, applyConfig, fmtUptime, num, inviteUrl, escapeHtml, setAvatar, start, tick, state };
})();

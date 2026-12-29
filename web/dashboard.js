/* Live dashboard: stats, cog chips and searchable command list. */
(function () {
  let allCommands = [];
  let lastKey = "";
  let lastCogsKey = "";
  const esc = AllyWeb.escapeHtml;

  function renderCommands(filter) {
    const wrap = document.getElementById("cmdGroups");
    if (!wrap) return;
    const q = (filter || "").trim().toLowerCase();
    const list = allCommands.filter(
      (c) =>
        !q ||
        c.name.toLowerCase().includes(q) ||
        (c.help || "").toLowerCase().includes(q) ||
        (c.cog || "").toLowerCase().includes(q)
    );
    if (!list.length) {
      wrap.innerHTML = '<p class="empty">No commands match that search.</p>';
      return;
    }
    const groups = {};
    for (const c of list) {
      const cog = c.cog || "Other";
      (groups[cog] = groups[cog] || []).push(c);
    }
    let html = "";
    for (const cog of Object.keys(groups).sort()) {
      html += '<div class="cmd-group"><h3>' + esc(cog) + '</h3><div class="cmd-list">';
      for (const c of groups[cog]) {
        html += '<div class="cmd"><code>' + esc(c.usage || c.name) + "</code><span>" + esc(c.help || "") + "</span></div>";
      }
      html += "</div></div>";
    }
    wrap.innerHTML = html;
  }

  const search = document.getElementById("cmdSearch");
  if (search) search.addEventListener("input", (e) => renderCommands(e.target.value));

  AllyWeb.start(function (s) {
    const chips = document.getElementById("cogChips");
    if (chips) {
      const cogs = s.cogs || [];
      const key = JSON.stringify(cogs);
      if (key !== lastCogsKey) {
        lastCogsKey = key;
        chips.innerHTML = cogs.length
          ? cogs.map((c) => '<span class="cog-chip">' + esc(c) + "</span>").join("")
          : '<span class="cog-chip">No cogs loaded</span>';
      }
    }
    const commands = s.commands || [];
    const key = JSON.stringify(commands);
    if (key !== lastKey) {
      lastKey = key;
      allCommands = commands;
      const input = document.getElementById("cmdSearch");
      renderCommands(input ? input.value : "");
    }
    document.querySelectorAll("[data-foot-status]").forEach((el) => {
      el.textContent = s.online ? "Ally is online" : "Ally is offline";
    });
  }, 5000);
})();

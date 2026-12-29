/* Server list with icons, member counts and live refresh. */
(function () {
  const esc = AllyWeb.escapeHtml;
  let lastKey = "";

  AllyWeb.start(function (s) {
    const grid = document.getElementById("srvGrid");
    if (!grid) return;
    const guilds = s.guilds || [];
    const key = JSON.stringify([s.id, guilds]);
    if (key !== lastKey) {
      lastKey = key;
      if (!guilds.length) {
        const invite = s.id
          ? '<a class="btn primary" style="margin-top:14px" data-invite href="' + esc(AllyWeb.inviteUrl(s.id)) + '" target="_blank" rel="noopener">Add Ally to Discord</a>'
          : "";
        grid.innerHTML = '<div class="empty">Ally is not in any server yet.' + invite + "</div>";
      } else {
        grid.innerHTML = guilds
          .map((g) => {
            const initial = esc((g.name || "?").trim().charAt(0).toUpperCase());
            const icon = g.icon
              ? '<img src="' + esc(g.icon) + '" alt="" loading="lazy">'
              : '<span class="s-initial">' + initial + "</span>";
            return (
              '<div class="srv">' +
              icon +
              "<div><b>" +
              esc(g.name) +
              "</b><small>" +
              AllyWeb.num(g.members) +
              " members · ID " +
              esc(g.id) +
              "</small></div></div>"
            );
          })
          .join("");
      }
    }
    document.querySelectorAll("[data-foot-status]").forEach((el) => {
      el.textContent = s.online ? "Ally is online" : "Ally is offline";
    });
  }, 10000);
})();

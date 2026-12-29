/* Shared home / landing script. Also updates footer status on every page. */
(function () {
  AllyWeb.start(function (s) {
    document.querySelectorAll("[data-foot-status]").forEach((el) => {
      el.textContent = s.online ? "Ally is online" : "Ally is offline";
    });
    const p = document.getElementById("chatPrompt");
    if (p && s.display_name) p.textContent = "@" + s.display_name + " why is the sky blue?";
    const b = document.getElementById("chatBotName");
    if (b) b.textContent = s.display_name || s.name || "Ally";
    const cmd = document.getElementById("chatCmd");
    if (cmd) cmd.textContent = (s.prefix || "!") + "ban @Spammer spamming links";
    const model = document.querySelectorAll("[data-model]");
    model.forEach((el) => { if (s.model) el.textContent = s.model; });
  });
})();

"""Brains cog: the multi-provider AI status panel, live key tests and safety controls.

`!brains` renders a Components v2 card with one row per provider (Gemini,
ChatGPT, Anthropic, Groq, OpenRouter, Kimi) plus buttons to test keys,
refresh the panel and clear the response cache.
"""

from __future__ import annotations

import asyncio
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from ai_service import AIService
from brain.registry import PROVIDER_LABELS
from utils import (
    BRAND,
    CYAN,
    EMERALD,
    ROSE,
    VIOLET,
    error_embed,
    fancy_embed,
    info_embed,
    make_embed,
    success_embed,
    truncate,
    warn_embed,
)
from components import safe_send

MAX_TEST_SECONDS = 20.0


def _service(ctx: commands.Context) -> AIService | None:
    service = getattr(ctx.bot, "ai_service", None)
    return service if isinstance(service, AIService) else None


class BrainsPanelView(discord.ui.LayoutView):
    """v2 card listing every provider with health + action buttons."""

    def __init__(self, cog: "Brains", service: AIService, snapshot: dict[str, Any] | None = None) -> None:
        super().__init__(timeout=600)
        self.cog = cog
        self.service = service
        self.snapshot = snapshot or service.brain.snapshot()
        self._render()

    def _provider_line(self, name: str, info: dict[str, Any]) -> str:
        label = info.get("label") or PROVIDER_LABELS.get(name, name)
        keys = info.get("keys", 0)
        model = info.get("model") or "-"
        down = (self.snapshot.get("down") or {}).get(name, 0)
        if keys == 0:
            status = "➖ no keys"
        elif down > 0:
            status = f"⏳ cooling {int(down)}s"
        else:
            stats = (self.snapshot.get("providers") or {}).get(name) or {}
            fails = stats.get("failures", 0)
            status = "✅ healthy" if fails == 0 else f"⚠️ {fails} recent failure(s)"
        priority = info.get("priority")
        order = f"#{priority} " if priority else ""
        return f"{order}**{label}** — {keys} key(s) • `{truncate(str(model), 34)}` • {status}"

    def _render(self, extra: str = "") -> None:
        self.clear_items()
        snapshot = self.snapshot
        totals = snapshot.get("totals") or {}
        configured = snapshot.get("configured") or {}
        names = sorted(configured, key=lambda n: (configured[n].get("priority") or 99))
        lines = [self._provider_line(name, configured[name]) for name in names] or ["*No providers configured — fill brains.txt or ai.txt*"]
        cache = snapshot.get("cache") or {}
        body = "\n".join(lines)
        footer_line = (
            f"{E.CHART if hasattr(E, 'CHART') else '📊'} requests **{totals.get('requests', 0)}** • "
            f"success **{totals.get('success', 0)}** • quota hits **{totals.get('quota_hits', 0)}** • "
            f"cache {cache.get('hits', 0)} hit(s) • memory users {snapshot.get('memory_users', 0)} • "
            f"safety {'on' if snapshot.get('safety_enabled') else 'off'}"
        )
        children: list[Any] = [
            discord.ui.TextDisplay(f"## {E.BRAIN} Ally AI Brain — 6 providers"),
            discord.ui.TextDisplay(truncate(body, 3500)),
            discord.ui.Separator(),
        ]
        test_btn = discord.ui.Button(label="Test keys", emoji=E.TEST_TUBE, style=discord.ButtonStyle.primary)
        test_btn.callback = self._test
        refresh_btn = discord.ui.Button(label="Refresh", emoji=E.REFRESH, style=discord.ButtonStyle.secondary)
        refresh_btn.callback = self._refresh
        cache_btn = discord.ui.Button(label="Clear cache", emoji=E.TRASH if hasattr(E, "TRASH") else "🗑️", style=discord.ButtonStyle.secondary)
        cache_btn.callback = self._clear_cache
        children.append(discord.ui.ActionRow(test_btn, refresh_btn, cache_btn))
        children.append(discord.ui.TextDisplay(truncate(footer_line, 1000)))
        if extra:
            children.append(discord.ui.TextDisplay(truncate(extra, 1000)))
        self.add_item(discord.ui.Container(*children, accent_color=VIOLET))

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if interaction.user.guild_permissions.manage_guild:
            return True
        await interaction.response.send_message(f"{E.LOCK} Only moderators can manage the AI brain.", ephemeral=True)
        return False

    async def _test(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        await interaction.response.defer()
        result = await asyncio.wait_for(self.cog.test_all_providers(self.service), timeout=MAX_TEST_SECONDS + 5)
        self.snapshot = self.service.brain.snapshot()
        self._render(extra=result)
        try:
            await interaction.message.edit(view=self)
        except discord.HTTPException:
            pass

    async def _refresh(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        self.snapshot = self.service.brain.snapshot()
        self._render()
        await interaction.response.edit_message(view=self)

    async def _clear_cache(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        count = self.service.brain.cache.clear()
        await interaction.response.send_message(f"{E.TRASH if hasattr(E, 'TRASH') else '🗑️'} Cleared {count} cached response(s).", ephemeral=True)


class Brains(commands.Cog, name="Brains"):
    """Multi-provider AI brain status, key testing and output safety."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def test_all_providers(self, service: AIService) -> str:
        """Probe the first healthy key of every configured provider."""
        lines: list[str] = []
        for name in sorted(service.brain.providers):
            provider = service.brain.providers[name]
            if provider.key_count == 0:
                continue
            results = await service.brain.probe(name)
            ok = [r for r in results if r["ok"]]
            if ok:
                best = min(ok, key=lambda r: r.get("latency_ms", 10**9))
                lines.append(f"✅ {PROVIDER_LABELS.get(name, name)}: key #{best['key']} works ({best.get('latency_ms', '?')}ms)")
            else:
                first = results[0] if results else {"detail": "no keys"}
                lines.append(f"❌ {PROVIDER_LABELS.get(name, name)}: {truncate(str(first.get('detail', '')), 80)}")
        return "\n".join(lines) or "*No providers to test — add keys to brains.txt*"

    @commands.command(name="brains", help="Show the AI brain panel: providers, keys, health and stats.", usage="brains", aliases=["brainpanel"])
    async def brains(self, ctx: commands.Context) -> None:
        service = _service(ctx)
        if service is None or not service.has_brain:
            return await ctx.send(
                embed=warn_embed(
                    "No AI brain configured",
                    "Fill `brains.txt` (six providers) or `ai.txt` / `GEMINI_API_KEY`, then restart.",
                    footer="Ally Brains • Made by Neel Madanlal",
                )
            )
        view = BrainsPanelView(self, service)
        await safe_send(ctx, view, embed=make_embed(f"{E.BRAIN} AI Brain", "Live provider panel.", color=VIOLET))

    @commands.group(name="brain", help="AI brain management: test keys, models and safety.", usage="brain <test|models|safety>", invoke_without_command=True)
    async def brain_group(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=info_embed(
                "Brain commands",
                "`brain test <provider>` — live-test every key • `brain models` — model map • "
                "`brain safety <on|off|list|add|remove>` — output filtering (mods)",
                footer="Ally Brains",
            )
        )

    @brain_group.command(name="test", help="Live-test every key of one provider (mods).", usage="brain test <gemini|chatgpt|anthropic|groq|openrouter|kimi>")
    async def brain_test(self, ctx: commands.Context, provider: str) -> None:
        if not ctx.author.guild_permissions.manage_guild:
            return await ctx.send(embed=error_embed("Mods only", "You need **Manage Server** to test keys.", footer="Ally Brains"))
        service = _service(ctx)
        if service is None:
            return await ctx.send(embed=error_embed("No brain", "No AI keys are configured.", footer="Ally Brains"))
        provider = provider.strip().lower()
        aliases = {"gemini": "gemini", "google": "gemini", "chatgpt": "chatgpt", "openai": "chatgpt", "gpt": "chatgpt",
                   "anthropic": "anthropic", "claude": "anthropic", "groq": "groq",
                   "openrouter": "openrouter", "kimi": "kimi", "moonshot": "kimi"}
        canonical = aliases.get(provider)
        if canonical is None:
            return await ctx.send(embed=error_embed("Unknown provider", "Try `gemini`, `chatgpt`, `anthropic`, `groq`, `openrouter` or `kimi`.", footer="Ally Brains"))
        await ctx.send(embed=info_embed("Testing…", f"Probing every **{PROVIDER_LABELS.get(canonical, canonical)}** key — this makes tiny real API calls.", footer="Ally Brains"))
        results = await service.brain.probe(canonical)
        if not results:
            return await ctx.send(embed=warn_embed("No keys", f"No {canonical} keys configured.", footer="Ally Brains"))
        lines = []
        for row in results:
            mark = "✅" if row["ok"] else "❌"
            detail = f"{row.get('latency_ms', '?')}ms" if row["ok"] else truncate(str(row.get("detail", "")), 90)
            lines.append(f"{mark} key #{row['key']}: {detail}")
        await ctx.send(
            embed=fancy_embed(
                f"{E.TEST_TUBE} {PROVIDER_LABELS.get(canonical, canonical)} key test",
                "\n".join(lines),
                color=EMERALD if all(r["ok"] for r in results) else ROSE,
                badge=E.BRAIN,
                footer="Ally Brains • Made by Neel Madanlal",
            )
        )

    @brain_group.command(name="models", help="Show which model each provider uses.", usage="brain models")
    async def brain_models(self, ctx: commands.Context) -> None:
        service = _service(ctx)
        snapshot = service.brain.snapshot() if service else {"configured": {}}
        configured = snapshot.get("configured") or {}
        lines = [
            f"**{info.get('label', name)}** — `{info.get('model', '-')}` ({info.get('keys', 0)} key(s))"
            for name, info in sorted(configured.items(), key=lambda kv: kv[1].get("priority") or 99)
        ]
        await ctx.send(
            embed=info_embed(
                f"{E.BRAIN} Model map",
                "\n".join(lines) or "*Nothing configured*",
                footer="Gemini is pinned to gemini-3.1-flash-lite",
            )
        )

    @brain_group.command(name="safety", help="Output safety filter: on/off/list/add/remove (mods).", usage="brain safety <action>")
    async def brain_safety(self, ctx: commands.Context, action: str = "list", *, word: str = "") -> None:
        from brain import safety as safety_mod

        if action.lower() == "list":
            words = safety_mod.list_words()
            return await ctx.send(
                embed=info_embed(
                    f"{E.SHIELD} Safety filter",
                    f"Status: **{'enabled' if safety_mod.enabled() else 'disabled'}**\n"
                    f"Secrets are always redacted (API keys, tokens).\n"
                    f"Blocked words ({len(words)}): {', '.join(f'`{w}`' for w in words[:40]) or '*none*'}",
                    footer="Ally Brains • safety",
                )
            )
        if not ctx.author.guild_permissions.manage_guild:
            return await ctx.send(embed=error_embed("Mods only", "You need **Manage Server**.", footer="Ally Brains"))
        action = action.lower()
        if action == "on":
            safety_mod.set_enabled(True)
            return await ctx.send(embed=success_embed("Safety on", "Blocklist filtering enabled.", footer="Ally Brains"))
        if action == "off":
            safety_mod.set_enabled(False)
            return await ctx.send(embed=warn_embed("Safety off", "Blocklist filtering disabled (secret redaction still runs).", footer="Ally Brains"))
        if action == "add":
            if not word:
                return await ctx.send(embed=error_embed("Missing word", "Usage: `brain safety add <word>`", footer="Ally Brains"))
            added = safety_mod.add_word(word)
            return await ctx.send(
                embed=success_embed("Word added" if added else "Already blocked", f"`{word}`", footer="Ally Brains")
            )
        if action == "remove":
            if not word:
                return await ctx.send(embed=error_embed("Missing word", "Usage: `brain safety remove <word>`", footer="Ally Brains"))
            removed = safety_mod.remove_word(word)
            return await ctx.send(
                embed=success_embed("Word removed" if removed else "Not in list", f"`{word}`", footer="Ally Brains")
            )
        await ctx.send(embed=error_embed("Unknown action", "Use `on`, `off`, `list`, `add <word>` or `remove <word>`.", footer="Ally Brains"))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Brains(bot))
"""Custom help command: grouped overview, single command details and full paged reference."""

from __future__ import annotations

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, VIOLET, error_embed, make_embed, truncate

CATEGORY_ORDER = [
    ("AI", "AI & Tasks"),
    ("Moderation", "Moderation & Staff"),
    ("Community", "Community & Automation"),
    ("Music", "Music & Voice"),
    ("Utility", "Utility & Info"),
    ("Fun", "Fun & Games"),
    ("Other", "Other"),
]

COG_CATEGORY = {
    "AI": "AI",
    "AITasks": "AI",
    "AITools": "AI",
    "Ban": "Moderation",
    "Kick": "Moderation",
    "Timeout": "Moderation",
    "Warn": "Moderation",
    "Purge": "Moderation",
    "AutoMod": "Moderation",
    "ModPlus": "Moderation",
    "ModLog": "Moderation",
    "Welcome": "Community",
    "AutoResponder": "Community",
    "Poll": "Community",
    "Reminders": "Community",
    "ReactionRoles": "Community",
    "Giveaways": "Community",
    "Tickets": "Community",
    "Embed": "Community",
    "DM": "Community",
    "Roles": "Community",
    "Tags": "Community",
    "Starboard": "Community",
    "Leveling": "Community",
    "Community": "Community",
    "Utility": "Utility",
    "Help": "Utility",
    "ServerTools": "Utility",
    "Profile": "Utility",
    "Tools": "Utility",
    "Admin": "Utility",
    "Fun": "Fun",
    "FunPlus": "Fun",
    "Economy": "Fun",
    "Casino": "Fun",
    "Oracle": "Fun",
    "TicTacToe": "Fun",
    "AFK": "Community",
    "Verify": "Community",
    "Music": "Music",
    "Brains": "AI",
    "System": "Utility",
}

CATEGORY_ICON = {
    "AI": E.BRAIN,
    "Moderation": E.SHIELD,
    "Community": E.USERS,
    "Music": E.MUSIC,
    "Utility": E.TOOLS,
    "Fun": E.GAMEPAD,
    "Other": E.BOX,
}


class Help(commands.Cog, name="Help"):
    """Shows every command Ally knows."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _prefix(self, ctx: commands.Context) -> str:
        getter = getattr(self.bot, "guild_prefix", None)
        if callable(getter) and ctx.guild is not None:
            return getter(ctx.guild.id)
        return self.bot.prefix

    def _cogs_by_category(self) -> dict[str, list[tuple[str, commands.Cog]]]:
        grouped: dict[str, list[tuple[str, commands.Cog]]] = {}
        for name, cog in sorted(self.bot.cogs.items()):
            category = COG_CATEGORY.get(name, "Other")
            grouped.setdefault(category, []).append((name, cog))
        return grouped

    async def _send_command_help(self, ctx: commands.Context, command: commands.Command) -> None:
        prefix = self._prefix(ctx)
        mention = self.bot.user.mention if self.bot.user else "@Ally"
        aliases = ", ".join(f"`{prefix}{a}`" for a in command.aliases) or "None"
        fields = [
            (f"{E.TOOLS} Usage", f"`{prefix}{command.usage or command.qualified_name}`\nOr: `{mention} {command.usage or command.qualified_name}`", False),
            (f"{E.INFO} Aliases", aliases, True),
            (f"{E.FOLDER} Cog", command.cog_name or "None", True),
        ]
        if isinstance(command, commands.Group):
            subcommands = sorted(command.commands, key=lambda c: c.name)
            if subcommands:
                fields.append(
                    (
                        f"{E.LIST} Subcommands ({len(subcommands)})",
                        "\n".join(f"`{prefix}{c.qualified_name}` — {truncate(c.help or '', 80)}" for c in subcommands),
                        False,
                    )
                )
        embed = make_embed(
            f"{E.HELP} {prefix}{command.qualified_name}",
            command.help or "No description.",
            color=VIOLET,
            fields=fields,
            footer="Ally Help • <command> for details",
        )
        await ctx.send(embed=embed)

    async def _send_all(self, ctx: commands.Context) -> None:
        prefix = self._prefix(ctx)
        grouped = self._cogs_by_category()
        embeds: list[discord.Embed] = []
        for category, label in CATEGORY_ORDER:
            cogs = grouped.get(category)
            if not cogs:
                continue
            entries: list[tuple[str, str]] = []
            for cog_name, cog in cogs:
                for cmd in sorted(cog.get_commands(), key=lambda c: c.name):
                    if cmd.hidden:
                        continue
                    entries.append((f"{prefix}{cmd.qualified_name}", truncate(cmd.help or "No description.", 110)))
            chunks = [entries[i : i + 20] for i in range(0, len(entries), 20)] or [[]]
            for page, chunk in enumerate(chunks, start=1):
                icon = CATEGORY_ICON.get(category, E.BOX)
                embed = make_embed(
                    f"{icon} {label}" + (f" • page {page}/{len(chunks)}" if len(chunks) > 1 else ""),
                    f"All commands in the **{label}** category. Mention `@Ally <command>` works too.",
                    color=BRAND if page % 2 else VIOLET,
                    fields=[(f"`{usage}`", desc, False) for usage, desc in chunk] or [("Empty", "No commands.", False)],
                    footer=f"Ally Help • {prefix}help <command> for details",
                )
                embeds.append(embed)
        for start in range(0, len(embeds), 10):
            await ctx.send(embeds=embeds[start : start + 10])

    @commands.command(name="help", help="Show help — overview, a command, or everything (help all).", usage="help [command|all]")
    async def help(self, ctx: commands.Context, *, command_name: str | None = None) -> None:
        if command_name:
            name = command_name.strip()
            if name.lower() == "all":
                return await self._send_all(ctx)
            command = self.bot.get_command(name.lstrip(self._prefix(ctx)))
            if command is None:
                return await ctx.send(
                    embed=error_embed(
                        "Unknown command",
                        f"No command named `{name}`. Try `{self._prefix(ctx)}help` or `{self._prefix(ctx)}help all`.",
                    )
                )
            return await self._send_command_help(ctx, command)

        prefix = self._prefix(ctx)
        mention = self.bot.user.mention if self.bot.user else "@Ally"
        total = len(getattr(self.bot, "all_commands_flat", lambda: list(self.bot.commands))())
        embed = make_embed(
            f"{E.HELP} Ally Help",
            f"**{total} commands** across **{len(self.bot.cogs)} cogs**.\n"
            f"Prefix: `{prefix}` (or per-server custom) • Mention: `{mention} <command>`\n"
            f"AI model: `{self.bot.model}`",
            color=BRAND,
            thumbnail=self.bot.user.display_avatar if self.bot.user else None,
        )
        grouped = self._cogs_by_category()
        for category, label in CATEGORY_ORDER:
            cogs = grouped.get(category)
            if not cogs:
                continue
            names: list[str] = []
            count = 0
            for _cog_name, cog in cogs:
                for cmd in sorted(cog.get_commands(), key=lambda c: c.name):
                    if cmd.hidden:
                        continue
                    names.append(f"`{prefix}{cmd.qualified_name}`")
                    count += 1
            value = truncate(" ".join(names), 1024)
            embed.add_field(name=f"{CATEGORY_ICON.get(category, E.BOX)} {label} ({count})", value=value or "None", inline=False)
        embed.add_field(
            name=f"{E.BRAIN} AI quick start",
            value=(
                f"`{mention} <question>` — chat with Ally\n"
                f"`{mention} <command>` — run any command by mention\n"
                f"`{mention} task <request>` — AI plans & runs a server task\n"
                f"`{prefix}help <command>` • `{prefix}help all` for every command"
            ),
            inline=False,
        )
        embed.set_footer(text=f"Ally Help • {self.bot.version if hasattr(self.bot, 'version') else ''}".strip(" •"))
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Help(bot))

"""Custom help command with grouped, styled pages."""

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed


class Help(commands.Cog, name="Help"):
    """Shows every command Ally knows."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="help", help="Show this help message.", usage="help [command]")
    async def help(self, ctx: commands.Context, *, command_name: str | None = None) -> None:
        if command_name:
            command = self.bot.get_command(command_name)
            if command is None:
                return await ctx.send(embed=error_embed("Unknown command", f"No command named `{command_name}`."))
            embed = make_embed(
                f"{E.HELP} {self.bot.prefix}{command.qualified_name}",
                command.help or "No description.",
                color=BRAND,
                fields=[
                    (f"{E.TOOLS} Usage", f"`{self.bot.prefix}{command.usage or command.qualified_name}`", False),
                    (f"{E.INFO} Aliases", ", ".join(f"`{a}`" for a in command.aliases) or "None", False),
                ]
                + (
                    [(f"{E.LIST} Subcommands", "\n".join(f"`{self.bot.prefix}{c.qualified_name}` — {c.help or ''}" for c in command.commands), False)]
                    if isinstance(command, commands.Group)
                    else []
                ),
                footer="Ally Help • <command> for details",
            )
            return await ctx.send(embed=embed)

        embed = make_embed(
            f"{E.HELP} Ally Help",
            f"Use `{self.bot.prefix}help <command>` for details.\nPrefix: `{self.bot.prefix}` • AI model: `{self.bot.model}`",
            color=BRAND,
            thumbnail=self.bot.user.display_avatar if self.bot.user else None,
        )
        for cog_name, cog in sorted(self.bot.cogs.items()):
            if cog_name in {"Help", "AI"}:
                continue
            lines = []
            for cmd in cog.get_commands():
                if cmd.hidden:
                    continue
                short = (cmd.help or "").split("\n")[0]
                lines.append(f"`{self.bot.prefix}{cmd.qualified_name}` — {short}")
            if lines:
                embed.add_field(name=f"• {cog_name}", value="\n".join(lines)[:1024], inline=False)

        embed.add_field(
            name="• AI Chat",
            value=f"Mention me or reply to my message to ask anything.\n`{self.bot.prefix}ask <question>` — ask directly.",
            inline=False,
        )
        embed.set_footer(text="Ally • built for your server")
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Help(bot))

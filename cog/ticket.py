"""Ticket system: support panel with a button that opens private channels."""

import asyncio
import json
import os

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "tickets.json")


def _load() -> dict:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


class TicketPanelView(discord.ui.View):
    def __init__(self, cog: "Tickets") -> None:
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Open ticket", emoji=E.TICKET, style=discord.ButtonStyle.primary, custom_id="ticket_open")
    async def open_ticket(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self.cog.open_ticket(interaction)


class TicketCloseView(discord.ui.View):
    def __init__(self, cog: "Tickets") -> None:
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Close ticket", emoji=E.LOCK, style=discord.ButtonStyle.danger, custom_id="ticket_close")
    async def close_ticket(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self.cog.close_ticket(interaction)


class Tickets(commands.Cog, name="Tickets"):
    """Private support tickets with a one-click panel."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_load(self) -> None:
        self.bot.add_view(TicketPanelView(self))
        self.bot.add_view(TicketCloseView(self))

    def _config(self, guild_id: int) -> dict:
        return _load().get(str(guild_id), {})

    async def open_ticket(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message("Tickets only work in servers.", ephemeral=True)
        member = interaction.user
        channel_name = f"ticket-{member.name.lower()}"[:95]
        existing = discord.utils.get(guild.text_channels, name=channel_name)
        if existing is not None:
            return await interaction.response.send_message(
                embed=error_embed("Ticket already open", f"You already have a ticket: {existing.mention}"),
                ephemeral=True,
            )
        config = self._config(guild.id)
        support_role = guild.get_role(config["support_role"]) if config.get("support_role") else None
        category = guild.get_channel(config["category_id"]) if config.get("category_id") else None

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
        }
        if support_role is not None:
            overwrites[support_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        try:
            channel = await guild.create_text_channel(
                channel_name,
                overwrites=overwrites,
                category=category if isinstance(category, discord.CategoryChannel) else None,
                reason=f"Ticket opened by {member}",
            )
        except discord.Forbidden:
            return await interaction.response.send_message(
                embed=error_embed("Missing permission", "I can't create ticket channels."), ephemeral=True
            )

        mention = f"{member.mention}" + (f" • {support_role.mention}" if support_role else "")
        await channel.send(
            content=mention,
            embed=make_embed(
                f"{E.TICKET} Support ticket",
                f"Hey {member.mention}, describe your issue here and the team will help you soon.",
                color=BRAND,
                footer="Ally Tickets • click Close ticket when done",
            ),
            view=TicketCloseView(self),
        )
        await interaction.response.send_message(
            embed=success_embed("Ticket opened", f"Your ticket is ready: {channel.mention}"), ephemeral=True
        )

    async def close_ticket(self, interaction: discord.Interaction) -> None:
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            return await interaction.response.send_message("Use this in a ticket channel.", ephemeral=True)
        if not channel.name.startswith("ticket-"):
            return await interaction.response.send_message(
                embed=error_embed("Not a ticket", "This button only works inside a ticket channel."), ephemeral=True
            )
        await interaction.response.send_message(
            embed=make_embed(
                f"{E.LOCK} Ticket closed",
                f"Closed by {interaction.user.mention}. This channel will be deleted in 5 seconds.",
                color=BRAND,
                footer="Ally Tickets",
            )
        )
        asyncio.create_task(self._delete_later(channel, 5))

    async def _delete_later(self, channel: discord.TextChannel, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
            await channel.delete(reason="Ticket closed")
        except (discord.NotFound, discord.HTTPException):
            pass

    @commands.group(name="ticket", help="Set up and manage support tickets.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def ticket(self, ctx: commands.Context) -> None:
        config = self._config(ctx.guild.id)
        support = ctx.guild.get_role(config["support_role"]) if config.get("support_role") else None
        category = ctx.guild.get_channel(config["category_id"]) if config.get("category_id") else None
        embed = make_embed(
            f"{E.TICKET} Ticket settings",
            f"**Support role:** {support.mention if support else 'Not set'}\n"
            f"**Category:** {category.name if category else 'Default'}",
            color=BRAND,
            fields=[
                ("Commands", "`ticket setup [#channel]`\n`ticket support <role>`\n`ticket category <category>`\n`ticket close`", False),
            ],
            footer="Ally Tickets",
        )
        await ctx.send(embed=embed)

    @ticket.command(name="setup", help="Send the ticket panel.", usage="ticket setup [#channel]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def setup(self, ctx: commands.Context, channel: discord.TextChannel | None = None) -> None:
        channel = channel or ctx.channel
        panel = make_embed(
            f"{E.TICKET} Need help?",
            "Click the button below to open a private ticket with our support team.",
            color=BRAND,
            fields=[(f"{E.SHIELD} Support", "A private channel will be created just for you.", False)],
            footer="Ally Tickets",
        )
        await channel.send(embed=panel, view=TicketPanelView(self))
        await ctx.send(embed=success_embed("Ticket panel sent", f"Panel is now in {channel.mention}."))

    @ticket.command(name="support", help="Set the support role for tickets.", usage="ticket support <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def support(self, ctx: commands.Context, role: discord.Role) -> None:
        data = _load()
        data.setdefault(str(ctx.guild.id), {})["support_role"] = role.id
        _save(data)
        await ctx.send(embed=success_embed("Support role set", f"Tickets will ping {role.mention}."))

    @ticket.command(name="category", help="Set the category for new tickets.", usage="ticket category <category>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def category(self, ctx: commands.Context, category: discord.CategoryChannel) -> None:
        data = _load()
        data.setdefault(str(ctx.guild.id), {})["category_id"] = category.id
        _save(data)
        await ctx.send(embed=success_embed("Category set", f"New tickets will be created in **{category.name}**."))

    @ticket.command(name="close", help="Close the current ticket channel.", usage="ticket close")
    @commands.guild_only()
    async def close(self, ctx: commands.Context) -> None:
        if not ctx.channel.name.startswith("ticket-") and not ctx.author.guild_permissions.manage_channels:
            return await ctx.send(embed=error_embed("Not a ticket", "Use this inside a ticket channel."))
        await ctx.send(
            embed=make_embed(
                f"{E.LOCK} Ticket closed",
                f"Closed by {ctx.author.mention}. This channel will be deleted in 5 seconds.",
                color=BRAND,
                footer="Ally Tickets",
            )
        )
        asyncio.create_task(self._delete_later(ctx.channel, 5))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Tickets(bot))

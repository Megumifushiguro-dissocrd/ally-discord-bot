"""Verify cog: button-based human verification panels (Components v2).

Staff set a role once; members click a single button to get it. The panel is a
v2 Container with a real Button, role checks and hierarchy safety included.
"""

from __future__ import annotations

from typing import Any

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import BRAND, EMERALD, ROSE, error_embed, fancy_embed, info_embed, success_embed, warn_embed
from components import safe_send

VERIFY_KEY = "verify"


def _store() -> dict[str, Any]:
    data = load_json(VERIFY_KEY, {})
    return data if isinstance(data, dict) else {}


def _config(guild_id: int) -> dict[str, Any]:
    return _store().get(str(guild_id)) or {}


def _save(guild_id: int, config: dict[str, Any]) -> None:
    store = _store()
    store[str(guild_id)] = config
    save_json(VERIFY_KEY, store)


class VerifyButtonView(discord.ui.LayoutView):
    """The v2 verification panel: one container, one big button."""

    def __init__(self, guild: discord.Guild, role_id: int) -> None:
        super().__init__(timeout=None)  # persistent panel
        self.guild = guild
        self.role_id = role_id

        verify = discord.ui.Button(label="Verify me", emoji=E.TICK, style=discord.ButtonStyle.success)
        verify.callback = self._verify
        role = guild.get_role(role_id)
        role_name = role.name if role else "the member role"
        children: list[Any] = [
            discord.ui.TextDisplay(f"## {E.SHIELD} Verify to unlock #{role_name if role else 'access'}"),
            discord.ui.TextDisplay(
                "Click the button below to prove you're not a bot and receive "
                f"**{role.mention if role else 'the member role'}**.\n"
                "One click — no codes, no waiting."
            ),
            discord.ui.Separator(),
            discord.ui.ActionRow(verify),
        ]
        self.add_item(discord.ui.Container(*children, accent_color=EMERALD))

    async def _verify(self, interaction: discord.Interaction) -> None:
        member = interaction.user
        if not isinstance(member, discord.Member):
            await interaction.response.send_message("This only works inside the server.", ephemeral=True)
            return
        role = self.guild.get_role(self.role_id)
        if role is None:
            await interaction.response.send_message(
                f"{E.CROSS_MARK} The verify role no longer exists — please tell a moderator.", ephemeral=True
            )
            return
        me = self.guild.me
        if role >= me.top_role:
            await interaction.response.send_message(
                f"{E.LOCK} I can't assign that role — it's above mine. Move my role higher.", ephemeral=True
            )
            return
        if role in member.roles:
            await interaction.response.send_message(f"{E.TICK} You're already verified — enjoy!", ephemeral=True)
            return
        if not me.guild_permissions.manage_roles:
            await interaction.response.send_message(
                f"{E.LOCK} I'm missing the **Manage Roles** permission.", ephemeral=True
            )
            return
        try:
            await member.add_roles(role, reason="Button verification")
        except discord.Forbidden:
            await interaction.response.send_message(f"{E.LOCK} I can't assign that role (permissions/hierarchy).", ephemeral=True)
            return
        except discord.HTTPException as exc:
            await interaction.response.send_message(f"{E.CROSS_MARK} Role assignment failed: {str(exc)[:120]}", ephemeral=True)
            return
        await interaction.response.send_message(
            f"{E.PARTY} Welcome, {member.mention}! You're verified — {role.mention} is yours.", ephemeral=True
        )


class Verify(commands.Cog, name="Verify"):
    """Button verification panels for new members."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.group(name="verify", help="Set up button verification.", usage="verify <setup|resend|status|disable>", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def verify(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=info_embed(
                "Verify commands",
                "`verify setup <role> [#channel]` — post the button panel • "
                "`verify resend` — repost it • `verify status` • `verify disable`",
                footer="Ally Verify",
            )
        )

    @verify.command(name="setup", help="Create the verification panel for a role.", usage="verify setup <role> [#channel]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def verify_setup(self, ctx: commands.Context, role: discord.Role, channel: discord.TextChannel | None = None) -> None:
        target = channel or ctx.channel
        me = ctx.guild.me
        if role >= me.top_role:
            return await ctx.send(embed=error_embed("Role too high", "Move that role below mine first.", footer="Ally Verify"))
        if not me.guild_permissions.manage_roles:
            return await ctx.send(embed=error_embed("Missing permission", "I need **Manage Roles**.", footer="Ally Verify"))
        view = VerifyButtonView(ctx.guild, role.id)
        message = await safe_send(
            target,
            view,
            embed=fancy_embed(
                f"{E.SHIELD} Verification",
                f"Click the button to receive **{role.mention}**.",
                color=EMERALD,
                badge=E.TICK,
                footer="Ally Verify • Made by Neel Madanlal",
            ),
        )
        _save(ctx.guild.id, {"role_id": role.id, "channel_id": target.id, "message_id": message.id})
        await ctx.send(
            embed=success_embed(
                "Panel posted",
                f"Verification panel for {role.mention} is live in {target.mention}.",
                footer="Ally Verify",
            )
        )

    @verify.command(name="resend", help="Repost the verification panel.", usage="verify resend")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def verify_resend(self, ctx: commands.Context) -> None:
        config = _config(ctx.guild.id)
        role_id = config.get("role_id")
        role = ctx.guild.get_role(int(role_id)) if role_id else None
        if role is None:
            return await ctx.send(embed=warn_embed("No panel", "Run `verify setup <role>` first.", footer="Ally Verify"))
        view = VerifyButtonView(ctx.guild, role.id)
        await safe_send(
            ctx.channel,
            view,
            embed=fancy_embed(
                f"{E.SHIELD} Verification",
                f"Click the button to receive **{role.mention}**.",
                color=EMERALD,
                badge=E.TICK,
                footer="Ally Verify",
            ),
        )
        await ctx.send(embed=success_embed("Panel reposted", "Fresh verification buttons are above.", footer="Ally Verify"))

    @verify.command(name="status", help="Show the verification configuration.", usage="verify status")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def verify_status(self, ctx: commands.Context) -> None:
        config = _config(ctx.guild.id)
        if not config:
            return await ctx.send(embed=info_embed("Not configured", "Use `verify setup <role>`.", footer="Ally Verify"))
        role = ctx.guild.get_role(int(config.get("role_id", 0)))
        channel = ctx.guild.get_channel(int(config.get("channel_id", 0)))
        await ctx.send(
            embed=info_embed(
                "Verification status",
                f"Role: {role.mention if role else '*deleted*'}\nChannel: {channel.mention if channel else '*deleted*'}",
                footer="Ally Verify",
            )
        )

    @verify.command(name="disable", help="Remove the verification configuration.", usage="verify disable")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def verify_disable(self, ctx: commands.Context) -> None:
        store = _store()
        store.pop(str(ctx.guild.id), None)
        save_json(VERIFY_KEY, store)
        await ctx.send(embed=success_embed("Disabled", "Config cleared (existing panels keep working until the role changes).", footer="Ally Verify"))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Verify(bot))
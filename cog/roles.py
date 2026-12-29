"""Role management: add, remove and inspect roles."""

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, error_embed, make_embed, success_embed


class Roles(commands.Cog, name="Roles"):
    """Give and remove roles with hierarchy checks."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _role_problem(self, ctx: commands.Context, member: discord.Member, role: discord.Role) -> str | None:
        if role.is_default():
            return "You can't assign the `@everyone` role."
        if role.managed:
            return "That role is managed by an integration and can't be given manually."
        if role >= ctx.guild.me.top_role:
            return f"My highest role is not above **{role.name}**."
        author = ctx.author
        if isinstance(author, discord.Member) and author.id != ctx.guild.owner_id and author.top_role <= role:
            return f"Your highest role is not above **{role.name}**."
        if author.id != ctx.guild.owner_id:
            if member.id == ctx.guild.owner_id:
                return "You can't change the server owner's roles."
            if isinstance(author, discord.Member) and author.top_role <= member.top_role and author.id != member.id:
                return f"Your highest role is not above **{member.top_role.name}**."
        return None

    @commands.group(name="role", help="Manage roles.", invoke_without_command=True)
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    async def role(self, ctx: commands.Context) -> None:
        embed = make_embed(
            f"{E.ROLE} Role management",
            "Add, remove or inspect roles.",
            color=BRAND,
            fields=[
                ("Commands", "`role add <member> <role>`\n`role remove <member> <role>`\n`role info <role>`", False),
            ],
            footer="Ally Roles",
        )
        await ctx.send(embed=embed)

    @role.command(name="add", help="Add a role to a member.", usage="role add <member> <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def role_add(self, ctx: commands.Context, member: discord.Member, *, role: discord.Role) -> None:
        problem = self._role_problem(ctx, member, role)
        if problem:
            return await ctx.send(embed=error_embed("Can't add role", problem))
        if role in member.roles:
            return await ctx.send(embed=error_embed("Already has role", f"**{member}** already has {role.mention}."))
        try:
            await member.add_roles(role, reason=f"{ctx.author} ({ctx.author.id}): role add")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't assign {role.mention}."))
        await ctx.send(
            embed=success_embed(
                "Role added",
                f"Gave {role.mention} to **{member}**.",
                fields=[(f"{E.MEMBER} Member", f"{member.mention} (`{member.id}`)", False)],
                thumbnail=member.display_avatar,
            )
        )

    @role.command(name="remove", help="Remove a role from a member.", usage="role remove <member> <role>")
    @commands.guild_only()
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def role_remove(self, ctx: commands.Context, member: discord.Member, *, role: discord.Role) -> None:
        problem = self._role_problem(ctx, member, role)
        if problem:
            return await ctx.send(embed=error_embed("Can't remove role", problem))
        if role not in member.roles:
            return await ctx.send(embed=error_embed("Doesn't have role", f"**{member}** doesn't have {role.mention}."))
        try:
            await member.remove_roles(role, reason=f"{ctx.author} ({ctx.author.id}): role remove")
        except discord.Forbidden:
            return await ctx.send(embed=error_embed("Missing permission", f"I can't remove {role.mention}."))
        await ctx.send(
            embed=success_embed(
                "Role removed",
                f"Removed {role.mention} from **{member}**.",
                fields=[(f"{E.MEMBER} Member", f"{member.mention} (`{member.id}`)", False)],
                thumbnail=member.display_avatar,
            )
        )

    @role.command(name="info", help="Show information about a role.", usage="role info <role>")
    @commands.guild_only()
    async def role_info(self, ctx: commands.Context, *, role: discord.Role) -> None:
        members = sum(1 for m in ctx.guild.members if role in m.roles)
        embed = make_embed(
            f"{E.ROLE} Role info — {role.name}",
            color=role.color.value or BRAND,
            fields=[
                (f"{E.LIST} Name", role.name, True),
                ("ID", f"`{role.id}`", True),
                (f"{E.USERS} Members", f"`{members}`", True),
                (f"{E.CROWN} Position", f"`{role.position}`", True),
                (f"{E.CHECK} Displayed separately", "Yes" if role.hoist else "No", True),
                (f"{E.MENTION} Mentionable", "Yes" if role.mentionable else "No", True),
                (f"{E.CLOCK} Created", discord.utils.format_dt(role.created_at, "R"), False),
            ],
            footer="Ally Roles • role info",
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Roles(bot))

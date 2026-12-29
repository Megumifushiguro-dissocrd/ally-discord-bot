"""Tic-Tac-Toe: a full 3x3 button game built on Components v2 views."""

from __future__ import annotations

import random
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from utils import BRAND, CYAN, EMERALD, ROSE, error_embed, fancy_embed, info_embed, success_embed

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
EMPTY = "⬜"


def winner_of(board: list[str | None]) -> str | None:
    for a, b, c in LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return None


def board_text(board: list[str | None], marks: dict[str, str]) -> str:
    x_mark = marks.get("X", "❌")
    o_mark = marks.get("O", "⭕")
    rows = []
    for row in range(3):
        cells = []
        for col in range(3):
            value = board[row * 3 + col]
            if value == "X":
                cells.append(x_mark)
            elif value == "O":
                cells.append(o_mark)
            else:
                cells.append(EMPTY)
        rows.append(" ".join(cells))
    return "\n".join(rows)


class TicTacToeView(discord.ui.LayoutView):
    """One game board: status text + 3x3 button grid + end-game actions."""

    def __init__(self, cog: "TicTacToe", channel: discord.TextChannel, players: dict[int, discord.Member], marks: dict[str, str] | None = None) -> None:
        super().__init__(timeout=600)
        self.cog = cog
        self.channel = channel
        self.players = dict(players)  # user_id -> Member (max 2)
        self.marks = marks or {}
        if not self.marks:
            ids = list(self.players)
            self.marks = {ids[0]: "X", ids[1]: "O"} if len(ids) == 2 else {}
        self.board: list[str | None] = [None] * 9
        self.turn_id = next(iter(self.players), 0)
        self.finished = False
        self.result = ""
        self._render()

    # ---- rendering -------------------------------------------------------------------
    def _mark_for(self, user_id: int) -> str:
        return self.marks.get(str(user_id), self.marks.get(user_id, "?"))

    def _turn_member(self) -> discord.Member | None:
        return self.players.get(self.turn_id)

    def _render(self, note: str = "") -> None:
        self.clear_items()
        turn_member = self._turn_member()
        if self.finished:
            status = self.result
        else:
            status = f"{self._mark_for(self.turn_id)} **{turn_member.display_name if turn_member else '?'}**'s turn"
        grid_marks = {"X": E.X_MARK, "O": E.O_MARK}
        children: list[Any] = [
            discord.ui.TextDisplay(f"## {E.GAMEPAD} Tic-Tac-Toe"),
            discord.ui.TextDisplay(f"```\n{board_text(self.board, grid_marks)}\n```"),
            discord.ui.TextDisplay(status),
        ]
        if note:
            children.append(discord.ui.TextDisplay(note))
        if self.finished:
            rematch = discord.ui.Button(label="Rematch", emoji=E.REFRESH, style=discord.ButtonStyle.success)
            rematch.callback = self._rematch
            close = discord.ui.Button(label="Close", emoji=E.CROSS_MARK, style=discord.ButtonStyle.danger)
            close.callback = self._close
            children.append(discord.ui.Separator())
            children.append(discord.ui.ActionRow(rematch, close))
            self.add_item(discord.ui.Container(*children, accent_color=CYAN))
            return

        buttons: list[discord.ui.Item] = []
        for index in range(9):
            value = self.board[index]
            if value is None:
                btn = discord.ui.Button(label=str(index + 1), style=discord.ButtonStyle.secondary)
                btn.callback = self._make_callback(index)
            else:
                btn = discord.ui.Button(
                    label=E.X_MARK if value == "X" else E.O_MARK,
                    style=discord.ButtonStyle.secondary,
                    disabled=True,
                )
            buttons.append(btn)
        rows = [discord.ui.ActionRow(*buttons[i : i + 3]) for i in (0, 3, 6)]
        children.append(discord.ui.Separator())
        children.extend(rows)
        self.add_item(discord.ui.Container(*children, accent_color=BRAND))

    def _make_callback(self, index: int):
        async def callback(interaction: discord.Interaction) -> None:
            if self.finished:
                await interaction.response.send_message("This game is over — hit Rematch!", ephemeral=True)
                return
            member = interaction.user
            if member.id not in self.players:
                await interaction.response.send_message("You're not in this game.", ephemeral=True)
                return
            if member.id != self.turn_id:
                await interaction.response.send_message("It's not your turn!", ephemeral=True)
                return
            if self.board[index] is not None:
                await interaction.response.send_message("That square is taken.", ephemeral=True)
                return
            self.board[index] = self._mark_for(member.id)
            win = winner_of(self.board)
            if win:
                self.finished = True
                winner = next(uid for uid, mark in ((uid, self._mark_for(uid)) for uid in self.players) if mark == win)
                self.result = f"{E.TROPHY} **{self.players[winner].display_name}** wins with {self._mark_for(winner)}!"
                self.cog.games.pop((interaction.channel.id if interaction.channel else 0), None)
                await interaction.response.defer()
                self._render()
                await self._sync(interaction)
                return
            if all(cell is not None for cell in self.board):
                self.finished = True
                self.result = f"{E.HANDSHAKE} It's a draw!"
                self.cog.games.pop((interaction.channel.id if interaction.channel else 0), None)
                await interaction.response.defer()
                self._render()
                await self._sync(interaction)
                return
            self.turn_id = next(uid for uid in self.players if uid != self.turn_id)
            await interaction.response.defer()
            self._render()
            await self._sync(interaction)

        return callback

    async def _sync(self, interaction: discord.Interaction) -> None:
        """Re-render the same message with the updated board."""
        try:
            if interaction.response.is_done():
                await interaction.message.edit(view=self)
            else:
                await interaction.response.edit_message(view=self)
        except discord.HTTPException:
            pass

    async def _rematch(self, interaction: discord.Interaction) -> None:
        if not self.players:
            await interaction.response.send_message("No players left to rematch.", ephemeral=True)
            return
        ids = list(self.players)
        swapped = {ids[1]: "X", ids[0]: "O"} if len(ids) == 2 else self.marks
        fresh = TicTacToeView(self.cog, self.channel, self.players, marks=swapped)
        self.cog.games[self.channel.id] = fresh
        await interaction.response.edit_message(view=fresh)

    async def _close(self, interaction: discord.Interaction) -> None:
        self.finished = True
        self.cog.games.pop(self.channel.id, None)
        await interaction.response.edit_message(content=f"{E.CROSS_MARK} Game closed.", view=None)

    async def on_timeout(self) -> None:
        if not self.finished:
            self.finished = True
            self.result = f"{E.CLOCK} Game timed out."
            self.cog.games.pop(self.channel.id, None)
            try:
                await self.message.edit(view=None)  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                pass


class TicTacToe(commands.Cog, name="TicTacToe"):
    """Channel-wide tic-tac-toe with real buttons."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.games: dict[int, TicTacToeView] = {}  # channel_id -> active game

    @commands.command(name="ttt", help="Play tic-tac-toe against another member.", usage="ttt <member> [x|o]", aliases=["tictactoe"])
    @commands.guild_only()
    async def ttt(self, ctx: commands.Context, opponent: discord.Member, side: str = "x") -> None:
        if opponent.bot:
            return await ctx.send(embed=error_embed("No bots", "Challenge a human!"))
        if opponent.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Solo play", "Pick someone else — or enjoy `!achievement` instead."))
        existing = self.games.get(ctx.channel.id)
        if existing is not None and not existing.finished:
            return await ctx.send(
                embed=error_embed("Game in progress", f"A game is already running here — {existing._turn_member().display_name if existing._turn_member() else 'someone'} is thinking…", footer="Ally TicTacToe")
            )
        side = side.lower()
        if side not in ("x", "o"):
            return await ctx.send(embed=error_embed("Invalid side", "Choose `x` or `o`."))
        players = {ctx.author.id: ctx.author, opponent.id: opponent}
        if side == "x":
            marks = {str(ctx.author.id): "X", str(opponent.id): "O"}
        else:
            marks = {str(opponent.id): "X", str(ctx.author.id): "O"}
        game = TicTacToeView(self, ctx.channel, players, marks=marks)
        self.games[ctx.channel.id] = game
        message = await ctx.send(view=game)
        game.message = message  # type: ignore[attr-defined]
        await ctx.send(
            embed=info_embed(
                "Game on!",
                f"{E.X_MARK if side == 'x' else E.O_MARK} **{ctx.author.display_name}** plays {side.upper()} • "
                f"**{opponent.display_name}** plays {'O' if side == 'x' else 'X'}\nTap the numbered buttons — 600s per move.",
                footer="Ally TicTacToe • Made by Neel Madanlal",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(TicTacToe(bot))
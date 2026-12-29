"""Casino: interactive blackjack, roulette and a fortune wheel.

All bets play with the server economy wallet (see cog/economy.py).
"""

from __future__ import annotations

import random
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from cog.economy import credit, debit, get_account, set_field
from utils import (
    AMBER,
    BRAND,
    EMERALD,
    GOLD,
    ROSE,
    error_embed,
    fancy_embed,
    humanize_number,
    stat_fields,
)

MIN_BET = 100
MAX_BET = 5000
WHEEL_MIN = 50

RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
RED_NUMBERS = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
WHEEL_SEGMENTS = [0, 0.5, 1, 1.5, 0.5, 2, 0.25, 1]


def _new_deck() -> list[tuple[str, str]]:
    deck = [(rank, suit) for suit in E.CARD_SUITS for rank in RANKS]
    random.shuffle(deck)
    return deck


def _hand_value(hand: list[tuple[str, str]]) -> int:
    total = 0
    aces = 0
    for rank, _ in hand:
        if rank == "A":
            aces += 1
            total += 11
        elif rank in ("K", "Q", "J", "10"):
            total += 10
        else:
            total += int(rank)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def _hand_str(hand: list[tuple[str, str]]) -> str:
    return " ".join(f"{rank}{suit}" for rank, suit in hand)


def _coins(amount: int) -> str:
    return f"{E.COIN} **{humanize_number(amount)}**"


class BlackjackView(discord.ui.View):
    """Hit / Stand / Double buttons for one blackjack hand."""

    def __init__(self, cog: "Casino", ctx: commands.Context, bet: int, deck: list[tuple[str, str]],
                 player: list[tuple[str, str]], dealer: list[tuple[str, str]]) -> None:
        super().__init__(timeout=180)
        self.cog = cog
        self.ctx = ctx
        self.bet = bet
        self.total_bet = bet
        self.deck = deck
        self.player = player
        self.dealer = dealer
        self.resolved = False
        self.doubled = False

        self.hit_button = discord.ui.Button(label="Hit", style=discord.ButtonStyle.primary, emoji=E.CARD)
        self.stand_button = discord.ui.Button(label="Stand", style=discord.ButtonStyle.success, emoji=E.HAND)
        self.double_button = discord.ui.Button(label="Double", style=discord.ButtonStyle.danger, emoji=E.LIGHTNING)
        self.hit_button.callback = self._hit
        self.stand_button.callback = self._stand
        self.double_button.callback = self._double
        self.add_item(self.hit_button)
        self.add_item(self.stand_button)
        self.add_item(self.double_button)

    # ---- embeds -------------------------------------------------------------
    def _board_embed(self, show_dealer: bool = False, note: str = "") -> discord.Embed:
        dealer_line = _hand_str(self.dealer) if show_dealer else f"{self.dealer[0][0]}{self.dealer[0][1]}  {E.HELP}"
        dealer_value = _hand_value(self.dealer) if show_dealer else _hand_value([self.dealer[0]])
        desc = (
            f"**Your hand** ({_hand_value(self.player)}): {_hand_str(self.player)}\n"
            f"**Dealer** ({'?' if not show_dealer else dealer_value}): {dealer_line}\n\n"
            f"Bet: {_coins(self.total_bet)}"
        )
        if note:
            desc += f"\n\n{note}"
        return fancy_embed(
            "Blackjack",
            desc,
            color=BRAND,
            author=self.ctx.author,
            footer="Ally Casino • blackjack",
        )

    def _final_embed(self, title: str, note: str, color: int, badge: str) -> discord.Embed:
        return fancy_embed(
            title,
            f"{note}\n\n**Your hand** ({_hand_value(self.player)}): {_hand_str(self.player)}\n"
            f"**Dealer** ({_hand_value(self.dealer)}): {_hand_str(self.dealer)}\n\n"
            f"Total bet: {_coins(self.total_bet)}",
            color=color,
            badge=badge,
            author=self.ctx.author,
            footer="Ally Casino • blackjack",
        )

    # ---- game flow ------------------------------------------------------------
    async def _settle(self, outcome: str, note: str) -> None:
        """outcome: win | lose | push | blackjack"""
        self.resolved = True
        guild_id = self.ctx.guild.id if self.ctx.guild else 0
        user_id = self.ctx.author.id
        account = get_account(guild_id, user_id)
        stats = dict(account.get("casino", {}))
        stats["hands"] = int(stats.get("hands", 0)) + 1
        net = 0
        if outcome == "blackjack":
            payout = int(self.total_bet * 2.5)
            credit(guild_id, user_id, payout, earned=False)
            net = payout - self.total_bet
            stats["wins"] = int(stats.get("wins", 0)) + 1
        elif outcome == "win":
            payout = self.total_bet * 2
            credit(guild_id, user_id, payout, earned=False)
            net = payout - self.total_bet
            stats["wins"] = int(stats.get("wins", 0)) + 1
        elif outcome == "push":
            credit(guild_id, user_id, self.total_bet, earned=False)
        else:
            stats["losses"] = int(stats.get("losses", 0)) + 1
            net = -self.total_bet
        stats["net"] = int(stats.get("net", 0)) + net
        stats["best_win"] = max(int(stats.get("best_win", 0)), max(0, net))
        set_field(guild_id, user_id, "casino", stats)

        badges = {"win": E.COOL, "blackjack": E.COOL, "push": E.HANDSHAKE, "lose": E.CRY}
        colors = {"win": EMERALD, "blackjack": GOLD, "push": BRAND, "lose": ROSE}
        titles = {"win": "You win!", "blackjack": "Blackjack! 3:2", "push": "Push — bet returned", "lose": "You lose"}
        self.stop()
        if self.message is not None:
            try:
                await self.message.edit(embed=self._final_embed(titles[outcome], note, colors[outcome], badges[outcome]), view=None)
            except discord.HTTPException:
                pass

    async def _dealer_plays(self, outcome_note: str) -> None:
        while _hand_value(self.dealer) < 17:
            self.dealer.append(self.deck.pop())
        player_value = _hand_value(self.player)
        dealer_value = _hand_value(self.dealer)
        if dealer_value > 21:
            await self._settle("win", f"Dealer busts with {dealer_value}! {outcome_note}".strip())
        elif player_value > dealer_value:
            await self._settle("win", f"{player_value} beats {dealer_value}. {outcome_note}".strip())
        elif player_value == dealer_value:
            await self._settle("push", f"Both stand on {player_value}.")
        else:
            await self._settle("lose", f"{dealer_value} beats your {player_value}.")

    def _disable_buttons(self) -> None:
        for item in self.children:
            item.disabled = True

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("Only the player can use these buttons.", ephemeral=True)
            return False
        if self.resolved:
            await interaction.response.send_message("This hand is already finished.", ephemeral=True)
            return False
        return True

    async def _hit(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        self.player.append(self.deck.pop())
        value = _hand_value(self.player)
        if value > 21:
            self._disable_buttons()
            await self._settle("lose", f"Bust with {value}!")
            return
        if value == 21:
            self._disable_buttons()
            await interaction.response.edit_message(embed=self._board_embed(note="21 — standing for you…"))
            await self._dealer_plays("")
            return
        await interaction.response.edit_message(embed=self._board_embed())

    async def _stand(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        self._disable_buttons()
        await interaction.response.edit_message(embed=self._board_embed(show_dealer=True, note="Dealer plays…"))
        await self._dealer_plays("")

    async def _double(self, interaction: discord.Interaction) -> None:
        if not await self._guard(interaction):
            return
        if self.doubled or len(self.player) != 2:
            await interaction.response.send_message("You can only double on your first two cards.", ephemeral=True)
            return
        guild_id = self.ctx.guild.id if self.ctx.guild else 0
        if not debit(guild_id, self.ctx.author.id, self.bet):
            await interaction.response.send_message("Your wallet can't cover the double-down.", ephemeral=True)
            return
        self.doubled = True
        self.total_bet += self.bet
        self.player.append(self.deck.pop())
        self._disable_buttons()
        if _hand_value(self.player) > 21:
            await self._settle("lose", f"Bust with {_hand_value(self.player)} after doubling!")
            return
        await interaction.response.edit_message(embed=self._board_embed(show_dealer=True, note="Doubled — dealer plays…"))
        await self._dealer_plays("")

    async def on_timeout(self) -> None:
        if self.resolved:
            return
        self._disable_buttons()
        await self._dealer_plays("Timed out — auto-stand.")


class Casino(commands.Cog, name="Casino"):
    """Blackjack, roulette and the fortune wheel — all played with economy coins."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _stake_error(self, ctx: commands.Context, amount: int, minimum: int = MIN_BET) -> discord.Embed | None:
        account = get_account(ctx.guild.id if ctx.guild else 0, ctx.author.id)
        if amount < minimum:
            return error_embed("Bet too small", f"Minimum bet is {_coins(minimum)}.", footer="Ally Casino")
        if amount > MAX_BET:
            return error_embed("Bet too big", f"Maximum bet is {_coins(MAX_BET)}.", footer="Ally Casino")
        if amount > int(account["wallet"]):
            return error_embed(
                "Not enough coins",
                f"Your wallet has {_coins(int(account['wallet']))}. Earn more with `daily`, `work` or `crime`!",
                footer="Ally Casino",
            )
        return None

    @commands.command(name="blackjack", help="Play a hand of blackjack against the dealer (win pays 2:1, blackjack 3:2).", usage="blackjack <bet>")
    @commands.guild_only()
    async def blackjack(self, ctx: commands.Context, bet: int) -> None:
        embed = self._stake_error(ctx, bet)
        if embed:
            return await ctx.send(embed=embed)
        if not debit(ctx.guild.id, ctx.author.id, bet):
            return await ctx.send(embed=error_embed("Not enough coins", "Your wallet can't cover that bet.", footer="Ally Casino"))
        deck = _new_deck()
        player = [deck.pop(), deck.pop()]
        dealer = [deck.pop(), deck.pop()]
        view = BlackjackView(self, ctx, bet, deck, player, dealer)
        if _hand_value(player) == 21:
            view.message = await ctx.send(embed=view._board_embed(note="Natural 21!"))
            await view._settle("blackjack", "You hit 21 with the first two cards!")
            return
        view.message = await ctx.send(embed=view._board_embed(), view=view)

    @commands.command(name="roulette", help="Spin the roulette wheel: red/black, odd/even, green or a straight number.", usage="roulette <amount> <red|black|green|odd|even|0-36>")
    @commands.guild_only()
    async def roulette(self, ctx: commands.Context, amount: int, choice: str) -> None:
        embed = self._stake_error(ctx, amount)
        if embed:
            return await ctx.send(embed=embed)
        choice = choice.lower().strip()
        number: int | None = None
        if choice == "number":
            return await ctx.send(embed=error_embed("Pick a number", f"Usage: `{ctx.prefix}roulette {amount} number 17` (0–36).", footer="Ally Casino"))
        if choice.isdigit():
            number = int(choice)
            if not 0 <= number <= 36:
                return await ctx.send(embed=error_embed("Invalid number", "Roulette numbers go from 0 to 36.", footer="Ally Casino"))
            choice = "straight"
        if choice not in ("red", "black", "green", "odd", "even", "straight"):
            return await ctx.send(
                embed=error_embed("Invalid bet", "Choose `red`, `black`, `green`, `odd`, `even` or a number like `17`.", footer="Ally Casino")
            )
        if not debit(ctx.guild.id, ctx.author.id, amount):
            return await ctx.send(embed=error_embed("Not enough coins", "Your wallet can't cover that bet.", footer="Ally Casino"))

        result = random.randint(0, 36)
        color = E.WHEEL_GREEN if result == 0 else (E.WHEEL_RED if result in RED_NUMBERS else E.WHEEL_BLACK)
        if choice == "straight":
            won = result == number
            multiplier = 36
        elif choice == "green":
            won = result == 0
            multiplier = 36
        elif choice == "red":
            won = result in RED_NUMBERS
            multiplier = 2
        elif choice == "black":
            won = result != 0 and result not in RED_NUMBERS
            multiplier = 2
        elif choice == "odd":
            won = result != 0 and result % 2 == 1
            multiplier = 2
        else:
            won = result != 0 and result % 2 == 0
            multiplier = 2

        if won:
            payout = amount * multiplier
            credit(ctx.guild.id, ctx.author.id, payout, earned=False)
            await ctx.send(
                embed=fancy_embed(
                    "Roulette — you win!",
                    f"{color} **{result}** landed.\n\nYou collected {_coins(payout)} ({multiplier}x)!",
                    color=EMERALD,
                    badge=E.COOL,
                    author=ctx.author,
                    footer="Ally Casino • roulette",
                )
            )
            return
        await ctx.send(
            embed=fancy_embed(
                "Roulette — house wins",
                f"{color} **{result}** landed.\n\nYou lost {_coins(amount)}. Better luck next spin!",
                color=ROSE,
                badge=E.CRY,
                author=ctx.author,
                footer="Ally Casino • roulette",
            )
        )

    @commands.command(name="wheel", help="Spin the fortune wheel for a coin multiplier (0x – 2x).", usage="wheel <amount>")
    @commands.guild_only()
    async def wheel(self, ctx: commands.Context, amount: int) -> None:
        embed = self._stake_error(ctx, amount, minimum=WHEEL_MIN)
        if embed:
            return await ctx.send(embed=error_embed("Bet too small", f"Minimum bet is {_coins(WHEEL_MIN)}.", footer="Ally Casino"))
        if amount > int(get_account(ctx.guild.id, ctx.author.id)["wallet"]):
            return await ctx.send(embed=error_embed("Not enough coins", "Your wallet can't cover that spin.", footer="Ally Casino"))
        if not debit(ctx.guild.id, ctx.author.id, amount):
            return await ctx.send(embed=error_embed("Not enough coins", "Your wallet can't cover that spin.", footer="Ally Casino"))
        multiplier = random.choice(WHEEL_SEGMENTS)
        payout = int(amount * multiplier)
        if payout:
            credit(ctx.guild.id, ctx.author.id, payout, earned=False)
        if multiplier >= 2:
            badge, color, tone = E.COOL, GOLD, f"{E.WHEEL} The wheel lands on **{multiplier}x** — JACKPOT! You won {_coins(payout)}!"
        elif multiplier >= 1:
            badge, color, tone = E.STAR, EMERALD, f"{E.WHEEL} The wheel lands on **{multiplier}x** — you won {_coins(payout)}!"
        elif payout:
            badge, color, tone = E.WARN, AMBER, f"{E.WHEEL} The wheel lands on **{multiplier}x** — you got {_coins(payout)} back."
        else:
            badge, color, tone = E.CRY, ROSE, f"{E.WHEEL} The wheel lands on **0x** — the house eats your {_coins(amount)}!"
        await ctx.send(
            embed=fancy_embed("Fortune wheel", tone, color=color, badge=badge, author=ctx.author, footer="Ally Casino • wheel")
        )

    @commands.command(name="casinostats", help="Show casino win/loss statistics.", usage="casinostats [member]", aliases=["casino-stats"])
    @commands.guild_only()
    async def casinostats(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        target = member or ctx.author
        account = get_account(ctx.guild.id, target.id)
        stats: dict[str, Any] = account.get("casino", {})
        hands = int(stats.get("hands", 0))
        wins = int(stats.get("wins", 0))
        losses = int(stats.get("losses", 0))
        win_rate = f"{(wins / hands * 100):.0f}%" if hands else "–"
        net = int(stats.get("net", 0))
        await ctx.send(
            embed=fancy_embed(
                f"{target.display_name} — casino stats",
                f"{E.SLOT} Casino record",
                color=BRAND if net >= 0 else ROSE,
                author=ctx.author,
                target=target,
                fields=stat_fields([
                    ("Hands", hands),
                    ("Wins", wins),
                    ("Losses", losses),
                    ("Win rate", win_rate),
                    ("Net profit", f"{'+' if net >= 0 else ''}{humanize_number(net)}"),
                    ("Best win", humanize_number(int(stats.get("best_win", 0)))),
                ]),
                footer="Ally Casino • stats",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Casino(bot))
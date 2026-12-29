"""Economy: per-server wallets, banks, daily streaks, jobs, crime and gambling."""

from __future__ import annotations

import random
import time
from typing import Any

import discord
from discord.ext import commands

import emoji as E
from storage import load_json, save_json
from utils import (
    BRAND,
    EMERALD,
    GOLD,
    ROSE,
    error_embed,
    fancy_embed,
    format_duration_left,
    humanize_number,
    info_embed,
    progress_bar,
    stat_fields,
    success_embed,
    truncate,
    warn_embed,
)

ECO_KEY = "economy"

DAILY_COOLDOWN = 12 * 3600
WEEKLY_COOLDOWN = 7 * 86400
WORK_COOLDOWN = 3600
CRIME_COOLDOWN = 45 * 60
ROB_COOLDOWN = 30 * 60
STREAK_WINDOW = 36 * 3600

JOBS = [
    ("barista", 90, 260),
    ("delivery driver", 100, 240),
    ("streamer", 60, 420),
    ("code monkey", 140, 380),
    ("chef", 110, 300),
    ("street musician", 70, 350),
    ("data entry clerk", 80, 200),
    ("personal trainer", 120, 320),
    ("librarian", 70, 180),
    ("fixer of things", 130, 290),
]

MIN_BET = 100
MAX_BET = 10_000


# ---- account helpers (shared with the casino cog) ---------------------------
def _store() -> dict[str, dict[str, Any]]:
    data = load_json(ECO_KEY, {})
    return data if isinstance(data, dict) else {}


def save_economy(store: dict[str, Any]) -> None:
    save_json(ECO_KEY, store)


def _blank() -> dict[str, Any]:
    now = time.time()
    return {
        "wallet": 0,
        "bank": 0,
        "last_daily": 0.0,
        "last_weekly": 0.0,
        "last_work": 0.0,
        "last_crime": 0.0,
        "last_rob": 0.0,
        "streak": 0,
        "total_earned": 0,
        "total_spent": 0,
        "gambled": 0,
        "casino": {"hands": 0, "wins": 0, "losses": 0, "net": 0, "best_win": 0},
    }


def get_account(guild_id: int, user_id: int) -> dict[str, Any]:
    """Return the user's account dict (defaults filled), without saving."""
    store = _store()
    account = store.get(str(guild_id), {}).get(str(user_id))
    if account is None:
        account = _blank()
    else:
        blank = _blank()
        for key, value in blank.items():
            account.setdefault(key, value)
    return account


def credit(guild_id: int, user_id: int, amount: int, where: str = "wallet", earned: bool = True) -> None:
    store = _store()
    guild = store.setdefault(str(guild_id), {})
    account = guild.setdefault(str(user_id), _blank())
    account[where] = int(account.get(where, 0)) + max(0, int(amount))
    if earned:
        account["total_earned"] = int(account.get("total_earned", 0)) + max(0, int(amount))
    save_economy(store)


def debit(guild_id: int, user_id: int, amount: int, where: str = "wallet") -> bool:
    """Try to take `amount`; returns False when the account cannot cover it."""
    store = _store()
    account = store.get(str(guild_id), {}).get(str(user_id))
    if account is None or int(account.get(where, 0)) < int(amount):
        return False
    account[where] = int(account[where]) - int(amount)
    account["total_spent"] = int(account.get("total_spent", 0)) + max(0, int(amount))
    save_economy(store)
    return True


def set_field(guild_id: int, user_id: int, field: str, value: Any) -> None:
    store = _store()
    account = store.setdefault(str(guild_id), {}).setdefault(str(user_id), _blank())
    account[field] = value
    save_economy(store)


def cooldown_left(account: dict[str, Any], field: str, cooldown: float) -> float:
    return max(0.0, float(account.get(field, 0.0)) + cooldown - time.time())


def _coins(amount: int) -> str:
    return f"{E.COIN} **{humanize_number(amount)}**"


class Economy(commands.Cog, name="Economy"):
    """Server currencies: earn, gamble, rob and climb the leaderboard."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ---- helpers -----------------------------------------------------------
    @staticmethod
    def _guild_id(ctx: commands.Context) -> int:
        return ctx.guild.id if ctx.guild is not None else 0

    def _account(self, ctx: commands.Context, member: discord.abc.User) -> dict[str, Any]:
        return get_account(self._guild_id(ctx), member.id)

    def _cooldown_embed(self, ctx: commands.Context, field: str, cooldown: float, title: str, emoji: str) -> discord.Embed | None:
        account = self._account(ctx, ctx.author)
        left = cooldown_left(account, field, cooldown)
        if left <= 0:
            return None
        return warn_embed(
            f"{title} on cooldown",
            f"{emoji} You can do that again in **{format_duration_left(left)}**.",
            footer="Ally Economy",
        )

    # ---- balance ------------------------------------------------------------
    @commands.command(name="balance", help="Check your wallet and bank balance.", usage="balance [member]", aliases=["bal", "money"])
    @commands.guild_only()
    async def balance(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        target = member or ctx.author
        account = self._account(ctx, target)
        wallet = int(account["wallet"])
        bank = int(account["bank"])
        next_daily = cooldown_left(account, "last_daily", DAILY_COOLDOWN)
        bar = progress_bar(max(0.0, DAILY_COOLDOWN - next_daily), DAILY_COOLDOWN, 12)
        embed = fancy_embed(
            f"{target.display_name}'s balance",
            f"{E.WALLET} Wallet: {_coins(wallet)}\n{E.BANK} Bank: {_coins(bank)}",
            color=GOLD,
            author=ctx.author,
            target=target,
            fields=[
                *stat_fields([
                    ("Total earned", humanize_number(int(account["total_earned"]))),
                    ("Total spent", humanize_number(int(account["total_spent"]))),
                    ("Daily streak", f"🔥 {int(account['streak'])} day(s)" if account["streak"] else "no streak"),
                ]),
                (f"{E.CALENDAR} Next daily", f"{bar}  {'ready now' if next_daily <= 0 else format_duration_left(next_daily)}", False),
            ],
            footer="Ally Economy • balance",
        )
        await ctx.send(embed=embed)

    # ---- earning -------------------------------------------------------------
    @commands.command(name="daily", help="Claim your daily coins — build a streak for bonus pay.", usage="daily")
    @commands.guild_only()
    async def daily(self, ctx: commands.Context) -> None:
        embed = self._cooldown_embed(ctx, "last_daily", DAILY_COOLDOWN, "Daily reward", E.COIN)
        if embed:
            return await ctx.send(embed=embed)
        account = self._account(ctx, ctx.author)
        now = time.time()
        last = float(account.get("last_daily", 0.0))
        streak = int(account["streak"]) + 1 if last and now - last <= STREAK_WINDOW else 1
        streak = min(streak, 7)
        base = random.randint(250, 500)
        payout = int(base * (1 + 0.15 * (streak - 1)))
        credit(self._guild_id(ctx), ctx.author.id, payout)
        set_field(self._guild_id(ctx), ctx.author.id, "last_daily", now)
        set_field(self._guild_id(ctx), ctx.author.id, "streak", streak)
        await ctx.send(
            embed=fancy_embed(
                "Daily reward claimed",
                f"{E.PARTY} You collected {_coins(payout)}!\n"
                f"{E.FLAME} Streak: **{streak} day(s)** — next payout gets a bonus.",
                color=EMERALD,
                author=ctx.author,
                fields=stat_fields([("Streak bonus", f"+{int((payout - base) * 100 / base)}%"), ("Next daily", "12h")]),
                footer="Ally Economy • daily",
            )
        )

    @commands.command(name="weekly", help="Claim your weekly coin bonus.", usage="weekly")
    @commands.guild_only()
    async def weekly(self, ctx: commands.Context) -> None:
        embed = self._cooldown_embed(ctx, "last_weekly", WEEKLY_COOLDOWN, "Weekly reward", E.GIFT)
        if embed:
            return await ctx.send(embed=embed)
        payout = random.randint(1500, 4000)
        credit(self._guild_id(ctx), ctx.author.id, payout)
        set_field(self._guild_id(ctx), ctx.author.id, "last_weekly", time.time())
        await ctx.send(
            embed=fancy_embed(
                "Weekly reward claimed",
                f"{E.GIFT} A big envelope of {_coins(payout)} landed in your wallet!",
                color=GOLD,
                author=ctx.author,
                footer="Ally Economy • weekly",
            )
        )

    @commands.command(name="work", help="Work a random job for coins.", usage="work")
    @commands.guild_only()
    async def work(self, ctx: commands.Context) -> None:
        embed = self._cooldown_embed(ctx, "last_work", WORK_COOLDOWN, "Work shift", E.WORK)
        if embed:
            return await ctx.send(embed=embed)
        job, low, high = random.choice(JOBS)
        pay = random.randint(low, high)
        tip = random.random() < 0.15
        if tip:
            pay += random.randint(50, 200)
        credit(self._guild_id(ctx), ctx.author.id, pay)
        set_field(self._guild_id(ctx), ctx.author.id, "last_work", time.time())
        await ctx.send(
            embed=fancy_embed(
                "Shift complete",
                f"{E.WORK} You worked as a **{job}** and earned {_coins(pay)}."
                + (f"\n{E.SPARKS} Someone loved your work and tipped you extra!" if tip else ""),
                color=BRAND,
                author=ctx.author,
                fields=stat_fields([("Next shift", "1h")]),
                footer="Ally Economy • work",
            )
        )

    @commands.command(name="crime", help="Risk it for coins — get caught and you pay a fine.", usage="crime")
    @commands.guild_only()
    async def crime(self, ctx: commands.Context) -> None:
        embed = self._cooldown_embed(ctx, "last_crime", CRIME_COOLDOWN, "Crime spree", E.CRIME)
        if embed:
            return await ctx.send(embed=embed)
        account = self._account(ctx, ctx.author)
        set_field(self._guild_id(ctx), ctx.author.id, "last_crime", time.time())
        if random.random() < 0.65:
            loot = random.randint(300, 1200)
            credit(self._guild_id(ctx), ctx.author.id, loot)
            return await ctx.send(
                embed=fancy_embed(
                    "Perfect crime",
                    f"{E.CRIME} You pulled off the job clean and walked away with {_coins(loot)}.",
                    color=EMERALD,
                    author=ctx.author,
                    footer="Ally Economy • crime",
                )
            )
        fine = min(int(account["wallet"]), random.randint(150, 500))
        if fine > 0:
            debit(self._guild_id(ctx), ctx.author.id, fine)
        await ctx.send(
            embed=fancy_embed(
                "Busted!",
                f"{E.SKULL} The cops caught you red-handed"
                + (f" and fined you {_coins(fine)}." if fine else " — but your wallet was already empty."),
                color=ROSE,
                author=ctx.author,
                footer="Ally Economy • crime",
            )
        )

    @commands.command(name="rob", help="Rob another member's wallet (risky).", usage="rob <member>")
    @commands.guild_only()
    async def rob(self, ctx: commands.Context, member: discord.Member) -> None:
        if member.id == ctx.author.id or member.bot:
            return await ctx.send(embed=error_embed("Nice try", "You can't rob yourself or a bot."))
        account = self._account(ctx, ctx.author)
        left = cooldown_left(account, "last_rob", ROB_COOLDOWN)
        if left > 0:
            return await ctx.send(
                embed=warn_embed("Robbing cooldown", f"{E.CRIME} Lay low for **{format_duration_left(left)}**.", footer="Ally Economy")
            )
        set_field(self._guild_id(ctx), ctx.author.id, "last_rob", time.time())
        target_account = self._account(ctx, member)
        stolen_pool = int(target_account["wallet"])
        if stolen_pool < 100:
            return await ctx.send(
                embed=warn_embed("Empty target", f"{E.EYES} **{member.display_name}** has less than {E.COIN} 100 — not worth the risk.")
            )
        if random.random() < 0.45:
            stolen = max(50, min(500, int(stolen_pool * random.uniform(0.10, 0.25))))
            stolen = min(stolen, stolen_pool)
            debit(self._guild_id(ctx), member.id, stolen)
            credit(self._guild_id(ctx), ctx.author.id, stolen)
            await ctx.send(
                embed=fancy_embed(
                    "Clean get-away",
                    f"{E.MONEY_BAG} You robbed **{member.display_name}** of {_coins(stolen)}!",
                    color=EMERALD,
                    author=ctx.author,
                    target=member,
                    footer="Ally Economy • rob",
                )
            )
            return
        fine = min(int(account["wallet"]), random.randint(100, 400))
        if fine > 0:
            debit(self._guild_id(ctx), ctx.author.id, fine)
        await ctx.send(
            embed=fancy_embed(
                "Robbery failed",
                f"{E.SKULL} **{member.display_name}** fought back!"
                + (f" You paid {_coins(fine)} in medical bills." if fine else " and your wallet couldn't pay the bills."),
                color=ROSE,
                author=ctx.author,
                target=member,
                footer="Ally Economy • rob",
            )
        )

    # ---- gambling -------------------------------------------------------------
    def _bet_error(self, ctx: commands.Context, amount: int) -> discord.Embed | None:
        account = self._account(ctx, ctx.author)
        if amount < MIN_BET:
            return error_embed("Bet too small", f"Minimum bet is {E.COIN} **{humanize_number(MIN_BET)}**.", footer="Ally Economy")
        if amount > MAX_BET:
            return error_embed("Bet too big", f"Maximum bet is {E.COIN} **{humanize_number(MAX_BET)}**.", footer="Ally Economy")
        if amount > int(account["wallet"]):
            return error_embed(
                "Not enough coins",
                f"Your wallet has {_coins(int(account['wallet']))}. Try `daily`, `work` or `crime` first!",
                footer="Ally Economy",
            )
        return None

    @commands.command(name="gamble", help="Coinflip: guess heads or tails, win 1.9x.", usage="gamble <amount> <heads|tails>")
    @commands.guild_only()
    async def gamble(self, ctx: commands.Context, amount: int, side: str) -> None:
        side = side.lower().strip()
        if side not in ("heads", "tails", "h", "t"):
            return await ctx.send(embed=error_embed("Invalid side", "Call `heads` or `tails`.", footer="Ally Economy"))
        side = "heads" if side.startswith("h") else "tails"
        embed = self._bet_error(ctx, amount)
        if embed:
            return await ctx.send(embed=embed)
        if not debit(self._guild_id(ctx), ctx.author.id, amount):
            return await ctx.send(embed=error_embed("Not enough coins", "Your wallet can't cover that bet.", footer="Ally Economy"))
        result = random.choice(["heads", "tails"])
        set_field(self._guild_id(ctx), ctx.author.id, "gambled", int(self._account(ctx, ctx.author)["gambled"]) + amount)
        if result == side:
            payout = int(amount * 1.9)
            credit(self._guild_id(ctx), ctx.author.id, payout, earned=False)
            await ctx.send(
                embed=fancy_embed(
                    "You win the flip",
                    f"{E.COOL} It landed on **{result}** — you collected {_coins(payout)}!",
                    color=EMERALD,
                    author=ctx.author,
                    footer="Ally Economy • gamble",
                )
            )
            return
        await ctx.send(
            embed=fancy_embed(
                "You lose the flip",
                f"{E.CRY} It landed on **{result}** — you lost {_coins(amount)}.",
                color=ROSE,
                author=ctx.author,
                footer="Ally Economy • gamble",
            )
        )

    @commands.command(name="slots", help="Pull the slot lever: three matching reels pay big.", usage="slots <amount>")
    @commands.guild_only()
    async def slots(self, ctx: commands.Context, amount: int) -> None:
        embed = self._bet_error(ctx, amount)
        if embed:
            return await ctx.send(embed=embed)
        if not debit(self._guild_id(ctx), ctx.author.id, amount):
            return await ctx.send(embed=error_embed("Not enough coins", "Your wallet can't cover that bet.", footer="Ally Economy"))
        reels = [random.choice(E.SLOT_SYMBOLS) for _ in range(3)]
        set_field(self._guild_id(ctx), ctx.author.id, "gambled", int(self._account(ctx, ctx.author)["gambled"]) + amount)
        line = f"{E.SLOT} | {' '.join(reels)} | {E.SLOT}"
        if reels[0] == reels[1] == reels[2]:
            payout = amount * 12
            credit(self._guild_id(ctx), ctx.author.id, payout, earned=False)
            outcome = fancy_embed(
                "JACKPOT",
                f"{line}\n\n{E.COOL} Triple {reels[0]}! You won {_coins(payout)}!",
                color=GOLD,
                author=ctx.author,
                footer="Ally Economy • slots",
            )
        elif reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
            payout = int(amount * 2)
            credit(self._guild_id(ctx), ctx.author.id, payout, earned=False)
            outcome = fancy_embed(
                "Pair — nice!",
                f"{line}\n\n{E.STAR} Two of a kind — you won {_coins(payout)}!",
                color=EMERALD,
                author=ctx.author,
                footer="Ally Economy • slots",
            )
        else:
            outcome = fancy_embed(
                "No luck",
                f"{line}\n\n{E.CRY} No match — you lost {_coins(amount)}.",
                color=ROSE,
                author=ctx.author,
                footer="Ally Economy • slots",
            )
        await ctx.send(embed=outcome)

    @commands.command(name="pay", help="Send coins from your wallet to another member.", usage="pay <member> <amount>", aliases=["transfer", "give"])
    @commands.guild_only()
    async def pay(self, ctx: commands.Context, member: discord.Member, amount: int) -> None:
        if member.id == ctx.author.id:
            return await ctx.send(embed=error_embed("Self-pay", "You can't pay yourself."))
        if member.bot:
            return await ctx.send(embed=error_embed("Nope", "Bots don't need coins."))
        if amount <= 0:
            return await ctx.send(embed=error_embed("Invalid amount", "Pick a positive number of coins."))
        if not debit(self._guild_id(ctx), ctx.author.id, amount):
            return await ctx.send(
                embed=error_embed("Not enough coins", f"Your wallet has {_coins(int(self._account(ctx, ctx.author)['wallet']))}.", footer="Ally Economy")
            )
        credit(self._guild_id(ctx), member.id, amount, earned=False)
        await ctx.send(
            embed=fancy_embed(
                "Payment sent",
                f"{E.COIN} **{ctx.author.display_name}** paid **{member.display_name}** {_coins(amount)}",
                color=BRAND,
                author=ctx.author,
                target=member,
                footer="Ally Economy • pay",
            )
        )

    @commands.command(name="richest", help="Show the richest members of this server.", usage="richest [wallet|bank]", aliases=["topcoins"])
    @commands.guild_only()
    async def leaderboard(self, ctx: commands.Context, where: str = "wallet") -> None:
        where = where.lower().strip()
        if where not in ("wallet", "bank"):
            return await ctx.send(embed=error_embed("Invalid board", "Choose `wallet` or `bank`."))
        store = _store().get(str(ctx.guild.id), {})
        rows: list[tuple[int, discord.Member]] = []
        for user_id, account in store.items():
            member = ctx.guild.get_member(int(user_id))
            if member is None or member.bot:
                continue
            rows.append((int(account.get(where, 0)), member))
        rows.sort(key=lambda row: -row[0])
        if not rows:
            return await ctx.send(
                embed=warn_embed("Empty leaderboard", f"No one has any {where} coins yet — try `daily`!", footer="Ally Economy")
            )
        medals = list(E.MEDALS)
        lines = []
        for index, (amount, member) in enumerate(rows[:10], start=1):
            medal = medals[index - 1] if index <= 3 else f"**{index}.**"
            lines.append(f"{medal} {truncate(member.display_name, 28)} — {_coins(amount)}")
        your_rank = next((rank for rank, (_, member) in enumerate(rows, start=1) if member.id == ctx.author.id), None)
        await ctx.send(
            embed=fancy_embed(
                f"{E.TROPHY} Top {min(10, len(rows))} — {where}",
                "\n".join(lines),
                color=GOLD,
                fields=stat_fields([("Your rank", f"#{your_rank}" if your_rank else "unranked"), ("Players", len(rows))]),
                footer="Ally Economy • richest",
            )
        )

    # ---- admin controls -------------------------------------------------------
    @commands.group(name="economy", help="Manage server economy accounts.", usage="economy <set|add|remove|reset>", invoke_without_command=True)
    @commands.guild_only()
    async def economy(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=info_embed(
                "Economy admin",
                "Subcommands: `set` a balance, `add`/`remove` coins, `reset` an account or the whole server.",
                footer="Ally Economy",
            )
        )

    @economy.command(name="set", help="Set a member's wallet (and optionally bank) balance.", usage="economy set <member> <wallet> [bank]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def eco_set(self, ctx: commands.Context, member: discord.Member, wallet: int, bank: int = 0) -> None:
        guild_id = self._guild_id(ctx)
        store = _store()
        account = store.setdefault(str(guild_id), {}).setdefault(str(member.id), _blank())
        account["wallet"] = max(0, int(wallet))
        account["bank"] = max(0, int(bank))
        save_economy(store)
        await ctx.send(
            embed=success_embed(
                "Balance set",
                f"**{member.display_name}** now has {_coins(account['wallet'])} in wallet and {_coins(account['bank'])} in bank.",
                footer="Ally Economy",
            )
        )

    @economy.command(name="add", help="Add coins to a member's wallet or bank.", usage="economy add <member> <amount> [wallet|bank]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def eco_add(self, ctx: commands.Context, member: discord.Member, amount: int, where: str = "wallet") -> None:
        where = where.lower() if where.lower() in ("wallet", "bank") else "wallet"
        credit(self._guild_id(ctx), member.id, amount, where=where)
        await ctx.send(
            embed=success_embed("Coins added", f"Gave {_coins(amount)} to **{member.display_name}** ({where}).", footer="Ally Economy")
        )

    @economy.command(name="remove", help="Remove coins from a member's wallet or bank.", usage="economy remove <member> <amount> [wallet|bank]")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def eco_remove(self, ctx: commands.Context, member: discord.Member, amount: int, where: str = "wallet") -> None:
        where = where.lower() if where.lower() in ("wallet", "bank") else "wallet"
        store = _store()
        account = store.get(str(self._guild_id(ctx)), {}).get(str(member.id))
        take = min(amount, int(account.get(where, 0))) if account else 0
        if take > 0:
            debit(self._guild_id(ctx), member.id, take, where=where)
        await ctx.send(
            embed=success_embed("Coins removed", f"Took {_coins(take)} from **{member.display_name}** ({where}).", footer="Ally Economy")
        )

    @economy.command(name="reset", help="Reset one member or the whole server's economy.", usage="economy reset <member|all>")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def eco_reset(self, ctx: commands.Context, target: str) -> None:
        store = _store()
        guild_key = str(self._guild_id(ctx))
        if target.lower() == "all":
            store[guild_key] = {}
            save_economy(store)
            return await ctx.send(embed=success_embed("Economy reset", "Every balance in this server was wiped.", footer="Ally Economy"))
        member = discord.utils.get(ctx.guild.members, id=int(target)) if target.isdigit() else None
        if member is None:
            matched = [m for m in ctx.guild.members if m.display_name.lower() == target.lower()]
            member = matched[0] if matched else None
        if member is None:
            return await ctx.send(embed=error_embed("Member not found", "Mention the member or use their ID."))
        store.get(guild_key, {}).pop(str(member.id), None)
        save_economy(store)
        await ctx.send(embed=success_embed("Account reset", f"**{member.display_name}** starts fresh with 0 coins.", footer="Ally Economy"))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Economy(bot))
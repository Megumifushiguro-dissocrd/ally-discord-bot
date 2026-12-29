"""More fun: mini-games, reactions, fortunes and playful member interactions."""

from __future__ import annotations

import hashlib
import random

import discord
from discord.ext import commands

import emoji as E
from utils import (
    AMBER,
    BRAND,
    CYAN,
    EMERALD,
    GOLD,
    NEON_PINK,
    OCEAN,
    ROSE,
    SUNSET,
    VIOLET,
    error_embed,
    fancy_embed,
    make_embed,
    progress_bar,
    truncate,
)

COMPLIMENTS = [
    "You bring a kind of calm energy that makes every chat better.",
    "Your ideas are sharp, original and genuinely fun to listen to.",
    "You notice the little things other people miss — that's a superpower.",
    "People feel welcome when you're around, even in a busy server.",
    "You have great taste — in jokes, in hobbies and in servers.",
    "You're more capable than you give yourself credit for.",
]
ROASTS = [
    "You type like your keyboard is negotiating a peace treaty.",
    "Your ping is great, but your comedic timing is on dial-up.",
    "You have the confidence of someone who hasn't read the pins yet.",
    "You're the reason the 'caps lock' key has trust issues.",
    "You bring a lot to the server — mostly confusion and good memes.",
    "Your ideas are 10/10, your execution is still loading…",
]
JOKES = [
    ("Why did the developer go broke?", "Because they used up all their cache."),
    ("Why do programmers prefer dark mode?", "Because light attracts bugs!"),
    ("What do you call a fake noodle?", "An impasta."),
    ("Why was the math book sad?", "It had too many problems."),
    ("How does a penguin build its house?", "Igloos it together."),
    ("Why don't skeletons fight each other?", "They don't have the guts."),
    ("What did the ocean say to the beach?", "Nothing, it just waved."),
    ("Why did the scarecrow win an award?", "Because it was outstanding in its field."),
]
FACTS = [
    "Honey never spoils — archaeologists have found edible honey in ancient Egyptian tombs.",
    "Octopuses have three hearts and blue blood.",
    "A group of flamingos is called a flamboyance.",
    "Bananas are berries, but strawberries technically aren't.",
    "The first computer bug was an actual moth found in a Harvard Mark II in 1947.",
    "Venus rotates so slowly that a day on Venus is longer than its year.",
    "Wombats produce cube-shaped droppings.",
    "There are more possible iterations of a game of chess than atoms in the observable universe.",
]
QUOTES = [
    ("The only way to do great work is to love what you do.", "Steve Jobs"),
    ("It always seems impossible until it's done.", "Nelson Mandela"),
    ("Stay hungry, stay foolish.", "Steve Jobs"),
    ("Whether you think you can or you think you can't, you're right.", "Henry Ford"),
    ("Simplicity is the soul of efficiency.", "Austin Freeman"),
    ("A journey of a thousand miles begins with a single step.", "Lao Tzu"),
    ("The best way to predict the future is to invent it.", "Alan Kay"),
]
TRUTHS = [
    "What's the most embarrassing thing you've searched online?",
    "What's a childish thing you still do?",
    "Who was your first online friend?",
    "What's a food you pretend to like?",
    "What's the last lie you told?",
    "What's your most irrational fear?",
]
DARES = [
    "Type your next three messages only in emojis.",
    "Give a heartfelt compliment to the next person who messages.",
    "Use a dramatic pirate voice for your next five messages.",
    "Change your nickname to your favourite snack for an hour.",
    "Post your best (or worst) dad joke in the channel.",
    "Describe your day like a nature documentary narrator.",
]
TRIVIA = [
    ("Which planet is known as the Red Planet?", ["Venus", "Mars", "Jupiter", "Mercury"], 1),
    ("What is the largest ocean on Earth?", ["Atlantic", "Indian", "Arctic", "Pacific"], 3),
    ("Who wrote the play Romeo and Juliet?", ["Charles Dickens", "William Shakespeare", "Mark Twain", "Jane Austen"], 1),
    ("What is the chemical symbol for gold?", ["Go", "Gd", "Au", "Ag"], 2),
    ("How many sides does a hexagon have?", ["5", "6", "7", "8"], 1),
    ("Which language runs in a web browser natively?", ["Python", "Java", "JavaScript", "C++"], 2),
    ("What year did the first iPhone launch?", ["2005", "2007", "2009", "2010"], 1),
    ("Which country is home to kangaroos?", ["Australia", "Austria", "South Africa", "Brazil"], 0),
    ("What is the smallest prime number?", ["0", "1", "2", "3"], 2),
    ("Which gas do plants absorb for photosynthesis?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Hydrogen"], 1),
    ("What is the capital of Japan?", ["Osaka", "Kyoto", "Tokyo", "Seoul"], 2),
    ("How many continents are there?", ["5", "6", "7", "8"], 2),
]
WOULD_YOU_RATHER = [
    ("Have unlimited money", "Have unlimited time"),
    ("Always be 10 minutes early", "Always be 20 minutes late"),
    ("Live without music", "Live without movies"),
    ("Talk to animals", "Speak every human language"),
    ("Explore space", "Explore the deep ocean"),
    ("Never use social media again", "Never eat your favourite food again"),
]
SLOT_SYMBOLS = E.SLOT_SYMBOLS


def _seed_percent(*parts: object) -> int:
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:2], "big") % 101


class TriviaView(discord.ui.View):
    def __init__(self, author: discord.Member, question: str, options: list[str], correct: int) -> None:
        super().__init__(timeout=45)
        self.author = author
        self.question = question
        self.options = options
        self.correct = correct
        self.answered = False
        labels = ["A", "B", "C", "D"]
        for index, option in enumerate(options[:4]):
            button = discord.ui.Button(label=f"{labels[index]} • {option}"[:80], style=discord.ButtonStyle.secondary, row=index // 2)
            button.callback = self._make_callback(index)
            self.add_item(button)

    def _make_callback(self, index: int):
        async def callback(interaction: discord.Interaction) -> None:
            if interaction.user.id != self.author.id:
                await interaction.response.send_message("Only the person who started this trivia can answer.", ephemeral=True)
                return
            if self.answered:
                await interaction.response.send_message("This round is already finished.", ephemeral=True)
                return
            self.answered = True
            for child in self.children:
                if isinstance(child, discord.ui.Button):
                    child.disabled = True
                    if child.label.startswith(chr(ord("A") + self.correct)):
                        child.style = discord.ButtonStyle.success
            correct_text = self.options[self.correct]
            chosen = self.options[index]
            win = index == self.correct
            embed = fancy_embed(
                f"{E.TROPHY if win else E.CROSS} {'Correct!' if win else 'Not quite'}",
                f"**{self.question}**\n\nYour answer: **{chosen}**\nCorrect answer: **{correct_text}**",
                badge=E.TROPHY if win else E.CROSS,
                color=EMERALD if win else ROSE,
                author=self.author,
                footer="Ally FunPlus • trivia",
            )
            await interaction.response.edit_message(embed=embed, view=self)
            self.stop()

        return callback


class WouldYouRatherView(discord.ui.View):
    def __init__(self, author: discord.Member, option_a: str, option_b: str) -> None:
        super().__init__(timeout=90)
        self.author = author
        self.option_a = option_a
        self.option_b = option_b
        self.votes_a = 0
        self.votes_b = 0
        self.voters: dict[int, str] = {}
        a = discord.ui.Button(label=f"A • {option_a}"[:80], style=discord.ButtonStyle.primary, emoji=E.BUTTON_A)
        b = discord.ui.Button(label=f"B • {option_b}"[:80], style=discord.ButtonStyle.danger, emoji=E.BUTTON_B)
        a.callback = lambda i: self._vote(i, "a")
        b.callback = lambda i: self._vote(i, "b")
        self.add_item(a)
        self.add_item(b)

    def _embed(self) -> discord.Embed:
        total = max(1, self.votes_a + self.votes_b)
        return fancy_embed(
            "Would you rather…",
            f"**A)** {self.option_a}\n**B)** {self.option_b}\n\n"
            f"A • {progress_bar(self.votes_a, total, 12)} (`{self.votes_a}`)\n"
            f"B • {progress_bar(self.votes_b, total, 12)} (`{self.votes_b}`)",
            badge=E.THINKING,
            color=VIOLET,
            author=self.author,
            footer="Ally FunPlus • would you rather • vote below",
        )

    async def _vote(self, interaction: discord.Interaction, side: str) -> None:
        previous = self.voters.get(interaction.user.id)
        if previous == side:
            await interaction.response.send_message(f"You already voted for **{'A' if side == 'a' else 'B'}**.", ephemeral=True)
            return
        if previous == "a":
            self.votes_a = max(0, self.votes_a - 1)
        if previous == "b":
            self.votes_b = max(0, self.votes_b - 1)
        self.voters[interaction.user.id] = side
        if side == "a":
            self.votes_a += 1
        else:
            self.votes_b += 1
        await interaction.response.edit_message(embed=self._embed())


class FunPlus(commands.Cog, name="FunPlus"):
    """Mini-games, compliments, roasts and other chat entertainment."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="rps", help="Play rock, paper or scissors against Ally.", usage="rps <rock|paper|scissors>")
    async def rps(self, ctx: commands.Context, choice: str) -> None:
        options = dict(E.ROCK_PAPER_SCISSORS)
        user = choice.lower().strip()
        if user not in options:
            return await ctx.send(embed=error_embed("Invalid choice", "Choose `rock`, `paper` or `scissors`."))
        bot_choice = random.choice(list(options))
        wins = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
        if user == bot_choice:
            result, color, badge = "It's a tie!", AMBER, E.HANDSHAKE
        elif wins[user] == bot_choice:
            result, color, badge = "You win!", EMERALD, E.TROPHY
        else:
            result, color, badge = "Ally wins!", ROSE, E.ROBOT
        await ctx.send(
            embed=fancy_embed(
                f"{badge} Rock • Paper • Scissors",
                f"**You:** {options[user]} `{user}`\n**Ally:** {options[bot_choice]} `{bot_choice}`\n\n**{result}**",
                badge=badge,
                color=color,
                author=ctx.author,
                footer="Ally FunPlus • rps",
            )
        )

    @commands.command(name="slot", help="Spin the Ally slot machine.", usage="slot")
    @commands.cooldown(1, 4, commands.BucketType.user)
    async def slot(self, ctx: commands.Context) -> None:
        reels = [random.choice(SLOT_SYMBOLS) for _ in range(3)]
        if reels[0] == reels[1] == reels[2]:
            title, desc, color = "JACKPOT!", f"{' | '.join(reels)}\nThree of a kind — massive win!", GOLD
        elif len(set(reels)) == 2:
            title, desc, color = "Small win", f"{' | '.join(reels)}\nTwo matching symbols!", EMERALD
        else:
            title, desc, color = "No match", f"{' | '.join(reels)}\nSpin again!", ROSE
        await ctx.send(
            embed=fancy_embed(
                f"{E.SLOT} {title}",
                f"# {desc.splitlines()[0]}\n*{desc.splitlines()[1]}*",
                badge=E.SLOT,
                color=color,
                author=ctx.author,
                footer="Ally FunPlus • slot",
            )
        )

    @commands.command(name="trivia", help="Answer a multiple-choice trivia question.", usage="trivia")
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def trivia(self, ctx: commands.Context) -> None:
        question, options, correct = random.choice(TRIVIA)
        view = TriviaView(ctx.author, question, options, correct)
        embed = fancy_embed(
            f"{E.BOOKS} Trivia time",
            f"**{question}**\n\n" + "\n".join(f"**{chr(65 + i)}.** {opt}" for i, opt in enumerate(options)),
            badge=E.BOOKS,
            color=CYAN,
            author=ctx.author,
            footer="Ally FunPlus • trivia • 45s • only you can answer",
        )
        await ctx.send(embed=embed, view=view)

    @commands.command(name="rate", help="Rate anything from 0 to 100.", usage="rate <thing>")
    async def rate(self, ctx: commands.Context, *, thing: str) -> None:
        score = _seed_percent(ctx.author.id, thing.lower())
        if score >= 90:
            comment, color = "Certified masterpiece. Frame it.", GOLD
        elif score >= 70:
            comment, color = "Really good — almost elite.", EMERALD
        elif score >= 45:
            comment, color = "Solid, respectable, pretty decent.", CYAN
        elif score >= 20:
            comment, color = "Needs some work, but there's potential.", AMBER
        else:
            comment, color = "Oof. Maybe leave this one in the drafts.", ROSE
        await ctx.send(
            embed=fancy_embed(
                f"{E.CHART} Rating: {score}/100",
                f"> **{thing}**\n\n{progress_bar(score, 100, 16)}\n\n{comment}",
                badge=E.CHART,
                color=color,
                author=ctx.author,
                footer="Ally FunPlus • rate",
            )
        )

    @commands.command(name="ship", help="Calculate the compatibility between two members.", usage="ship <member1> [member2]")
    @commands.guild_only()
    async def ship(self, ctx: commands.Context, first: discord.Member, second: discord.Member | None = None) -> None:
        second = second or ctx.author
        ids = sorted((first.id, second.id))
        score = _seed_percent(ctx.guild.id, ids[0], ids[1])
        label = (
            f"Soulmates {E.HEARTS}" if score >= 85
            else f"Great match {E.HEART}" if score >= 65
            else f"Good friends {E.HEART_GOLD}" if score >= 40
            else f"Maybe just friends {E.HANDSHAKE}" if score >= 20
            else f"Not meant to be {E.HEART_BREAK}"
        )
        bar = progress_bar(score, 100, 14)
        await ctx.send(
            embed=fancy_embed(
                f"{E.HEART} Ship — {score}%",
                f"**{first.display_name}** {E.HEART} **{second.display_name}**\n\n{bar}\n\n**{label}**",
                badge=E.HEART,
                color=NEON_PINK if score >= 50 else VIOLET,
                author=ctx.author,
                thumbnail=second.display_avatar,
                fields=[(f"{E.MEMBER} Pair", f"{first.mention} × {second.mention}", False)],
                footer="Ally FunPlus • ship",
            )
        )

    @commands.command(name="compliment", help="Give someone a genuine compliment.", usage="compliment [member]")
    @commands.guild_only()
    async def compliment(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        await ctx.send(
            embed=fancy_embed(
                f"{E.HEART_PULSE} Compliment for {member.display_name}",
                f"{E.SPARKLE} {member.mention}, {random.choice(COMPLIMENTS)}",
                badge=E.HEART,
                color=ROSE,
                author=ctx.author,
                thumbnail=member.display_avatar,
                footer="Ally FunPlus • compliment",
            )
        )

    @commands.command(name="roast", help="Playfully roast a member.", usage="roast [member]")
    @commands.guild_only()
    async def roast(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        member = member or ctx.author
        await ctx.send(
            embed=fancy_embed(
                f"{E.FLAME} Roast for {member.display_name}",
                f"{member.mention}, {random.choice(ROASTS)}",
                badge=E.FLAME,
                color=SUNSET,
                author=ctx.author,
                thumbnail=member.display_avatar,
                footer="Ally FunPlus • roast • all in good fun",
            )
        )

    @commands.command(name="joke", help="Tell a random joke.", usage="joke")
    async def joke(self, ctx: commands.Context) -> None:
        setup, punchline = random.choice(JOKES)
        await ctx.send(
            embed=fancy_embed(
                f"{E.SMILE} Joke",
                f"**{setup}**\n\n||{punchline}||",
                badge=E.SMILE,
                color=GOLD,
                author=ctx.author,
                footer="Ally FunPlus • joke • click to reveal the punchline",
            )
        )

    @commands.command(name="quote", help="Show an inspirational quote.", usage="quote")
    async def quote(self, ctx: commands.Context) -> None:
        text, author = random.choice(QUOTES)
        await ctx.send(
            embed=fancy_embed(
                f"{E.BOOK} Daily quote",
                f"> *{text}*\n> — **{author}**",
                badge=E.BOOK,
                color=VIOLET,
                author=ctx.author,
                footer="Ally FunPlus • quote",
            )
        )

    @commands.command(name="fact", help="Share a random fun fact.", usage="fact")
    async def fact(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=fancy_embed(
                f"{E.LIGHTBULB} Fun fact",
                random.choice(FACTS),
                badge=E.LIGHTBULB,
                color=CYAN,
                author=ctx.author,
                footer="Ally FunPlus • fact",
            )
        )

    @commands.command(name="truth", help="Ask a random truth question.", usage="truth")
    async def truth(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=fancy_embed(
                "Truth",
                f"{E.WARN} {random.choice(TRUTHS)}",
                badge=E.CHAT,
                color=OCEAN,
                author=ctx.author,
                footer="Ally FunPlus • truth",
            )
        )

    @commands.command(name="dare", help="Give a random dare.", usage="dare")
    async def dare(self, ctx: commands.Context) -> None:
        await ctx.send(
            embed=fancy_embed(
                "Dare",
                f"{E.FLAME} {random.choice(DARES)}",
                badge=E.DEVIL,
                color=SUNSET,
                author=ctx.author,
                footer="Ally FunPlus • dare",
            )
        )

    async def _action(self, ctx: commands.Context, member: discord.Member | None, verb: str, emoji: str, color: int, line: str) -> None:
        target = member or ctx.author
        await ctx.send(
            embed=fancy_embed(
                f"{emoji} {ctx.author.display_name} {verb} {target.display_name}",
                line,
                badge=emoji,
                color=color,
                author=ctx.author,
                thumbnail=target.display_avatar,
                footer=f"Ally FunPlus • {verb}",
            )
        )

    @commands.command(name="hug", help="Give someone a warm hug.", usage="hug [member]")
    @commands.guild_only()
    async def hug(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        await self._action(ctx, member, "hugs", E.HUG, ROSE, f"A warm, cozy hug — just what the day needed. {E.HEARTS}")

    @commands.command(name="pat", help="Pat someone on the head.", usage="pat [member]")
    @commands.guild_only()
    async def pat(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        await self._action(ctx, member, "pats", E.PAT, CYAN, f"Pat pat! Good things are coming your way. {E.SPARKS}")

    @commands.command(name="poke", help="Poke someone.", usage="poke [member]")
    @commands.guild_only()
    async def poke(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        await self._action(ctx, member, "pokes", E.POKE, AMBER, f"Poke! Did you feel that? {E.EYES}")

    @commands.command(name="highfive", help="High-five someone.", usage="highfive [member]")
    @commands.guild_only()
    async def highfive(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        await self._action(ctx, member, "high-fives", E.HIGH_FIVE, EMERALD, f"*CRACK!* Perfect teamwork. {E.LIGHTNING}")

    @commands.command(name="fakeban", help="Playfully fake-ban a member (no real action).", usage="fakeban [member] [reason]")
    @commands.guild_only()
    async def fakeban(self, ctx: commands.Context, member: discord.Member | None = None, *, reason: str = "Being too awesome") -> None:
        target = member or ctx.author
        await ctx.send(
            embed=fancy_embed(
                f"{E.BAN} FAKE BAN — {target.display_name}",
                f"{E.SKULL} *This is a joke — nobody was actually banned.*\n\n**{target.mention}** was launched into the shadow realm for:\n> {reason}",
                badge=E.SKULL,
                color=ROSE,
                author=ctx.author,
                thumbnail=target.display_avatar,
                fields=[(f"{E.ROCKET} Trajectory", "Orbit achieved", True), (f"{E.CLOCK} Duration", "0 seconds (probably)", True)],
                footer="Ally FunPlus • fakeban",
            )
        )

    @commands.command(name="duel", help="Challenge someone to a friendly duel.", usage="duel <member>")
    @commands.guild_only()
    async def duel(self, ctx: commands.Context, member: discord.Member) -> None:
        if member.id == ctx.author.id:
            return await ctx.send(embed=error_embed("No self-duels", "Challenge someone else!"))
        winner = random.choice([ctx.author, member])
        moves = ["lightning dodge", "perfect parry", "cheeky counter", "dramatic finishing blow"]
        await ctx.send(
            embed=fancy_embed(
                f"{E.SWORD} Duel — {ctx.author.display_name} vs {member.display_name}",
                f"{E.TROPHY} **{winner.display_name}** wins with a *{random.choice(moves)}*!",
                badge=E.SWORD,
                color=GOLD,
                author=ctx.author,
                thumbnail=winner.display_avatar,
                fields=[
                    (f"{E.MEMBER} Challenger", ctx.author.mention, True),
                    (f"{E.MEMBER} Opponent", member.mention, True),
                ],
                footer="Ally FunPlus • duel",
            )
        )

    @commands.command(name="wyr", help="Start a Would You Rather vote with buttons.", usage="wyr")
    async def wyr(self, ctx: commands.Context) -> None:
        a, b = random.choice(WOULD_YOU_RATHER)
        view = WouldYouRatherView(ctx.author, a, b)
        embed = view._embed()
        await ctx.send(embed=embed, view=view)

    @commands.command(name="achievement", help="Create a Minecraft-style achievement card.", usage="achievement <text>")
    async def achievement(self, ctx: commands.Context, *, text: str) -> None:
        await ctx.send(
            embed=fancy_embed(
                f"{E.COOL} Achievement Get!",
                f"## {truncate(text, 200)}\n{E.STAR} *Awarded by {ctx.author.display_name}*",
                badge=E.COOL,
                color=GOLD,
                author=ctx.author,
                thumbnail=ctx.author.display_avatar,
                footer="Ally FunPlus • achievement",
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(FunPlus(bot))

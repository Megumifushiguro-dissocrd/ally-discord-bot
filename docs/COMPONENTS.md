# Components v2 — Ally's UI system

**Made by Neel Madanlal.**

Ally (discord.py **2.7.1**) uses Discord's **v2 message components** everywhere a
button or rich card makes sense: `discord.ui.LayoutView` + `Container`,
`Section`, `TextDisplay`, `Thumbnail`, `Separator`, `MediaGallery` — with real
buttons nested inside containers.

## The pattern

```python
import discord

class MyCard(discord.ui.LayoutView):          # v2 view (NOT plain View)
    def __init__(self):
        super().__init__(timeout=600)          # timeout=None = persistent
        button = discord.ui.Button(label="Click", emoji="✅", style=discord.ButtonStyle.success)
        button.callback = self._on_click       # callbacks are assigned, not passed

        container = discord.ui.Container(
            discord.ui.TextDisplay("## Heading"),
            discord.ui.Section(
                discord.ui.TextDisplay("Body text with **markdown**."),
                accessory=discord.ui.Thumbnail(media="https://…/art.png"),
            ),
            discord.ui.Separator(),
            discord.ui.ActionRow(button),      # ← max 5 children per row!
            accent_color=0x5865F2,
        )
        self.add_item(container)

    async def _on_click(self, interaction: discord.Interaction):
        await interaction.response.defer()
        ...
        await interaction.message.edit(view=self)   # or edit_message(view=...)
```

Send with `await channel.send(view=MyCard())` (no embed needed — the container
*is* the message body). `utils.components.safe_send()` falls back to a classic
embed if a client rejects v2 payloads.

## Rules learned the hard way (encoded in tests)

1. **Max 5 buttons per `ActionRow`** — a 6th raises `ValueError` at build time.
   Split into a second row (`tests/test_music.py::test_v2_views_render` checks this).
2. **Max 40 children per LayoutView** (`_total_children`).
3. **Nested buttons dispatch fine** — `add_item(container)` wires `.view` on all
   descendants; `is_dispatchable()` walks recursively.
4. **Persistent views** (`timeout=None`) live until the message dies — use long
   timeouts (music card: 3600s) instead of `None` where cleanup matters.
5. **Re-rendering:** rebuild items and `clear_items()` first (see
   `QueuePagerView._render`), then `interaction.response.edit_message(view=self)`.
6. Component payloads: Container=17, Section=9, TextDisplay=10, Thumbnail=11,
   ActionRow=1, Button=2 (see `to_components()`).

## Where v2 is used in Ally

| Surface | View |
|---|---|
| Music now-playing card | `music/views.py::MusicCardView` (⏯ ⏭ 🔁 🔀 🧾 ⏹) |
| Music search picker | `SearchPickerView` (numbered result buttons + cancel) |
| Music queue pager | `QueuePagerView` (◀ ▶ close) |
| Confirmations (stop/clear) | `ConfirmView` (✅ ❌) |
| AI brain panel | `cog/brains.py::BrainsPanelView` (test/refresh/cache) |
| Verification panel | `cog/verify.py::VerifyButtonView` (persistent "Verify me") |
| Tic-tac-toe board | `cog/tictactoe.py::TicTacToeView` (3×3 grid + rematch) |
| System card | `cog/system.py::SystemCardView` (refresh) |

## Legacy views

Classic `discord.ui.View` + embeds still exist where v2 adds nothing
(giveaway entries, ticket panels, trivia/WYR from 1.4.x). New interactive
features should prefer v2 cards.
# Command reference

Default prefix: `!` (change with `PREFIX` in `.env`). Commands are case-insensitive for the prefixless part. Server-only commands reject DMs with a clear error embed.

## AI

| Command | Description |
|---|---|
| `!ask <question>` | Ask Gemini `gemini-3.1-flash-lite` directly. Also works by mentioning Ally or replying to one of its messages. Long answers split into multiple embeds; failures retry then fall back to web lookups. |

## Moderation

| Command | Permissions | Description |
|---|---|---|
| `!ban <member> [reason]` | Ban Members | Ban a member, DM them the reason when possible, and post a moderation embed |
| `!unban <user> [reason]` | Ban Members | Unban a user by ID or name |
| `!banlist` | Ban Members | List banned users with reasons |
| `!kick <member> [reason]` | Kick Members | Kick a member with an optional DM |
| `!timeout <member> <duration> [reason]` | Moderate Members | Timeout up to 28 days; durations like `30s`, `10m`, `2h`, `1d`, `1d 12h` |
| `!untimeout <member> [reason]` | Moderate Members | Remove a timeout |
| `!warn <member> [reason]` | Moderate Members | Save a warning and DM the member |
| `!warnings <member>` | Moderate Members | List a member's warnings |
| `!delwarn <member> <warning_id>` | Moderate Members | Delete one warning by ID |
| `!clearwarnings <member>` | Administrator | Clear every warning for a member |
| `!purge <amount>` | Manage Messages | Delete 1–100 recent messages |
| `!purge user <member> <amount>` | Manage Messages | Delete recent messages from one member |
| `!slowmode <seconds>` | Manage Channels | Set slowmode (0–21600 seconds, 0 disables) |
| `!automod` | Manage Server | Show AutoMod settings |
| `!automod invites <on\|off>` | Manage Server | Toggle the Discord invite filter |
| `!automod addword <word>` | Manage Server | Block a custom word |
| `!automod removeword <word>` | Manage Server | Unblock a word |

Warnings are stored in `data/warnings.json`.

## Welcome

| Command | Description |
|---|---|
| `!welcome` | Show current welcome settings |
| `!welcome channel <#channel>` | Set the welcome channel and enable welcomes |
| `!welcome message <text>` | Set the welcome text; placeholders: `{mention}`, `{user}`, `{name}`, `{server}`, `{count}`, `{join_spark}` |
| `!welcome test` | Preview the welcome embed for yourself |
| `!welcome disable` | Turn off welcome messages |

## Community

| Command | Permissions | Description |
|---|---|---|
| `!dm <member> <message>` | Manage Messages | Send a styled DM through the bot |
| `!poll <question> \| <option1> \| <option2> ...` | Manage Messages | Reaction poll with 2–10 numbered options |
| `!autoresponder` / `!ar` | Manage Messages | List auto responders |
| `!autoresponder add <trigger> \| <response>` | Manage Messages | Auto-reply when a trigger appears in chat |
| `!autoresponder remove <trigger>` | Manage Messages | Remove an auto responder |
| `!reactionrole` / `!rr` | Manage Roles | List configured reaction roles |
| `!reactionrole add <message_id> <emoji> <role>` | Manage Roles | Grant a role when reacting to a message |
| `!reactionrole remove <message_id> <emoji>` | Manage Roles | Remove a reaction role |
| `!giveaway <duration> <winners> <prize>` | Manage Server | Start a join-button giveaway |
| `!giveawayend <message_id>` | Manage Server | End a giveaway early |
| `!reroll <message_id>` | Manage Server | Pick a new winner for an ended giveaway |
| `!ticket` | Manage Server | Show ticket settings |
| `!ticket setup [#channel]` | Manage Server | Post the ticket panel with an Open ticket button |
| `!ticket support <role>` | Manage Server | Set the support role pinged in tickets |
| `!ticket category <category>` | Manage Server | Set the category for ticket channels |
| `!ticket close` | Ticket channel | Close and delete the current ticket channel after 5 seconds |
| `!remind <duration> <message>` | — | Personal reminder in the current channel (up to 30 days) |
| `!reminders` | — | List your active reminders |
| `!role` | Manage Roles | Show role management help |
| `!role add <member> <role>` | Manage Roles | Add a role with hierarchy checks |
| `!role remove <member> <role>` | Manage Roles | Remove a role with hierarchy checks |
| `!role info <role>` | — | Show role details, member count and permissions metadata |

## Messages & utilities

| Command | Description |
|---|---|
| `!say <#channel> <message>` | Send a plain message as the bot (Manage Messages) |
| `!embed <#channel> <title> \| <description>` | Send a styled Ally embed (Manage Messages) |
| `!help [command]` | Show grouped help or details for one command |
| `!ping` | WebSocket and roundtrip latency |
| `!avatar [member]` | Avatar with PNG/JPG links |
| `!userinfo [member]` | Member info, roles, join and creation dates |
| `!serverinfo` | Server stats, owner, boosts and channels |
| `!botinfo` | Ally's uptime, prefix, servers, commands and AI model |

## Fun

| Command | Description |
|---|---|
| `!8ball <question>` | Magic 8-ball answer |
| `!coinflip` / `!coin` | Flip a coin |
| `!roll [NdS]` | Roll dice, e.g. `!roll 2d6`, `!roll 20` |
| `!choose <option1> \| <option2> ...` | Pick one option at random (2–20 options) |

## Role hierarchy & error handling

Every moderation command checks that:

- You are not targeting yourself or Ally
- Your highest role is above the target's highest role (unless you are the server owner)
- Ally's highest role is above the target's highest role
- Discord permissions are granted to both you and Ally

Errors are returned as styled error embeds with actionable wording.

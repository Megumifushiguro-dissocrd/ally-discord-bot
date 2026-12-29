# Command reference

Ally has **274 commands** across **42 cogs**.

Default prefix: `!` (change with `PREFIX` in `.env` or per-server with `setprefix`). Every command also works by mentioning Ally, e.g. `@Ally ban @user spamming` or `@Ally help`. Natural-language AI tasks use `@Ally task <request>` (alias `!aitask`). Commands are case-insensitive for the prefixless part. Server-only commands reject DMs with a clear error embed.

## Mention commands & AI

- `@Ally <command> ...` — run any prefix command by mention (e.g. `@Ally ban @user`, `@Ally timeout @user 10m`).
- `@Ally <question>` or replying to an Ally message — ask the AI (gemini-3.1-flash-lite).
- `@Ally task <plain English request>` / `!task` — AI plans a server task, runs real permission and hierarchy checks, then executes it.
- When a per-user AI limit or an API quota/failure happens, Ally pings the user and states that the AI API is not working.
- `!brains` — live panel of all six AI providers (Gemini, ChatGPT, Anthropic, Groq, OpenRouter, Kimi) with key health, testing and the response cache.

## AI Chat (`AI`)

| Command | Description |
|---|---|
| `!ask <question>` | Ask Ally a question directly. (alias: !ai) |

## AI Tasks (`AITasks`)

| Command | Description |
|---|---|
| `!task <request>` | Describe a server task in plain English and AI runs it. (alias: !aitask) |

## AI Tools (`AITools`)

| Command | Description |
|---|---|
| `!code <request>` | Write or explain code with AI. |
| `!email <purpose>` | Draft a professional email. |
| `!explain <topic>` | Explain a topic simply and clearly. |
| `!grammar <text>` | Fix grammar and spelling in text. |
| `!idea <topic>` | Brainstorm creative ideas on a topic. |
| `!namegen <thing>` | Generate name ideas for anything. |
| `!poem <topic>` | Write a short poem about a topic. |
| `!recipe <ingredients>` | Get a recipe from ingredients you have. |
| `!rewrite <style> <text>` | Rewrite text in a chosen style. |
| `!slogan <product>` | Generate catchy slogans for a product or idea. |
| `!story <prompt>` | Write a short story from a prompt. |
| `!study <topic>` | Build a study plan for a topic. |
| `!summarize <text>` | Summarize any text into key points. |
| `!translate <language> <text>` | Translate text into another language. |

## AI Brain Panel (`Brains`)

| Command | Description |
|---|---|
| `!brain models` | Show which model each provider uses. |
| `!brain safety <action>` | Output safety filter: on/off/list/add/remove (mods). |
| `!brain test <gemini\|chatgpt\|anthropic\|groq\|openrouter\|kimi>` | Live-test every key of one provider (mods). |
| `!brains` | Show the AI brain panel: providers, keys, health and stats. (alias: !brainpanel) |

## Ban (`Ban`)

| Command | Description |
|---|---|
| `!ban <member> [reason]` | Ban a member from the server. |
| `!banlist` | Show the server's banned users. |
| `!unban <user> [reason]` | Unban a user by ID or name. |

## Kick (`Kick`)

| Command | Description |
|---|---|
| `!kick <member> [reason]` | Kick a member from the server. |

## Timeout (`Timeout`)

| Command | Description |
|---|---|
| `!timeout <member> <duration> [reason]` | Timeout a member (e.g. 10m, 2h, 1d). |
| `!untimeout <member> [reason]` | Remove a timeout from a member. |

## Warnings (`Warn`)

| Command | Description |
|---|---|
| `!clearwarnings <member>` | Clear all warnings of a member. |
| `!delwarn <member> <warning_id>` | Delete one warning by ID. |
| `!warn <member> [reason]` | Warn a member. |
| `!warnings <member>` | List a member's warnings. |

## Purge & Slowmode (`Purge`)

| Command | Description |
|---|---|
| `!purge user <member> <amount>` | Delete recent messages from one member. |
| `!slowmode <seconds>` | Set channel slowmode in seconds (0 disables). |

## AutoMod (`AutoMod`)

| Command | Description |
|---|---|
| `!automod addword <word>` | Block a word in chat. |
| `!automod invites <on\|off>` | Turn the invite filter on or off. |
| `!automod removeword <word>` | Unblock a word. |

## Advanced Moderation (`ModPlus`)

| Command | Description |
|---|---|
| `!deafen <member> [reason]` | Server-deafen a member in voice. |
| `!disconnect <member> [reason]` | Disconnect a member from their voice channel. |
| `!hide [#channel] [reason]` | Hide a channel from @everyone. |
| `!lock [#channel] [reason]` | Lock a text channel so @everyone can't send messages. |
| `!massban <id1,id2,...> [reason]` | Ban up to 25 user IDs at once (comma-separated). |
| `!move <member> <#voice-channel>` | Move a member to another voice channel. |
| `!softban <member> [reason]` | Ban and immediately unban a member to delete recent messages. |
| `!tempban <member> <duration> [reason]` | Temporarily ban a member; they are unbanned automatically. |
| `!tempbans` | List active temporary bans in this server. |
| `!undeafen <member> [reason]` | Remove a server deafen from a member. |
| `!unhide [#channel] [reason]` | Make a hidden channel visible again. |
| `!unlock [#channel] [reason]` | Unlock a locked text channel. |
| `!voicemute <member> [reason]` | Server-mute a member in voice. |
| `!voiceunmute <member> [reason]` | Remove a server mute from a member. |

## Moderation Log & Cases (`ModLog`)

| Command | Description |
|---|---|
| `!case <number>` | Show one moderation case by number. |
| `!cases [member]` | List recent moderation cases (optionally for one member). |
| `!clearsnipe` | Clear the snipe cache for this channel. |
| `!editsnipe [position]` | Show the most recently edited message in this channel. |
| `!modlog disable` | Stop logging moderation cases. |
| `!modlog setup <#channel>` | Set the channel where moderation cases are logged. |
| `!modlog status` | Show the current modlog configuration. |
| `!note add <member> <text>` | Add a private note to a member. |
| `!note clear <member>` | Clear all staff notes for a member. |
| `!note list <member>` | List staff notes for a member. |
| `!snipe [position]` | Show the most recently deleted message in this channel. |

## Direct Messages (`DM`)

| Command | Description |
|---|---|
| `!dm <member> <message>` | Send a DM to a member. |

## Welcome (`Welcome`)

| Command | Description |
|---|---|
| `!welcome channel <#channel>` | Set the welcome channel. |
| `!welcome disable` | Turn off welcome messages. |
| `!welcome message <text>` | Set the welcome message text. |
| `!welcome test` | Send a test welcome for yourself. |

## AutoResponder (`AutoResponder`)

| Command | Description |
|---|---|
| `!autoresponder add <trigger> \| <response>` | Add a trigger and its reply. |
| `!autoresponder remove <trigger>` | Remove a trigger. |

## Polls (`Poll`)

| Command | Description |
|---|---|
| `!poll <question> \| <option1> \| <option2> ...` | Create a poll: question \| option1 \| option2 |

## Reminders (`Reminders`)

| Command | Description |
|---|---|
| `!remind <duration> <message>` | Set a reminder (e.g. remind 10m drink water). |
| `!reminders` | List your active reminders. |

## Reaction Roles (`ReactionRoles`)

| Command | Description |
|---|---|
| `!reactionrole add <message_id> <emoji> <role>` | Add a reaction role. |
| `!reactionrole remove <message_id> <emoji>` | Remove a reaction role. |

## Giveaways (`Giveaways`)

| Command | Description |
|---|---|
| `!giveaway <duration> <winners> <prize>` | Start a giveaway. |
| `!giveawayend <message_id>` | End a giveaway early. |
| `!reroll <message_id>` | Reroll a giveaway winner. |

## Tickets (`Tickets`)

| Command | Description |
|---|---|
| `!ticket category <category>` | Set the category for new tickets. |
| `!ticket close` | Close the current ticket channel. |
| `!ticket setup [#channel]` | Send the ticket panel. |
| `!ticket support <role>` | Set the support role for tickets. |

## Embeds & Messages (`Embed`)

| Command | Description |
|---|---|
| `!embed <#channel> <title> \| <description>` | Send a styled embed. |
| `!say <#channel> <message>` | Send a plain message as the bot. |

## Roles (`Roles`)

| Command | Description |
|---|---|
| `!role add <member> <role>` | Add a role to a member. |
| `!role info <role>` | Show information about a role. |
| `!role remove <member> <role>` | Remove a role from a member. |

## Server Tags (`Tags`)

| Command | Description |
|---|---|
| `!tag claim <name>` | Take ownership of a tag. |
| `!tag create <name> <content>` | Create a new tag. |
| `!tag delete <name>` | Delete a tag. |
| `!tag edit <name> <content>` | Replace a tag's content. |
| `!tag export` | Export all server tags as JSON. |
| `!tag info <name>` | Show metadata about a tag. |
| `!tag list` | List every tag in this server. |
| `!tag search <query>` | Search tags by name or content. |
| `!tag view <name>` | Show a tag's content. |

## Starboard (`Starboard`)

| Command | Description |
|---|---|
| `!starboard disable` | Turn off the starboard for this server. |
| `!starboard emoji <emoji>` | Change the reaction emoji used by the starboard. |
| `!starboard ignore <#channel>` | Ignore a channel from the starboard. |
| `!starboard setup <#channel> [threshold]` | Set the starboard channel and optional threshold. |
| `!starboard status` | Show the current starboard configuration. |
| `!starboard threshold <number>` | Change how many reactions are needed. |
| `!starboard unignore <#channel>` | Allow a channel to post to the starboard again. |

## Leveling (`Leveling`)

| Command | Description |
|---|---|
| `!leaderboard [page]` | Show the server's XP leaderboard. (alias: !top, !lb) |
| `!levelrole add <level> <role>` | Give a role when a member reaches a level. |
| `!levelrole list` | List all configured level roles. |
| `!levelrole remove <level>` | Remove a level role reward. |
| `!rank [member]` | Show your or another member's level card. (alias: !level) |
| `!xp add <member> <amount>` | Add XP to a member. |
| `!xp remove <member> <amount>` | Remove XP from a member. |
| `!xp reset <member>` | Reset a member's XP and message count. |
| `!xp set <member> <amount>` | Set a member's total XP. |

## Community Systems (`Community`)

| Command | Description |
|---|---|
| `!birthday channel <#channel>` | Set the birthday announcement channel. |
| `!birthday list` | List members with saved birthdays. |
| `!birthday remove` | Remove your saved birthday. |
| `!birthday set <DD-MM>` | Set your birthday as DD-MM or DD-MM-YYYY. |
| `!birthday upcoming` | Show birthdays in the next 30 days. |
| `!counting channel <#channel>` | Choose the counting game channel. |
| `!counting disable` | Turn off the counting game. |
| `!counting reset` | Reset the current counting streak. |
| `!counting status` | Show the counting game status. |
| `!suggest <text>` | Submit a suggestion to the suggestions channel. |
| `!suggestchannel <#channel>` | Set the channel where suggestions are posted. |
| `!suggestions [open\|accepted\|denied\|implemented]` | List suggestions, optionally filtered by status. |
| `!suggestresolve <id> <status> [note]` | Update a suggestion's status and optional note. |
| `!todo add <text>` | Add a task to your to-do list. |
| `!todo clear [all]` | Clear completed to-dos (or everything with 'all'). |
| `!todo done <id>` | Mark a to-do as done (or undo it). |
| `!todo list` | List your to-dos with their IDs. |
| `!todo remove <id>` | Remove a to-do by ID. |

## Fun (`Fun`)

| Command | Description |
|---|---|
| `!8ball <question>` | Ask the magic 8-ball a question. |
| `!choose <option1> \| <option2> ...` | Pick one option: choose pizza \| sushi \| tacos |
| `!coinflip` | Flip a coin. (alias: !coin) |
| `!roll [NdS]` | Roll dice, e.g. roll 2d6 or roll 20. |

## Fun Plus (`FunPlus`)

| Command | Description |
|---|---|
| `!achievement <text>` | Create a Minecraft-style achievement card. |
| `!compliment [member]` | Give someone a genuine compliment. |
| `!dare` | Give a random dare. |
| `!duel <member>` | Challenge someone to a friendly duel. |
| `!fact` | Share a random fun fact. |
| `!fakeban [member] [reason]` | Playfully fake-ban a member (no real action). |
| `!highfive [member]` | High-five someone. |
| `!hug [member]` | Give someone a warm hug. |
| `!joke` | Tell a random joke. |
| `!pat [member]` | Pat someone on the head. |
| `!poke [member]` | Poke someone. |
| `!quote` | Show an inspirational quote. |
| `!rate <thing>` | Rate anything from 0 to 100. |
| `!roast [member]` | Playfully roast a member. |
| `!rps <rock\|paper\|scissors>` | Play rock, paper or scissors against Ally. |
| `!ship <member1> [member2]` | Calculate the compatibility between two members. |
| `!slot` | Spin the Ally slot machine. |
| `!trivia` | Answer a multiple-choice trivia question. |
| `!truth` | Ask a random truth question. |
| `!wyr` | Start a Would You Rather vote with buttons. |

## Economy (`Economy`)

| Command | Description |
|---|---|
| `!balance [member]` | Check your wallet and bank balance. (alias: !bal, !money) |
| `!crime` | Risk it for coins — get caught and you pay a fine. |
| `!daily` | Claim your daily coins — build a streak for bonus pay. |
| `!economy add <member> <amount> [wallet\|bank]` | Add coins to a member's wallet or bank. |
| `!economy remove <member> <amount> [wallet\|bank]` | Remove coins from a member's wallet or bank. |
| `!economy reset <member\|all>` | Reset one member or the whole server's economy. |
| `!economy set <member> <wallet> [bank]` | Set a member's wallet (and optionally bank) balance. |
| `!gamble <amount> <heads\|tails>` | Coinflip: guess heads or tails, win 1.9x. |
| `!pay <member> <amount>` | Send coins from your wallet to another member. (alias: !transfer, !give) |
| `!richest [wallet\|bank]` | Show the richest members of this server. (alias: !topcoins) |
| `!rob <member>` | Rob another member's wallet (risky). |
| `!slots <amount>` | Pull the slot lever: three matching reels pay big. |
| `!weekly` | Claim your weekly coin bonus. |
| `!work` | Work a random job for coins. |

## Casino & Games (`Casino`)

| Command | Description |
|---|---|
| `!blackjack <bet>` | Play a hand of blackjack against the dealer (win pays 2:1, blackjack 3:2). |
| `!casinostats [member]` | Show casino win/loss statistics. (alias: !casino-stats) |
| `!roulette <amount> <red\|black\|green\|odd\|even\|0-36>` | Spin the roulette wheel: red/black, odd/even, green or a straight number. |
| `!wheel <amount>` | Spin the fortune wheel for a coin multiplier (0x – 2x). |

## Oracle & Mysticism (`Oracle`)

| Command | Description |
|---|---|
| `!aura [member]` | Reveal a member's aura colour for today. |
| `!horoscope <sign>` | Get today's horoscope for a zodiac sign. |
| `!love <member1> [member2]` | Calculate the love compatibility between two members. |
| `!predict <question>` | Ask the oracle a question and get a prediction. |
| `!tarot` | Draw a tarot card and read its meaning. |

## Tic-Tac-Toe (`TicTacToe`)

| Command | Description |
|---|---|
| `!ttt <member> [x\|o]` | Play tic-tac-toe against another member. (alias: !tictactoe) |

## AFK Status (`AFK`)

| Command | Description |
|---|---|
| `!afk [reason]` | Set your AFK status (no reason = clear it). (alias: !away) |
| `!afkinfo [member]` | Check whether a member is AFK. (alias: !afkcheck) |
| `!afklist` | List members currently AFK. |

## Music & Playback (`Music`)

| Command | Description |
|---|---|
| `!247 <on\|off>` | Keep Ally in the voice channel 24/7. |
| `!autoplay <on\|off>` | Auto-play related tracks when the queue ends. (alias: !ap) |
| `!clear` | Clear the whole queue (asks first). |
| `!dj <role\|off>` | Set (or clear) the DJ role that can control music. (alias: !djrole) |
| `!enhance <preset\|list>` | Audio enhancement preset applied before encoding. (alias: !fx) |
| `!history` | Show recently played tracks. (alias: !recent) |
| `!join` | Make Ally join your voice channel. (alias: !summon, !stay) |
| `!kbps <auto\|24-384>` | Encoding bitrate: auto (follow the VC) or a fixed 24-384. (alias: !bitrate) |
| `!leave` | Disconnect and clear the queue. (alias: !dc, !exitvc) |
| `!loop <off\|track\|queue>` | Loop mode: off, track or queue. (alias: !repeat) |
| `!musicconfig` | Show this server's music configuration. (alias: !music, !musicstatus) |
| `!notes <melody>` | Play a chiptune melody: notes C4 D#5 F3:2 and rests. (alias: !chiptune) |
| `!np` | Show the now-playing card with controls. (alias: !nowplaying) |
| `!pause` | Pause playback. |
| `!play <query\|url\|station>` | Play a song: YouTube link, search terms, radio station or stream URL. (alias: !p) |
| `!queue` | Show the queue with pager buttons. (alias: !q, !list) |
| `!radio <station\|list\|url>` | Play internet radio: a station name, list, or any stream URL. |
| `!remove <position>` | Remove a track from the queue by position. |
| `!resume` | Resume playback. (alias: !unpause, !continue) |
| `!shuffle` | Shuffle the queue. |
| `!skip` | Skip the current track. (alias: !s, !next) |
| `!stop` | Stop playback and clear the queue (asks first). |
| `!volume <0-200>` | Set playback volume (applies from the next track — opus encoding gain). (alias: !vol) |

## Utility (`Utility`)

| Command | Description |
|---|---|
| `!avatar [member]` | Show a member's avatar. |
| `!botinfo` | Show information about Ally. |
| `!ping` | Check the bot's latency. |
| `!serverinfo` | Show information about this server. |
| `!userinfo [member]` | Show information about a member. |

## Server Insight (`ServerTools`)

| Command | Description |
|---|---|
| `!audit [limit]` | Show the most recent audit log entries. |
| `!boosts` | Show boost status and the server's boosters. |
| `!channelinfo [#channel]` | Show details about a channel. |
| `!channelperms [#channel]` | Show permission overwrites for a channel. |
| `!emojis` | List the server's custom emojis. |
| `!invites` | List active invites in this server. |
| `!membercount` | Break down members by humans, bots and online. (alias: !members) |
| `!newmembers [count]` | List the most recently joined members. |
| `!roleinfo <role>` | Show detailed information about a role. |
| `!roleslist` | List every role in the server by position. |
| `!serverbanner` | Show the server banner, splash and discovery splash. |
| `!servericon` | Show the server icon in every size and format. (alias: !icon) |
| `!serverstats` | Show a full server statistics card. (alias: !stats) |
| `!stickers` | List the server's custom stickers. |

## Member Profiles (`Profile`)

| Command | Description |
|---|---|
| `!accountage [member]` | Show how old a member's account is. |
| `!badges [member]` | List a member's public badges and achievements. |
| `!banner [member]` | Show a member's profile banner. |
| `!bio clear` | Clear your profile bio. |
| `!bio set <text>` | Set your profile bio for this server. |
| `!bio view [member]` | View a member's bio. |
| `!compare <member1> <member2>` | Compare two members side by side. |
| `!joined [member]` | Show when a member joined and their join position. |
| `!memberroles [member]` | List all roles a member has. |
| `!permissions [member]` | Show a member's effective permissions in this channel. (alias: !perms) |
| `!profile [member]` | Show a rich profile card for a member. (alias: !whois) |

## Tools & Text Utilities (`Tools`)

| Command | Description |
|---|---|
| `!binary <text>` | Convert text to binary. |
| `!calc <expression>` | Evaluate a math expression safely. (alias: !calculate) |
| `!clap <text>` | Add clap emoji between every word. |
| `!color <#hex>` | Preview a hex colour with RGB, HSL and decimal values. (alias: !colour) |
| `!countdown <duration\|timestamp>` | Show a live countdown to a duration or Unix timestamp. |
| `!decode <base64>` | Decode Base64 text back to plain text. |
| `!encode <text>` | Base64-encode text. |
| `!hash <algorithm> <text>` | Hash text with md5, sha1, sha256, sha512 or blake2b. |
| `!mock <text>` | Mock text in spongebob case. |
| `!morse <text>` | Convert text to Morse code. |
| `!password [length]` | Generate a secure random password. |
| `!reverse <text>` | Reverse text. |
| `!snowflake <id>` | Decode a Discord ID into its creation date. |
| `!textstats <text>` | Count characters, words, lines and reading time. |
| `!time [timezone]` | Show the current time in UTC or another timezone. |
| `!timestamp [when]` | Create Discord timestamp snippets for now, a duration or a Unix time. |
| `!unbinary <bits>` | Convert binary back to text. |
| `!unmorse <morse>` | Decode Morse code back to text. |
| `!urlencode <text>` | URL-encode text for links and queries. |
| `!uuid` | Generate a random UUID v4. |
| `!vaporwave <text>` | Turn text into fullwidth vaporwave characters. |

## Server Admin (`Admin`)

| Command | Description |
|---|---|
| `!announce <#channel> <title> \| <text>` | Post a rich announcement embed in a channel. |
| `!autorole add <role>` | Add a role to the autorole list. |
| `!autorole list` | List all configured autoroles. |
| `!autorole remove <role>` | Remove a role from the autorole list. |
| `!autorole reset` | Remove all autoroles for this server. |
| `!channelname <new name>` | Rename the current channel. |
| `!createinvite [uses] [duration]` | Create an invite for the current channel. (alias: !invitecreate) |
| `!emojiadd <emoji> [name]` | Copy a custom emoji into this server. |
| `!nickname <member> [name]` | Change or reset a member's nickname. (alias: !nick) |
| `!prefix` | Show the command prefixes for this server. |
| `!resetprefix` | Reset this server's prefix to the default. |
| `!rolecolor <role> <#hex\|reset>` | Set or reset a role's colour. (alias: !rolecolour) |
| `!serverconfig` | Overview of every configured system in this server. |
| `!setprefix <prefix>` | Set a custom command prefix for this server. |
| `!topic <text\|clear>` | Set or clear the current channel's topic. |

## System & Host Stats (`System`)

| Command | Description |
|---|---|
| `!allyinfo` | Full system card: bot stats + host CPU/RAM/disk. (alias: !sysinfo, !systems, !hostinfo) |
| `!latency` | Gateway + host latency check. |

## Verification (`Verify`)

| Command | Description |
|---|---|
| `!verify disable` | Remove the verification configuration. |
| `!verify resend` | Repost the verification panel. |
| `!verify setup <role> [#channel]` | Create the verification panel for a role. |
| `!verify status` | Show the verification configuration. |

## Help (`Help`)

| Command | Description |
|---|---|
| `!help [command\|all]` | Show help — overview, a command, or everything (help all). |

## Role hierarchy & error handling

Every moderation command and AI task checks that:

- You are not targeting yourself or Ally
- Your highest role is above the target's highest role (unless you are the server owner)
- Ally's highest role is above the target's highest role
- Discord permissions are granted to both you and Ally

Errors are returned as styled embeds with actionable wording. AI failures ping the invoking user with a clear `AI API is not working` message.

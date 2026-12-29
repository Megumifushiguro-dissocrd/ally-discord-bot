/* Curated command reference for the static /commands page.
   The live bot status (/api/status) also exposes the current command list. */
window.ALLY_COMMANDS = [
  { cog: "AI", usage: "!ask <question>", help: "Ask Gemini 3.1 Flash Lite directly — or mention/reply to Ally in chat." },

  { cog: "Ban", usage: "!ban <member> [reason]", help: "Ban a member and tell them why in a DM when possible." },
  { cog: "Ban", usage: "!unban <user> [reason]", help: "Unban a user by ID or name." },
  { cog: "Ban", usage: "!banlist", help: "List the server's banned users." },

  { cog: "Kick", usage: "!kick <member> [reason]", help: "Kick a member from the server." },

  { cog: "Timeout", usage: "!timeout <member> <duration> [reason]", help: "Timeout a member — durations like 30s, 10m, 2h, 1d, 1d 12h." },
  { cog: "Timeout", usage: "!untimeout <member> [reason]", help: "Remove a timeout from a member." },

  { cog: "Warn", usage: "!warn <member> [reason]", help: "Warn a member and save the warning." },
  { cog: "Warn", usage: "!warnings <member>", help: "Show a member's saved warnings." },
  { cog: "Warn", usage: "!delwarn <member> <warning_id>", help: "Delete one warning by ID." },
  { cog: "Warn", usage: "!clearwarnings <member>", help: "Clear every warning for a member (administrator)." },

  { cog: "DM", usage: "!dm <member> <message>", help: "Send a styled direct message to a member." },

  { cog: "Welcome", usage: "!welcome", help: "Show the welcome message settings." },
  { cog: "Welcome", usage: "!welcome channel <#channel>", help: "Set the channel where new members are greeted." },
  { cog: "Welcome", usage: "!welcome message <text>", help: "Customise the welcome text — supports {mention}, {user}, {name}, {server}, {count}." },
  { cog: "Welcome", usage: "!welcome test", help: "Send a preview of the welcome embed for yourself." },
  { cog: "Welcome", usage: "!welcome disable", help: "Turn off welcome messages." },

  { cog: "Purge", usage: "!purge <amount>", help: "Delete up to 100 recent messages in the channel." },
  { cog: "Purge", usage: "!purge user <member> <amount>", help: "Delete recent messages from one member." },
  { cog: "Purge", usage: "!slowmode <seconds>", help: "Set channel slowmode (0 disables)." },

  { cog: "Utility", usage: "!ping", help: "Check WebSocket and roundtrip latency." },
  { cog: "Utility", usage: "!avatar [member]", help: "Show a member's avatar with download links." },
  { cog: "Utility", usage: "!userinfo [member]", help: "Show roles, join date and account info." },
  { cog: "Utility", usage: "!serverinfo", help: "Show server stats, owner and boosts." },
  { cog: "Utility", usage: "!botinfo", help: "Show Ally's uptime, prefix, servers and command count." },

  { cog: "Help", usage: "!help [command]", help: "List every command or get details for one." },

  { cog: "AutoMod", usage: "!automod", help: "Show AutoMod settings." },
  { cog: "AutoMod", usage: "!automod invites <on|off>", help: "Turn the Discord invite filter on or off." },
  { cog: "AutoMod", usage: "!automod addword <word>", help: "Block a word from chat." },
  { cog: "AutoMod", usage: "!automod removeword <word>", help: "Unblock a word." },

  { cog: "AutoResponder", usage: "!autoresponder", help: "List auto responders (alias: !ar)." },
  { cog: "AutoResponder", usage: "!autoresponder add <trigger> | <response>", help: "Reply automatically when a trigger word is used." },
  { cog: "AutoResponder", usage: "!autoresponder remove <trigger>", help: "Remove an auto responder." },

  { cog: "Poll", usage: "!poll <question> | <option1> | <option2> ...", help: "Create a numbered reaction poll with 2–10 options." },

  { cog: "Reminders", usage: "!remind <duration> <message>", help: "Set a personal reminder — e.g. !remind 10m drink water." },
  { cog: "Reminders", usage: "!reminders", help: "List your active reminders." },

  { cog: "ReactionRoles", usage: "!reactionrole", help: "List reaction roles (alias: !rr)." },
  { cog: "ReactionRoles", usage: "!reactionrole add <message_id> <emoji> <role>", help: "Give a role when someone reacts with an emoji." },
  { cog: "ReactionRoles", usage: "!reactionrole remove <message_id> <emoji>", help: "Remove a reaction role." },

  { cog: "Giveaways", usage: "!giveaway <duration> <winners> <prize>", help: "Start a button-based giveaway." },
  { cog: "Giveaways", usage: "!giveawayend <message_id>", help: "End a giveaway early." },
  { cog: "Giveaways", usage: "!reroll <message_id>", help: "Reroll a winner for an ended giveaway." },

  { cog: "Tickets", usage: "!ticket", help: "Show ticket settings." },
  { cog: "Tickets", usage: "!ticket setup [#channel]", help: "Send the ticket panel with an Open ticket button." },
  { cog: "Tickets", usage: "!ticket support <role>", help: "Set the support role pinged in new tickets." },
  { cog: "Tickets", usage: "!ticket category <category>", help: "Set the category where ticket channels are created." },
  { cog: "Tickets", usage: "!ticket close", help: "Close the current ticket channel." },

  { cog: "Embed", usage: "!say <#channel> <message>", help: "Send a plain message as the bot." },
  { cog: "Embed", usage: "!embed <#channel> <title> | <description>", help: "Send a styled Ally embed." },

  { cog: "Fun", usage: "!8ball <question>", help: "Ask the magic 8-ball a question." },
  { cog: "Fun", usage: "!coinflip", help: "Flip a coin (alias: !coin)." },
  { cog: "Fun", usage: "!roll [NdS]", help: "Roll dice — e.g. !roll 2d6 or !roll 20." },
  { cog: "Fun", usage: "!choose <option1> | <option2> ...", help: "Pick one option at random." },

  { cog: "Roles", usage: "!role", help: "Show role management help." },
  { cog: "Roles", usage: "!role add <member> <role>", help: "Give a role to a member." },
  { cog: "Roles", usage: "!role remove <member> <role>", help: "Remove a role from a member." },
  { cog: "Roles", usage: "!role info <role>", help: "Show details about a role." },
];

# discord-user-mcp

Read-only MCP server for personal Discord access — lets your AI assistant read your DMs, group DMs, and server channels using your Discord user token (not a bot token).

## ⚠️ ToS warning

Discord's Terms of Service prohibit using a user token for automation ("selfbotting"). Discord's automated detection primarily targets high-volume, sender-side, or scraper-style behavior. Read-only access at human cadence (a handful of reads per hour, on-demand from a chat assistant) has historically not been the primary enforcement target — but the risk of account action is non-zero.

This server is intentionally read-only (no send / react / edit / delete tools) to keep the surface narrow. Use at your own risk.

## Tools

| Name | What it does |
| --- | --- |
| `list_dms` | List recent DM + group-DM channels |
| `list_servers` | List guilds the user is in |
| `list_channels` | List channels in a guild |
| `get_messages` | Fetch recent messages from a channel (DM / group / guild) |
| `search_guild` | Search messages in a guild with content + author + channel + has-attachment filters |
| `get_me` | Get the authenticated user (sanity check) |

All return Discord's raw JSON shape so the assistant can reason over the full payload.

## Setup

### 1. Install

Clone and install with uv (or pip):

```bash
git clone https://github.com/adamfarag/discord-user-mcp
cd discord-user-mcp
uv pip install -e .
```

### 2. Extract your user token

From the Discord desktop app:

1. Open Discord, hit `Ctrl+Shift+I` (Windows/Linux) or `Cmd+Option+I` (Mac) to open DevTools
2. Paste this in the Console tab:

```js
(webpackChunkdiscord_app.push([[''],{},e=>{m=[];for(let c in e.c)m.push(e.c[c])}]),m).find(m=>m?.exports?.default?.getToken!==void 0).exports.default.getToken()
```

3. Copy the printed string (long, dot-separated). That's your user token. **Treat it like a password — anyone with it can act as you on Discord.**

Alternative (web Discord): open DevTools, Network tab, refresh, find any request to `discord.com/api/v9/*`, look at the `Authorization` request header — that's the token.

### 3. Run

```bash
export DISCORD_USER_TOKEN="your-token-here"
discord-user-mcp
```

The server speaks the MCP stdio transport.

### 4. Wire it into an MCP client (e.g. Claude Code)

Add to your project's `.mcp.json` or your MCP client's config:

```json
{
  "mcpServers": {
    "discord-user": {
      "command": "discord-user-mcp",
      "env": {
        "DISCORD_USER_TOKEN": "your-token-here"
      }
    }
  }
}
```

Or pass the path to the script if not on PATH:

```json
{
  "mcpServers": {
    "discord-user": {
      "command": "/Users/you/.local/bin/discord-user-mcp",
      "env": { "DISCORD_USER_TOKEN": "..." }
    }
  }
}
```

## Usage examples (in your MCP client)

```
list_dms()
→ returns array of recent DM/group-DM channels with recipients + last_message_id

get_messages(channel_id="123…", limit=50)
→ returns up to 50 messages from that channel, newest first

search_guild(guild_id="999…", content="todo", author_id="me…", has="link")
→ returns messages in guild 999 containing "todo", from me, with a link

list_servers() → list_channels(guild_id="…") → get_messages(channel_id="…")
→ canonical "what's new in my server channels" loop
```

## Pagination

`get_messages` supports both `before` (older) and `after` (newer) by message ID. To fetch a long history, start with no cursor and call again using the oldest returned message ID as `before`.

## What's not here

- No send / react / edit / delete tools. By design.
- No gateway connection / real-time events. Reads are on-demand HTTP only.
- No voice. No webhook management. No moderation actions.

## License

MIT

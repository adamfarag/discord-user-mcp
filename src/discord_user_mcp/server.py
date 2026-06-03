"""
Discord User MCP — read-only access to a personal Discord account.

Uses the user token (NOT a bot token) via Discord's HTTP REST API.
Selfbot usage violates Discord's ToS — keep volume low (human cadence,
on-demand reads only, no automated polling) to minimize ban risk.

Tools exposed (all read-only):
  - list_dms              List recent DM and group-DM channels
  - list_servers          List guilds the user is in
  - list_channels         List text channels in a guild
  - get_messages          Fetch recent messages from a channel
  - search_guild          Search messages in a guild

Token is read from DISCORD_USER_TOKEN at startup. If unset, the server
still starts and tools return a clear error message.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any

import httpx
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

API_BASE = "https://discord.com/api/v10"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) discord/0.0.0 Chrome/120.0.0.0 "
    "Electron/28.0.0 Safari/537.36"
)

log = logging.getLogger("discord-user-mcp")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

server = Server("discord-user-mcp")

# ---------- HTTP helper ----------

def _token() -> str | None:
    return os.environ.get("DISCORD_USER_TOKEN")


def _headers() -> dict[str, str]:
    tok = _token()
    return {
        "Authorization": tok or "",
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }


async def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    tok = _token()
    if not tok:
        return {
            "error": "DISCORD_USER_TOKEN environment variable is not set. "
                     "See README for how to extract your token from the Discord desktop app."
        }
    url = f"{API_BASE}{path}"
    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            r = await client.get(url, headers=_headers(), params=params or {})
        except httpx.HTTPError as e:
            return {"error": f"network error: {e}"}
    if r.status_code == 401:
        return {"error": "Discord rejected the token (401). It may be expired or invalid — re-extract it."}
    if r.status_code == 429:
        retry = r.headers.get("Retry-After") or r.json().get("retry_after") if r.text else None
        return {"error": f"rate limited (429). Retry after {retry}s."}
    if r.status_code >= 400:
        return {"error": f"discord error {r.status_code}: {r.text[:500]}"}
    return r.json()


# ---------- MCP tools ----------

@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="list_dms",
            description=(
                "List the user's open DM and group-DM channels. Returns id, type, recipients, "
                "last_message_id. Type 1 = single DM, type 3 = group DM. Use the channel id "
                "with get_messages to read content. Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        ),
        Tool(
            name="list_servers",
            description=(
                "List the guilds (servers) the user is a member of. Returns id, name, owner, "
                "permissions, features. Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        ),
        Tool(
            name="list_channels",
            description=(
                "List the channels in a guild the user is a member of. Returns id, name, type, "
                "parent_id (category), position, topic. Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "guild_id": {
                        "type": "string",
                        "description": "The guild (server) ID. Get from list_servers.",
                    }
                },
                "required": ["guild_id"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="get_messages",
            description=(
                "Fetch recent messages from a channel (DM, group DM, or guild text channel). "
                "Returns array of messages with id, author, content, timestamp, attachments, "
                "embeds, mentions, reply reference. Use 'before' to paginate older messages. "
                "Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "channel_id": {
                        "type": "string",
                        "description": "Channel ID (DM, group DM, or guild text channel).",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max messages to return (1-100). Default 50.",
                        "minimum": 1,
                        "maximum": 100,
                        "default": 50,
                    },
                    "before": {
                        "type": "string",
                        "description": "Message ID to paginate from (returns messages older than this).",
                    },
                    "after": {
                        "type": "string",
                        "description": "Message ID to paginate forward from (returns messages newer than this).",
                    },
                },
                "required": ["channel_id"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="search_guild",
            description=(
                "Search messages within a guild. Supports content text + filters on author, channel, "
                "mentions, has-attachment, dates. Returns matching messages with surrounding context. "
                "Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "guild_id": {
                        "type": "string",
                        "description": "Guild ID to search within.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Text to search for.",
                    },
                    "author_id": {
                        "type": "string",
                        "description": "Restrict to messages from this user ID.",
                    },
                    "channel_id": {
                        "type": "string",
                        "description": "Restrict to a single channel within the guild.",
                    },
                    "mentions": {
                        "type": "string",
                        "description": "Restrict to messages that @mention this user ID.",
                    },
                    "has": {
                        "type": "string",
                        "enum": ["link", "embed", "file", "video", "image", "sound", "sticker"],
                        "description": "Restrict to messages that contain this kind of attachment.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results (1-25). Default 25.",
                        "minimum": 1,
                        "maximum": 25,
                        "default": 25,
                    },
                },
                "required": ["guild_id"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="get_me",
            description=(
                "Get the authenticated user's profile (id, username, discriminator, email if "
                "scope allows, avatar). Useful to verify the token works. Read-only."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name == "list_dms":
        data = await _get("/users/@me/channels")
        # tag DMs vs group DMs for readability
        if isinstance(data, list):
            data = [
                {
                    **c,
                    "_kind": "group_dm" if c.get("type") == 3 else ("dm" if c.get("type") == 1 else c.get("type")),
                }
                for c in data
            ]
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    if name == "list_servers":
        data = await _get("/users/@me/guilds")
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    if name == "list_channels":
        gid = arguments["guild_id"]
        data = await _get(f"/guilds/{gid}/channels")
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    if name == "get_messages":
        cid = arguments["channel_id"]
        params: dict[str, Any] = {"limit": arguments.get("limit", 50)}
        if arguments.get("before"):
            params["before"] = arguments["before"]
        if arguments.get("after"):
            params["after"] = arguments["after"]
        data = await _get(f"/channels/{cid}/messages", params=params)
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    if name == "search_guild":
        gid = arguments["guild_id"]
        params: dict[str, Any] = {"limit": arguments.get("limit", 25)}
        for k in ("content", "author_id", "channel_id", "mentions", "has"):
            if arguments.get(k):
                params[k] = arguments[k]
        data = await _get(f"/guilds/{gid}/messages/search", params=params)
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    if name == "get_me":
        data = await _get("/users/@me")
        return [TextContent(type="text", text=json.dumps(data, indent=2))]

    return [TextContent(type="text", text=json.dumps({"error": f"unknown tool: {name}"}))]


async def _run() -> None:
    if not _token():
        log.warning(
            "DISCORD_USER_TOKEN is not set. The server will start but all tool calls "
            "will return an error until it is provided."
        )
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()

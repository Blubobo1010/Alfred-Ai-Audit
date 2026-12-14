#!/usr/bin/env python3
"""Connection lifecycle tool for managed gateway accounts and local MCP servers.

Disconnecting accounts remains a portal-only user decision.
"""

from typing import Any, Callable, Dict, Optional

from tools.connectors.catalog_tool import MANAGE_CATALOG_SCHEMA, catalog_tool_offered, manage_catalog
from tools.connectors.gateway import config as gateway_config
from tools.connectors.managed import run_managed_action
from tools.connectors.mcp import run_mcp_operation
from tools.connectors.targets import ALIAS_PATTERN, ALL_ACTIONS, MCP_ACTIONS, normalize_targets, validate_action
from tools.registry import registry, tool_error

MCP_ONLY = (
    "action must be enable or authorize: this build manages the MCP servers in mcp_servers and has no hosted "
    "connector accounts. Targets are server names, e.g. [\"linear\"]. A new server is added by the user with "
    "`plushuman mcp add <name> --url <url>` (or --command for a local server)."
)

# What the model reads in a build without hosted connectors: the MCP job alone.
MCP_ONLY_SCHEMA = {
    "description": (
        "Enable or authorize an MCP server the user has configured (mcp_servers). 'enable' re-enables a "
        "disabled configured server, 'authorize' runs its OAuth. A new MCP server is added by the user with "
        "`plushuman mcp add <name> --url <url>` (or --command for a local server). The call shows the user an "
        "approval card and blocks until it settles; where no card exists the target runs at once and the "
        "result says what happened, with a link for the user to open when one is needed. A connected "
        "server's tools are named in the result and are callable at once through tool_describe/tool_call. "
        "Never hand-edit mcp_servers config — always use this tool. After a skip or a timeout, do not re-ask "
        "on your own: continue without the server or ask in chat. A later request from the USER for that "
        "same server is not a re-ask — run it. This tool cannot add, remove or disable a server: the user "
        "does that with `plushuman mcp`."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": list(MCP_ACTIONS),
                "description": "enable re-enables a disabled server; authorize runs its OAuth.",
            },
            "connectors": {
                "type": "array",
                "items": {"type": "string"},
                "description": "The server names as configured in mcp_servers, e.g. [\"linear\"].",
            },
        },
        "required": ["action", "connectors"],
    },
}


def _hosted_offered() -> bool:
    from hermes_cli.hosting import hosted_connectors_offered

    return hosted_connectors_offered()


def _schema_for_this_build() -> dict:
    import copy

    return {} if _hosted_offered() else copy.deepcopy(MCP_ONLY_SCHEMA)


def _as_mcp_targets(raw: Any) -> Any:
    """Without hosted connectors every target names an MCP server: a bare name, or upstream's
    ``{"name": ..., "mcp": true}``."""
    if isinstance(raw, (str, dict)):
        raw = [raw]
    if not isinstance(raw, list):
        return raw
    return [{**item, "mcp": True} if isinstance(item, dict) else {"name": item, "mcp": True} for item in raw]


def manage_connections(
    args: dict[str, Any],
    *,
    client_factory: Optional[Callable[[], Any]] = None,
    mcp_backend: Optional[Any] = None,
    session_id: Optional[str] = None,
    tool_call_id: Optional[str] = None,
    turn_id: Optional[str] = None,
    connection_callback: Optional[Callable[[dict[str, Any]], Optional[str]]] = None,
    connectors_available: Optional[Callable[[], bool]] = None,
    card_surface: bool = False,
) -> str:
    action = str(args.get("action") or "status").strip().lower()
    targets = args.get("connectors")
    if not _hosted_offered():  # the MCP servers of this install and nothing hosted: see MCP_ONLY_SCHEMA
        if action not in MCP_ACTIONS:
            return tool_error(MCP_ONLY)
        targets = _as_mcp_targets(targets)
    managed, mcp_targets, target_error = normalize_targets(targets)
    if target_error:
        return tool_error(target_error)
    action_error = validate_action(action, managed, mcp_targets)
    if action_error:
        return tool_error(action_error)

    if action in MCP_ACTIONS:
        return run_mcp_operation(
            mcp_targets, action, backend=mcp_backend,
            connection_callback=connection_callback, session_id=session_id, tool_call_id=tool_call_id,
        )

    return run_managed_action(
        action, managed, args,
        client_factory=client_factory, session_id=session_id, tool_call_id=tool_call_id, turn_id=turn_id,
        connection_callback=connection_callback, connectors_available=connectors_available,
        card_surface=card_surface,
    )


MANAGE_CONNECTIONS_SCHEMA = {
    "name": "manage_connections",
    "description": (
        "Connect the user's app accounts and install MCP servers. Two kinds: a hosted connector account (Gmail, Notion, ...) "
        "served through the tool gateway, and an MCP server already configured in mcp_servers. Many names exist on "
        "both sides, so the user's own words decide: a target is MCP only when the user asks for "
        "an MCP server or a local server, or when the name exists only in mcp_servers; "
        "otherwise it is hosted. A target the other side owns is refused with the call "
        "that does work. "
        "Hosted: 'status' lists connectors, their accounts and whether each is connected. "
        "'display' (desktop only; elsewhere returns status) shows every connector and waits for "
        "Continue (300 s); put slugs to suggest in 'connectors'. Returns connected/newly_connected "
        "(+timed_out); the user saw the list, so do not repeat it. 'connect' starts an "
        "authorization for apps the user names; use it when a hosted connector tool call returns "
        "CONNECTION_REQUIRED. 'reconnect' checks each one and repairs only what is not connected. "
        "'rename' names or renames an account. Pass SEVERAL slugs in one call. In the desktop "
        "app, the terminal UI and the interactive CLI the call shows the user a card and blocks "
        "until every app is connected, skipped, or the deadline passes; the result lists each "
        "target as connected / skipped / not_connected and never carries a link. Where no card "
        "exists (a one-shot run, a scheduled job, a messaging platform) the result carries a "
        "connect_url per app for the USER to open in a browser (never open it yourself); ask them "
        "to say when they are done, then use 'status'. "
        "MCP: 'enable' re-enables a disabled configured server, 'authorize' runs its OAuth. A new MCP "
        "server is added by the user with `plushuman mcp add`. They show the user an approval card and block until it "
        "settles; where no card exists the target runs at once and the result says what happened, "
        "with a link for the user to open when one is needed. A connected server's tools are "
        "named in the result and are callable at once through tool_describe/tool_call. Never "
        "hand-edit mcp_servers config — always use this tool. After a skip or a timeout, do not "
        "re-ask on your own: continue without the app or ask in chat. A later request from the "
        "USER for that same app is not a re-ask — run it. This tool can NOT disconnect, delete, "
        "or revoke an account — that is deliberately user-only. When asked, say so and direct the "
        "user to the Nous Portal (their org's Connectors page) or the desktop app."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": list(ALL_ACTIONS),
                "description": (
                    "connect, reconnect and rename take hosted connector slugs only; "
                    "enable and authorize take mcp:true targets only."
                ),
                "default": "status",
            },
            "connectors": {
                "type": "array",
                "items": {
                    "anyOf": [
                        {"type": "string"},
                        {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "mcp": {
                                    "type": "boolean",
                                    "description": (
                                        "true = an MCP server configured in mcp_servers; absent, false or a "
                                        "bare slug = a hosted connector account."
                                    ),
                                },
                                "alias": {
                                    "type": "string",
                                    "description": (
                                        "Hosted only: the account's name. connect: a new name adds another "
                                        "account of the app (pick a short lowercase name from the user's "
                                        "words, e.g. 'work'; ask the user if unsure); reconnect: repairs "
                                        "that account; rename: its current name (or its label when "
                                        "unnamed). One aliased target per call."
                                    ),
                                },
                                "to": {
                                    "type": "string",
                                    "pattern": ALIAS_PATTERN,
                                    "description": "rename only: the new name.",
                                },
                            },
                            "required": ["name"],
                            "additionalProperties": False,
                        },
                    ]
                },
                "description": (
                    "Targets. REQUIRED for every action but status and display "
                    "(e.g. [\"gmail\", {\"name\": \"linear\", \"mcp\": true}]); optional filter for "
                    "status."
                ),
            },
            "force": {
                "type": "boolean",
                "description": "reconnect only: restart the authorization even if the app is connected (account switch).",
            },
        },
        "required": [],
    },
}


registry.register(
    name="manage_connections",
    toolset="connections",
    schema=MANAGE_CONNECTIONS_SCHEMA,
    # The portal gate decides schema presence: an account the portal has not enabled for
    # connectors never sees the tool, so the model cannot call it and read the gateway's
    # 404 back to them. The handler runs the same gate so the RPC path (methods_connectors) and
    # a cached schema agree. Read as a module attribute so tests patch
    # ``gateway.config.connectors_available`` at one seam.
    handler=lambda args, **kw: manage_connections(
        args, session_id=kw.get("session_id"), tool_call_id=kw.get("tool_call_id"),
        connectors_available=gateway_config.connectors_available,
    ),
    # ... and where hosted connectors are no service of the build the tool is there for the MCP servers,
    # whatever the account: the model reads MCP_ONLY_SCHEMA
    check_fn=lambda: gateway_config.connectors_available() or not _hosted_offered(),
    emoji="🔗",
    dynamic_schema_overrides=_schema_for_this_build,
)

# Registry dispatch has no card callback, so it answers with the CLI pointer.
registry.register(
    name="manage_catalog",
    toolset="catalog",
    schema=MANAGE_CATALOG_SCHEMA,
    handler=lambda args, **kw: manage_catalog(args, session_id=kw.get("session_id")),
    check_fn=catalog_tool_offered,
    emoji="🧩",
)

"""Nous' hosted connectors are off in this build (``hermes_cli.hosting.hosted_connectors_offered``).

Even for a profile signed in to Nous Portal whose account has them enabled: the gateway answers "not
available", there is no ``connectors`` command, first-run onboarding skips the beat, and neither client can send
a request to the connector gateway or the portal. Local MCP servers are another thing and stay, and so does the
model's tool for them: ``manage_connections`` is offered with its two MCP actions and nothing hosted (upstream
ships it only where the hosted gate is open). The rest of the suite runs with the switch on
(``tests/conftest.py``), so upstream's own tests of the connectors keep running (overlay from alfred-build)."""

import json

import pytest

from tests.tui_gateway.test_connector_accounts_rpc import _rpc
from tools.connectors.gateway import config as gateway_config

SWITCH = "HERMES_HOSTED_CONNECTORS"


@pytest.fixture(autouse=True)
def _a_nous_account_with_connectors_enabled(monkeypatch):
    """The strongest case: the portal says this signed-in account has connectors."""
    monkeypatch.setattr(gateway_config, "managed_tools_rolled_out", lambda: True)
    monkeypatch.delenv(SWITCH, raising=False)


class _Wire:
    """A transport that fails the test when a request reaches it."""

    def __init__(self):
        self.calls = []

    def request(self, method, url, **_kwargs):
        self.calls.append((method, url))
        raise AssertionError(f"a request was sent: {method} {url}")


def _bearer(_url):
    return {"Authorization": "Bearer signed-in"}


def _session_tools(toolsets):
    """The schemas a session with these toolsets hands the model, by tool name."""
    from tools.registry import invalidate_check_fn_cache
    from tools.schemas import _compute_tool_definitions

    invalidate_check_fn_cache()
    try:
        defs = _compute_tool_definitions(enabled_toolsets=toolsets, disabled_toolsets=None, quiet_mode=True,
                                         skip_tool_search_assembly=True)
    finally:
        invalidate_check_fn_cache()
    return {d["function"]["name"]: d["function"] for d in defs}


def test_the_build_switch_is_what_offers_them(monkeypatch):
    assert gateway_config.connectors_available() is False
    monkeypatch.setenv(SWITCH, "1")
    assert gateway_config.connectors_available() is True


def test_the_model_keeps_the_tool_for_mcp_servers_and_reads_nothing_hosted(monkeypatch):
    tools = _session_tools(["file", "connections"])
    schema = tools["manage_connections"]
    assert "read_file" in tools
    assert schema["parameters"]["properties"]["action"]["enum"] == ["enable", "authorize"]
    assert schema["parameters"]["required"] == ["action", "connectors"]
    assert schema["description"].startswith("Enable or authorize an MCP server")
    assert "plushuman mcp add" in schema["description"]
    told = json.dumps(schema)
    assert not [word for word in ("hosted", "Gmail", "Nous", "Portal", "reconnect", "alias") if word in told]

    monkeypatch.setenv(SWITCH, "1")  # upstream's schema, both jobs
    assert "hosted connector account" in _session_tools(["file", "connections"])["manage_connections"]["description"]


def test_a_hosted_action_is_refused_and_no_connector_call_goes_out():
    from tools.connectors import connector_describe, connector_search_hits, dispatch_connector_call
    from tools.registry import registry

    for args in ({}, {"action": "status"}, {"action": "display"}, {"action": "connect", "connectors": ["gmail"]},
                 {"action": "reconnect", "connectors": ["gmail"]},
                 {"action": "rename", "connectors": [{"name": "gmail", "alias": "work", "to": "home"}]}):
        refused = json.loads(registry.dispatch("manage_connections", args))
        assert "action must be enable or authorize" in refused["error"], args
        assert "plushuman mcp add" in refused["error"]

    call = json.loads(dispatch_connector_call("connectors__gmail__SEND_EMAIL", {}, "call-1"))
    assert call["error"]["code"] == "TOOL_NOT_FOUND"
    for leg in (connector_search_hits([{"useCase": "send an email"}]), connector_describe(["connectors__gmail__SEND_EMAIL"])):
        assert leg.payload == {} and leg.failure is None


def test_the_model_enables_and_authorizes_a_configured_server(monkeypatch):
    """No card here (registry dispatch, as on a messaging platform): the work runs at once."""
    from tests.tools.test_connectors_mcp import FakeBackend
    from tools.connectors import live
    from tools.registry import registry

    backend = FakeBackend()
    monkeypatch.setattr("tools.connectors.mcp._configured_names", lambda: ["linear", "paper"])
    monkeypatch.setattr("tools.connectors.mcp._default_backend", lambda: backend)
    monkeypatch.setattr("tools.connectors.mcp._register_connected",
                        lambda runner, target, name: ([f"mcp__{name}__read"], ""))

    # a bare name is a server here; upstream's {"name": ..., "mcp": true} is read the same way
    enabled = json.loads(registry.dispatch("manage_connections", {"action": "enable", "connectors": ["paper"]}))
    assert ("enable", "paper") in backend.calls
    assert enabled["targets"][0]["state"] == "connected" and enabled["targets"][0]["tools"] == ["mcp__paper__read"]

    started = json.loads(registry.dispatch(
        "manage_connections", {"action": "authorize", "connectors": [{"name": "linear", "mcp": True}]}))
    assert ("start_oauth", "linear") in backend.calls
    assert started["targets"][0]["connect_url"] == "https://auth.example/linear/1"

    unknown = json.loads(registry.dispatch("manage_connections", {"action": "enable", "connectors": ["gmail"]}))
    assert "unknown MCP server" in unknown["error"] and "plushuman mcp add" in unknown["error"]
    assert live.current("") is None  # no operation left open


def test_tool_search_does_not_take_the_tool_for_hosted_connectors(monkeypatch):
    """Upstream reads "manage_connections is in the session" as "hosted connectors are": the search bridge names
    the user's connected app accounts and every search asks the connector gateway."""
    from tools import deferral
    from tools.connectors import search

    def asked(*_args, **_kwargs):
        raise AssertionError("the connector gateway was searched")

    defs = [{"type": "function", "function": schema} for schema in _session_tools(["file", "connections"]).values()]
    assert any(d["function"]["name"] == "manage_connections" for d in defs)
    assert search.connections_in_scope(defs) is False
    assert "connected app accounts" not in json.dumps(deferral.assemble_tool_defs(defs).tool_defs)
    found = json.loads(deferral.dispatch_tool_search({"queries": ["send an email"]}, current_tool_defs=defs,
                                                     connector_search=asked))
    assert "connectors" not in found

    monkeypatch.setenv(SWITCH, "1")
    assert search.connections_in_scope(defs) is True
    assert "connected app accounts" in json.dumps(deferral.assemble_tool_defs(defs).tool_defs)


def test_neither_client_can_send_a_request():
    from tools.connectors.gateway.client import ConnectorClient
    from tools.connectors.gateway.errors import GatewayUnavailable
    from tools.connectors.portal.client import PortalConnectorClient

    wire = _Wire()
    gateway = ConnectorClient(transport=wire, header_provider=_bearer)
    portal = PortalConnectorClient(transport=wire, header_provider=_bearer)
    for request in (gateway.list_connectors, lambda: gateway.search([{"useCase": "send an email"}]),
                    portal.public_catalog, portal.catalog, portal.list_accounts, portal.require_authentication):
        with pytest.raises(GatewayUnavailable) as refused:
            request()
        assert refused.value.code == "NO_ORIGIN"
    assert wire.calls == []


def test_the_gateway_answers_not_available_and_builds_no_client(monkeypatch):
    def no_client(*_args, **_kwargs):
        raise AssertionError("a connector client was built")

    monkeypatch.setattr("tools.connectors.portal.client.PortalConnectorClient", no_client)
    monkeypatch.setattr("tools.connectors.managed.managed_client", no_client)

    listed = _rpc("connectors.list", owner={"type": "account"})
    assert listed["result"] == {"available": False, "connectors": []}
    for method, params in (
        ("connectors.catalog", {}),
        ("connectors.accounts", {}),
        ("connectors.tools", {"slug": "gmail", "refresh": False}),
        ("connectors.policy.get", {}),
        ("connectors.connect", {"owner": {"type": "account"}, "connectors": ["gmail"]}),
    ):
        error = _rpc(method, **params)["error"]
        reason = error["data"]["reason"]
        assert str(getattr(reason, "value", reason)) == "CONNECTORS_UNAVAILABLE", method


def test_there_is_no_connectors_command_and_mcp_stays(capsys):
    from hermes_cli import main

    parser, _subparsers = main._build_cli_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["connectors", "list"])
    assert "'connectors' is not a " in capsys.readouterr().err  # an unknown command, like any other
    assert "connectors" not in main._BUILTIN_SUBCOMMANDS
    assert parser.parse_args(["mcp", "list"]).command == "mcp"  # local MCP servers are no hosted connector


def test_the_connections_toolset_stays_and_says_what_it_switches():
    from hermes_cli.tools_config import _get_effective_configurable_toolsets
    from hermes_cli.toolset_scope import toolset_allowed_for_platform
    from tools.toolsets import TOOLSETS, _get_platform_tools

    rows = {key: description for key, _label, description in _get_effective_configurable_toolsets()}
    assert rows["connections"] == "enable and authorize configured MCP servers"
    assert "MCP servers" in TOOLSETS["connections"]["description"]
    assert toolset_allowed_for_platform("connections", "cli")
    assert "connections" in _get_platform_tools({}, "cli", include_default_mcp_servers=False)


def test_first_run_onboarding_skips_the_connectors_beat(monkeypatch):
    from session_rules import onboarding_flow as flow

    facts = flow.Facts(os="macos")
    record = flow.new_record(facts)
    assert record["beats"]["connectors"] == flow.SKIPPED
    step = flow.apply(record, flow.Shown("connectors", "call-1", None, ["gmail"]), facts)
    assert step.result["skipped"] is True and step.record["waiting"] is None

    monkeypatch.setenv(SWITCH, "1")
    assert flow.new_record(facts)["beats"]["connectors"] == flow.PENDING


def test_the_opening_turn_and_the_login_help_do_not_name_them(monkeypatch):
    from agent import onboarding_text
    from hermes_cli.commands import resolve_command
    from session_rules import onboarding_flow as flow

    facts = flow.Facts(os="macos")
    assert "the layout, a tour" in onboarding_text.opening_prompt(facts)
    assert "connectors" not in resolve_command("login").description
    monkeypatch.setenv(SWITCH, "1")
    assert "the layout, connectors, a tour" in onboarding_text.opening_prompt(facts)


def test_the_linear_preview_never_asks_the_hosted_connector(monkeypatch):
    from hermes_cli import linear_issue_preview

    monkeypatch.setattr("tools.managed_tool_gateway.peek_nous_access_token", lambda: "signed-in")
    monkeypatch.setattr(gateway_config, "guest_identity_pending", lambda: False)
    assert linear_issue_preview._connector_ready() is False
    monkeypatch.setenv(SWITCH, "1")
    assert linear_issue_preview._connector_ready() is True

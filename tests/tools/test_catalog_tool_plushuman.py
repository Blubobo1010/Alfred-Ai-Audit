"""The model has no catalog tool in this build (``tools.connectors.catalog_tool.catalog_tool_offered``).

Upstream gives a Desktop chat ``manage_catalog``: it searches upstream's plugin catalog and the skills hub and opens
an install card for what the model picks. Here installs are the user's: the tool is in no schema, tool_search does
not find it, and a call from a session that still carries it is refused before anything is read. The rest of the
suite runs with the switch on (``tests/conftest.py``), so upstream's own tests of the tool keep running (overlay
from alfred-build)."""

import json
from types import SimpleNamespace

import pytest

SWITCH = "HERMES_CATALOG_TOOL"


def _forget_what_was_offered():
    from tools import schemas
    from tools.registry import invalidate_check_fn_cache

    invalidate_check_fn_cache()
    schemas._clear_tool_defs_cache()


@pytest.fixture(autouse=True)
def _the_shipped_default(monkeypatch):
    monkeypatch.delenv(SWITCH, raising=False)
    _forget_what_was_offered()
    yield
    _forget_what_was_offered()


def _desktop_chat_hears_of_it(monkeypatch) -> bool:
    """A Desktop chat with the catalog toolset: its direct tools, and what tool_search finds for it."""
    from agent.agent_init import _load_tools
    from tools import calls as call_path

    monkeypatch.setattr("hermes_cli.plugins.discover_plugins", lambda: None)
    agent = SimpleNamespace(quiet_mode=True, platform="desktop", enabled_toolsets=["catalog", "web"],
                            disabled_toolsets=None)
    _load_tools(agent, agent.enabled_toolsets, agent.disabled_toolsets)
    found = call_path.handle_function_call(
        "tool_search", {"queries": ["catalog plugin install"]},
        enabled_toolsets=agent.enabled_toolsets, disabled_toolsets=agent.disabled_toolsets)
    return "manage_catalog" in json.dumps(agent.tools) or "manage_catalog" in str(found)


def test_a_desktop_chat_never_hears_of_the_tool(monkeypatch):
    assert _desktop_chat_hears_of_it(monkeypatch) is False

    monkeypatch.setenv(SWITCH, "1")
    _forget_what_was_offered()
    assert _desktop_chat_hears_of_it(monkeypatch) is True


def test_a_call_from_an_older_session_is_refused_before_anything_is_read(monkeypatch):
    from tools.connectors import catalog_tool
    from tools.registry import registry

    def read(*_args, **_kwargs):
        raise AssertionError("the catalog was read")

    monkeypatch.setattr(catalog_tool, "search", read)
    monkeypatch.setattr(catalog_tool, "install", read)
    calls = ({"action": "search", "query": "blender"},
             {"action": "install", "items": [{"kind": "plugin", "id": "blender"}]})
    for args in calls:
        # the agent loop's inline path: a Desktop chat, with the card callback
        inline = json.loads(catalog_tool.manage_catalog(args, session_id="s1", connection_callback=lambda payload: None,
                                                        card_surface=True))
        for refused in (inline, json.loads(registry.dispatch("manage_catalog", args))):
            assert "not part of this build" in refused["error"]
            assert "plushuman plugins install" in refused["error"] and "plushuman skills install" in refused["error"]

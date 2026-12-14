"""+Human: the first run offers no catalog plugin (overlay from alfred-build, codemod C0197). Upstream's classic
onboarding has a plugins card with the catalog entries curated for it, drawn from each entry's manifest read on the
catalog's host; the New Bot dialog asks for the same rows as install picks. Here both get nothing and nothing is
requested. The suite's conftest opts every other test in."""

import httpx
import pytest
from agent import onboarding_facts, onboarding_text
from hermes_cli import plugin_catalog as pc
from hermes_cli import plugin_catalog_presence as presence_mod
from session_rules import onboarding_flow as flow

SHA = "0" * 40
NAMES = ["fx-app", "fx-studio"]


def _entry(name):
    return pc.entry_from_mapping({"name": name, "repo": f"https://github.com/fx/{name}", "sha": SHA,
                                  "description": f"{name} does things.", "maintainer": "fx", "tier": "official",
                                  "category": "tools", "platforms": [], "onboarding": True, "title": name.title()},
                                 name)


@pytest.fixture
def requested(monkeypatch):
    """A catalog with two entries curated for onboarding that every OS runs; returns the URLs asked for."""
    urls = []

    def get(url, **kwargs):
        urls.append(url)
        raise httpx.ConnectError("unreachable")

    monkeypatch.setattr(pc, "load_catalog_live", lambda: [_entry(name) for name in NAMES])
    monkeypatch.setattr(presence_mod, "_manifests", {})
    monkeypatch.setattr(httpx, "get", get)
    return urls


@pytest.fixture
def shipped(monkeypatch):
    """The environment of a real install: without the opt-in."""
    monkeypatch.delenv("HERMES_ONBOARDING_PLUGINS", raising=False)


@pytest.fixture
def a_mac(monkeypatch):
    """The machine facts a run starts from, without measuring this host."""
    monkeypatch.setattr("hermes_platform.host.summary.summary", lambda: {
        "machine": {"os_family": "darwin", "native_arch": "arm64"}, "machine_kind": "Mac", "has_nvidia_gpu": False,
        "nvidia_platform": None, "locale": "it_IT", "full_name": None})
    monkeypatch.setattr("tools.tour_tool.check_tours_enabled", lambda: True)


def _rpc(action, **params):
    from tui_gateway import server

    return server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "plugins.manage",
                                  "params": {"action": action, **params}})["result"]


def test_no_plugin_is_offered_and_no_manifest_is_requested(requested, shipped):
    assert presence_mod.onboarding_plugins_offered() is False
    assert presence_mod.onboarding_names() == []
    assert presence_mod.onboarding_entries() == []
    assert presence_mod.presence_for(NAMES) == []
    assert requested == []


def test_the_gateway_answers_with_no_row(requested, shipped):
    assert _rpc("onboarding") == {"onboarding": []}  # the New Bot dialog's install picks
    assert _rpc("presence", names=NAMES) == {"presence": []}  # the plugins card
    assert requested == []


def test_the_first_run_has_no_plugins_beat(requested, shipped, a_mac):
    facts = onboarding_facts.read_facts()
    assert facts.plugins == ()

    record = flow.new_record(facts)
    assert record["beats"]["plugins"] == flow.SKIPPED
    shown = []
    while (beat := flow.next_beat(record)) is not None:
        shown.append(beat)
        record = flow.apply(record, flow.Skipped(beat), facts).record
    assert "plugins" not in shown and shown[0] == "name" and shown[-1] == "build"

    # asked for by name, the card is still not shown: the run moves on
    step = flow.apply(flow.new_record(facts), flow.Shown("plugins"), facts)
    assert step.result == {"beat": "plugins", "skipped": True, "next": "name"} and step.reminder == "moved_on"
    assert "plugins" not in onboarding_text.opening_prompt(facts)
    assert requested == []


def test_the_setup_tool_reports_no_pick_as_installed(requested, shipped):
    from tools import setup_beat_tool

    assert setup_beat_tool._present("plugins") == {"installed": []}
    assert requested == []


def test_the_environment_opts_in(requested, a_mac, monkeypatch):
    monkeypatch.setenv("HERMES_ONBOARDING_PLUGINS", "1")

    facts = onboarding_facts.read_facts()
    assert facts.plugins == tuple(NAMES)
    assert flow.new_record(facts)["beats"]["plugins"] == flow.PENDING
    assert " plugins, a tour" in onboarding_text.opening_prompt(facts)
    assert [row["name"] for row in _rpc("onboarding")["onboarding"]] == NAMES
    # what the switch keeps off: one manifest per row, asked of the catalog's host
    assert sorted(requested) == [f"https://raw.githubusercontent.com/fx/{name}/{SHA}/plugin.json" for name in NAMES]

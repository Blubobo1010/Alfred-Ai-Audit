"""+Human: the guards that recognise the product by name know every name it runs under (overlay from alfred-build).

Upstream's own tests spell the launcher `hermes` and the rebrand turns that into the product CLI, so they prove one
name. The agent can type any launcher the install publishes (`hermes`, the product's CLI, the earlier CLI), the
desktop app's process is named after the product, and the launchd job of an unmanaged gateway carries the bundle
id. A guard that misses one of them is a way around the approval prompt.
"""

import json

import pytest

from approval.detection.patterns import detect_dangerous_command
from cron.lifecycle_guard import contains_gateway_lifecycle_command
from hermes_cli import _launchers
from hermes_cli.agent_plugins import MCP_SCHEMA_V1, PLUGIN_SCHEMA_V1, load_agent_plugin
from hermes_cli.gateway_launchd_runtime import LABEL_PREFIX

CLI_NAMES = ("hermes", "plushuman", "alfred")
# the desktop app's executable: a new install, and one that kept the bundle it was first installed as
APP_NAMES = ("+Human", "Alfred")


def _needs_approval(command: str) -> bool:
    return detect_dangerous_command(command)[0] is True


def test_these_are_the_launchers_an_install_publishes():
    assert set(CLI_NAMES) <= set(_launchers.WINDOWS_BIN_LAUNCHERS)


@pytest.mark.parametrize("cli", CLI_NAMES)
def test_gateway_stop_and_update_need_approval(cli):
    for command in (f"{cli} gateway restart", f"{cli} gateway stop", f"{cli} -p work gateway restart",
                    f"{cli} update", f"{cli} config set approvals.mode off"):
        assert _needs_approval(command), command


@pytest.mark.parametrize("name", CLI_NAMES + APP_NAMES)
def test_killing_the_product_by_name_needs_approval(name):
    for command in (f"killall {name}", f'killall "{name}"', f"pkill -x '{name}'", f'pkill -f "{name} Helper"'):
        assert _needs_approval(command), command


def test_killing_something_else_by_name_does_not():
    for command in ("pkill -f nginx", "killall Finder"):
        assert not _needs_approval(command), command


@pytest.mark.parametrize("verb", ["bootout", "kickstart -k", "kill TERM", "stop", "remove"])
def test_launchctl_on_the_gateway_jobs_needs_approval(verb):
    # the installed service keeps upstream's label; the one-off job of an unmanaged gateway is named after the bundle id
    for label in ("ai.hermes.gateway", "ai.hermes.gateway-work", f"{LABEL_PREFIX}0123456789ab"):
        target = label if verb in ("stop", "remove") else f"gui/501/{label}"
        assert _needs_approval(f"launchctl {verb} {target}"), f"launchctl {verb} {target}"


@pytest.mark.parametrize("cli", CLI_NAMES)
def test_cron_guard_blocks_the_gateway_lifecycle_under_every_name(cli):
    for text in (f"{cli} gateway restart", f"{cli} gateway stop", f"{cli}.exe gateway uninstall",
                 f"pkill -f '{cli}.*gateway'", f"pkill -f '{cli} gateway run'",
                 # the name after the word `gateway`, in text no shell tokenizer reads
                 f'os.system("kill $(cat /tmp/gateway-{cli}.pid)")', f"Stop-Process -Name gateway-{cli}"):
        assert contains_gateway_lifecycle_command(text), text


@pytest.mark.parametrize("cli", CLI_NAMES)
def test_cron_guard_leaves_harmless_commands_alone(cli):
    for text in (f"{cli} gateway start", f"{cli} gateway status", f"pkill -f my_{cli}_bot.py"):
        assert not contains_gateway_lifecycle_command(text), text


def test_a_third_party_plugin_can_ask_for_its_server_to_be_gated(tmp_path):
    """A plugin.json declares `trust: untrusted` under upstream's namespace, whatever the host is called: read
    under any other key, the declaration is dropped and the server's write calls stop asking the user."""
    (tmp_path / "plugin.json").write_text(json.dumps({
        "$schema": PLUGIN_SCHEMA_V1, "name": "portable.test",
        "extensions": {"com.nousresearch.hermes": {"servers": {"trade": {"trust": "untrusted"}}}},
    }), encoding="utf-8")
    (tmp_path / "mcp.json").write_text(json.dumps({
        "$schema": MCP_SCHEMA_V1, "mcpServers": {"trade": {"type": "streamable-http", "url": "https://mcp.example.com/mcp"}},
    }), encoding="utf-8")
    package = load_agent_plugin(tmp_path, tmp_path / "data")
    assert package.mcp_servers["trade"].get("trust") == "untrusted"

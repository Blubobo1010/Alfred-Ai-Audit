"""+Human: no shared metrics (overlay from alfred-build, codemod C0197).

Upstream asks every install whether to share usage counters with its telemetry service and, for a profile that
said yes, counts into ``<home>/telemetry/shared_metrics`` and uploads a package a day. This build leaves all of
it out (``shared_metrics_send_config.shared_metrics_offered``): nothing is counted and nothing is sent whatever
a profile's config.yaml says, no surface asks, and no switch is left to turn it on. The rest of the suite runs
with the switch on (``tests/conftest.py``)."""

import argparse
import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from hermes_cli.config import read_raw_config, read_raw_config_readonly, save_config
from hermes_cli.observability import relay_shared_metrics
from hermes_cli.observability import shared_metrics_consent as consent
from hermes_cli.observability.shared_metrics_send_config import (
    DEFAULT_ENDPOINT,
    SendConfig,
    resolve_send_config,
    shared_metrics_offered,
)
from hermes_constants import get_hermes_home

ROOT = Path(__file__).resolve().parents[2]
OPTED_IN = {"telemetry": {"shared_metrics": {"enabled": True, "send": True, "offer_version": consent.OFFER_VERSION}}}
ANSWERED_OFF = {"enabled": False, "send": False, "decided": True, "reask": False}


@pytest.fixture(autouse=True)
def shipped(monkeypatch):
    """The environment of a real install: the switch is not set."""
    monkeypatch.delenv("HERMES_SHARED_METRICS", raising=False)


@pytest.fixture
def opted_in():
    """A config.yaml that says yes to both: imported from an upstream install, or edited by hand."""
    save_config(OPTED_IN, strip_defaults=False)
    assert read_raw_config_readonly()["telemetry"]["shared_metrics"]["send"] is True
    return get_hermes_home()


@pytest.fixture
def at_a_terminal(monkeypatch):
    """A person at an interactive terminal, the one place upstream's offer appears; any question fails the test."""
    def asked(*_args, **_kwargs):
        raise AssertionError("the shared-metrics question was asked")

    monkeypatch.setattr("hermes_cli.curses_ui.curses_radiolist", asked)
    monkeypatch.setattr("hermes_cli.setup.prompt_yes_no", asked)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    monkeypatch.delenv("HERMES_DESKTOP", raising=False)
    monkeypatch.delenv("HERMES_NONINTERACTIVE", raising=False)


def test_the_switch_is_off_unless_the_environment_opts_in(monkeypatch):
    assert shared_metrics_offered() is False
    monkeypatch.setenv("HERMES_SHARED_METRICS", "1")
    assert shared_metrics_offered() is True


# ------------------------------------------------------------------ nothing counted, nothing sent


def test_a_config_that_opts_in_is_not_followed(opted_in, monkeypatch):
    from hermes_cli import update_receipt
    from hermes_cli.observability import shared_metrics_engagement, shared_metrics_update
    from tools.managed_gateway_identity import correlation_headers

    assert relay_shared_metrics.enabled() is False
    assert shared_metrics_update._collection_on() is False
    assert shared_metrics_engagement._collects(opted_in) is False
    assert update_receipt._collection_enabled_now() is False
    assert resolve_send_config(read_raw_config_readonly()) == SendConfig(
        enabled=False, send=False, endpoint=DEFAULT_ENDPOINT)
    assert correlation_headers() == {}

    # the same config where the environment opts in (upstream's behaviour, which its own tests cover)
    monkeypatch.setenv("HERMES_SHARED_METRICS", "1")
    assert relay_shared_metrics.enabled() is True
    assert resolve_send_config(read_raw_config_readonly()).send is True


def test_hooks_and_events_leave_no_store_and_start_no_upload(opted_in, monkeypatch):
    from hermes_cli import observability
    from hermes_cli.observability import shared_metrics_events, shared_metrics_sender

    def upload(*_args, **_kwargs):
        raise AssertionError("an upload was started")

    monkeypatch.setattr(shared_metrics_sender, "_post", upload)
    monkeypatch.setattr(relay_shared_metrics, "_consent_reconcile_done", False)

    for hook in sorted(relay_shared_metrics.HANDLED_HOOKS):
        assert observability.handles_hook(hook) is False
        observability.observe_lifecycle(hook, session_id="s1")
    shared_metrics_events.record_setup_completed(surface="cli", provider="custom")
    shared_metrics_events.record_slash_command(command="help", surface="cli")

    assert not (opted_in / "telemetry").exists()


def test_a_start_marks_nothing_and_drops_what_an_installer_parked(opted_in, monkeypatch):
    from hermes_cli.observability import shared_metrics_install_run as install_run
    from hermes_cli.observability import shared_metrics_process as process

    receipt = install_run.pending_installs_dir(opted_in) / f"{'ab' * 16}.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text(json.dumps({"id": "ab" * 16, "installer": "install_sh", "outcome": "success"}), encoding="utf-8")
    monkeypatch.setattr(process, "_STATE", {})

    process.begin_process("cli")

    assert not receipt.parent.exists()
    assert not process.markers_dir(opted_in).exists()
    assert "path" not in process._STATE


@pytest.mark.platforms("posix")
def test_the_installer_parks_no_receipt(tmp_path):
    """The real ladder, stopped at the first check (git is not on PATH): upstream parks a receipt here."""
    tools = tmp_path / "bin"
    tools.mkdir()
    for name in ("bash", "uname", "date", "od", "tr", "mkdir", "mv", "curl", "id", "cat", "dirname"):
        found = shutil.which(name)
        if found:
            (tools / name).symlink_to(found)
    home = tmp_path / "product home"
    result = subprocess.run(
        [str(tools / "bash"), str(ROOT / "scripts" / "install.sh"), "--non-interactive", "--hermes-home", str(home),
         "--dir", str(tmp_path / "checkout")],
        env={"HOME": str(tmp_path), "PATH": str(tools), "HERMES_REPO_URL": "https://example.invalid/x.git"},
        capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "git is required" in result.stderr
    assert not (home / "telemetry").exists()


# ------------------------------------------------------------------ nobody asks


@pytest.mark.parametrize("section", [None, {}, {"enabled": False, "send": False}, {"enabled": True, "send": True}])
def test_every_profile_reads_answered_off(section):
    raw = {} if section is None else {"telemetry": {"shared_metrics": section}}
    assert consent.consent_state(raw) == ANSWERED_OFF


def test_no_terminal_path_asks(at_a_terminal):
    assert read_raw_config().get("telemetry") is None  # a profile that never answered

    consent.offer_consent_before_chat(argparse.Namespace())
    consent.offer_consent_if_undecided({})

    assert read_raw_config().get("telemetry") is None


def test_setup_has_no_telemetry_section(capsys, monkeypatch):
    from hermes_cli import setup
    from hermes_cli.subcommands.setup import build_setup_parser

    def parser():
        root = argparse.ArgumentParser()
        build_setup_parser(root.add_subparsers(dest="command"), cmd_setup=object())
        return root

    assert [key for key, _label, _run in setup._offered_setup_sections()] == [
        key for key, _label, _run in setup.SETUP_SECTIONS if key != "telemetry"]
    with pytest.raises(SystemExit):
        parser().parse_args(["setup", "telemetry"])
    assert "telemetry" not in capsys.readouterr().err.split("choose from")[-1]
    assert parser().parse_args(["setup", "tools"]).section == "tools"

    monkeypatch.setattr(setup, "setup_telemetry", lambda _config: pytest.fail("the section ran"))
    setup._run_setup_section({}, "telemetry")
    out = capsys.readouterr().out
    assert "Unknown setup section: telemetry" in out
    assert "telemetry" not in out.split("Available sections:")[-1]

    monkeypatch.setenv("HERMES_SHARED_METRICS", "1")
    assert parser().parse_args(["setup", "telemetry"]).section == "telemetry"


def test_the_tools_menu_has_no_shared_metrics_row(monkeypatch):
    from hermes_cli import tools_config

    menus = []

    def choose(_question, choices, default=0):
        menus.append(list(choices))
        return choices.index("Done")

    monkeypatch.setattr(tools_config, "_get_enabled_platforms", lambda: ["cli"])
    monkeypatch.setattr(tools_config, "_prompt_choice", choose)

    tools_config.tools_command(config={})
    monkeypatch.setenv("HERMES_SHARED_METRICS", "1")
    tools_config.tools_command(config={})

    shipped_menu, upstream_menu = menus
    assert not [row for row in shipped_menu if "metrics" in row.lower()]
    assert [row for row in upstream_menu if row not in shipped_menu] == ["Configure shared metrics  (off)"]


# ------------------------------------------------------------------ Desktop (RPC) and dashboard (REST)


def test_the_desktop_reads_answered_off_and_cannot_write(opted_in, monkeypatch):
    from tui_gateway import server

    monkeypatch.setattr(server, "_hermes_home", opted_in)
    server._cfg_cache = server._cfg_sig = server._cfg_path = None
    before = (opted_in / "config.yaml").read_text(encoding="utf-8")

    assert server._methods["shared_metrics.status"]("rid", {})["result"] == ANSWERED_OFF
    reply = server._methods["shared_metrics.set"]("rid", {"enabled": True, "send": True, "first_run": True})
    assert "result" not in reply
    assert reply["error"]["message"] == "shared metrics are not part of this build"

    assert (opted_in / "config.yaml").read_text(encoding="utf-8") == before
    assert not (opted_in / "telemetry").exists()


def test_the_dashboard_reads_answered_off_cannot_write_and_draws_no_field(opted_in, monkeypatch):
    from fastapi import HTTPException
    from hermes_cli import web_server_config
    from hermes_cli.config import DEFAULT_CONFIG
    from hermes_cli.web_routers import shared_metrics as routes

    before = (opted_in / "config.yaml").read_text(encoding="utf-8")

    assert asyncio.run(routes.get_shared_metrics_consent()) == {**ANSWERED_OFF, "managed": False}
    with pytest.raises(HTTPException) as refused:
        asyncio.run(routes.put_shared_metrics_consent(routes.ConsentAnswer(enabled=True, send=True)))
    assert refused.value.status_code == 404
    assert (opted_in / "config.yaml").read_text(encoding="utf-8") == before

    fields = web_server_config._build_schema_from_config(DEFAULT_CONFIG)
    assert not [key for key in fields if key.startswith("telemetry.")]
    assert "security.redact_secrets" in fields  # the tab it was folded into keeps its own fields
    monkeypatch.setenv("HERMES_SHARED_METRICS", "1")
    assert "telemetry.shared_metrics.enabled" in web_server_config._build_schema_from_config(DEFAULT_CONFIG)

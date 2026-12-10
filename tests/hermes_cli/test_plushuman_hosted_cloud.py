"""Nous' hosted cloud is off in this build (``hermes_cli.hosting.hosted_cloud_offered``).

With a Nous login in place the gateway lists no machine, saves no connection and never calls the portal for it;
the sign-in asks for no cloud scope; there is no ``cloud`` command. A cloud connection saved by hand keeps
signing in on its own. The rest of the suite runs with the switch on (``tests/conftest.py``)."""

import threading

import pytest

from tests.hermes_cli.test_cloud_machines import (  # `gateway` and `portal` are fixtures
    INSTALL,
    TEAM_A,
    _boot_gateway_dashboard,
    _expire_install_login,
    _machine,
    _refresh,
    _refresh_scopes,
    gateway,
    portal,
)


@pytest.fixture(autouse=True)
def _hosted_cloud_off(monkeypatch):
    monkeypatch.delenv("HERMES_HOSTED_CLOUD", raising=False)


def _stores(home):
    return sorted(p.name for p in home.iterdir() if p.name in ("gateway-connections.json", "cloud_install_accounts.json"))


def test_a_gateway_with_a_nous_login_lists_and_saves_nothing(gateway, portal):
    (http, home), (server, _url) = gateway, portal
    server.listings[INSTALL] = (200, {"org": TEAM_A, "agents": [_machine("m1", "https://one.example.test")]})

    _boot_gateway_dashboard()
    assert http.get("/api/cloud/machines").json()["accounts"] == []
    assert _refresh(http).json()["accounts"] == []
    for call in (http.get("/api/cloud/agents"), http.post("/api/cloud/agents/m1/start"),
                 http.post("/api/cloud/agents/m1/token")):
        assert call.status_code == 409 and call.json()["detail"]["code"] == "portal_signin_required"

    assert server.seen == []
    assert _stores(home) == []


def test_a_completed_nous_sign_in_lists_nothing(gateway, portal):
    from hermes_cli import web_server_oauth as oauth
    from hermes_cli.anon_sign_in import Completed
    from hermes_cli.cloud_agents import state

    (_http, home), (server, _url) = gateway, portal
    server.listings[INSTALL] = (200, {"org": TEAM_A, "agents": [_machine("m1", "https://one.example.test")]})
    sess = {"status": "pending", "_sign_in": iter([Completed(email="me@example.test")])}
    oauth._oauth_sessions["signin-test"] = sess
    before = set(threading.enumerate())
    try:
        oauth._nous_sign_in_poller("signin-test")
    finally:
        oauth._oauth_sessions.pop("signin-test", None)
    assert sess["status"] == "approved"
    for thread in set(threading.enumerate()) - before:
        thread.join(10)
    state.store.wait_relists(10)

    assert server.seen == []
    assert _stores(home) == []


def test_the_nous_sign_in_asks_for_no_cloud_scope(gateway, portal):
    from hermes_cli.auth import resolve_nous_access_token
    from hermes_cli.auth_nous import nous_install_scope, nous_refresh_scope

    (_http, home), (server, _url) = gateway, portal
    assert nous_install_scope() == "inference:invoke"
    assert nous_install_scope("inference:invoke cloud_agents:manage") == "inference:invoke"
    assert nous_refresh_scope("inference:invoke") is None
    _expire_install_login(home)
    assert resolve_nous_access_token() == INSTALL
    assert _refresh_scopes(server) == [None]


def test_there_is_no_cloud_command(capsys):
    from hermes_cli import main

    parser, _subparsers = main._build_cli_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["cloud", "list"])
    assert "'cloud' is not a " in capsys.readouterr().err  # an unknown command, like any other
    assert "cloud" not in main._BUILTIN_SUBCOMMANDS


def test_a_cloud_connection_saved_by_hand_signs_in_on_its_own(gateway, portal):
    from hermes_cli import gateway_connections as store
    from hermes_cli.cloud_agents import passes

    (_http, _home), (server, _url) = gateway, portal
    saved, _registry = store.save_connection(
        {"kind": "cloud", "label": "Mine", "url": "https://one.example.test", "authMode": "oauth"})
    entry = store.find_connection(saved["id"])

    assert entry["kind"] == "cloud" and "cloudMachineId" not in entry
    assert passes.target(entry) is None  # no machine pass: the relay dials it with the row's own sign-in
    passes.check_dialable(entry)
    passes.check_dialable(entry, background=True)
    assert server.seen == []

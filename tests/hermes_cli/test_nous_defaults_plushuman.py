"""+Human: what upstream switches on for every install and this build leaves off unless the environment opts
in (overlay from alfred-build, codemods C0194 and C0195): Nous' free tier and the default plugin set. The suite's
conftest opts every other test in."""

import pytest
from hermes_cli import anon_auth, default_plugins, setup_quick, welcome_trial


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def shipped(monkeypatch):
    """The environment of a real install: none of the opt-ins."""
    for name in ("HERMES_GUEST_ONBOARDING", "HERMES_DEFAULT_PLUGINS", "HERMES_DISABLE_LAZY_INSTALLS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def at_a_terminal(monkeypatch):
    """Both claim surfaces are satisfied: what still blocks a claim is not where it is asked from."""
    monkeypatch.setattr(anon_auth, "on_local_desktop_backend", lambda: True)
    monkeypatch.setitem(welcome_trial._CLAIM_SURFACES, "cli_setup", ("no person at an interactive terminal", lambda: True))


@pytest.fixture
def no_mint(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("a Nous identity was requested")

    monkeypatch.setattr(anon_auth, "mint_guest", refuse)
    monkeypatch.setattr(anon_auth, "_reconcile_and_provision", refuse)


# ------------------------------------------------------------------ the free tier


def test_the_free_tier_is_off_whatever_the_config_says(home, shipped):
    assert anon_auth.guest_allowed() is False
    (home / "config.yaml").write_text("nous:\n  guest: true\n", encoding="utf-8")
    assert anon_auth.guest_allowed() is False


def test_the_environment_opts_in_and_the_config_still_opts_out(home, shipped, monkeypatch):
    monkeypatch.setenv("HERMES_GUEST_ONBOARDING", "1")
    assert anon_auth.guest_allowed() is True
    (home / "config.yaml").write_text("nous:\n  guest: false\n", encoding="utf-8")
    assert anon_auth.guest_allowed() is False


def test_nothing_claims_a_trial_or_creates_an_identity(home, shipped, at_a_terminal, no_mint):
    for surface in ("desktop", "cli_setup"):
        assert welcome_trial.claim_blocker(surface=surface, configured=False) == "guests are switched off"
        assert welcome_trial.claim_desktop_free_tier(surface=surface) is None
    assert anon_auth.ensure_portal_identity(explicit=True) is None
    assert anon_auth.current_nous_state() is None

    from tools.connectors.gateway.config import ensure_guest_identity, guest_identity_pending
    assert guest_identity_pending() is False
    assert ensure_guest_identity() is None


def test_first_setup_offers_the_users_own_model_first_and_no_free_row(home, shipped, at_a_terminal, monkeypatch):
    assert [key for key, _label in setup_quick.first_run_power_rows({})] == ["own", "portal"]
    # where the free tier is switched on, its row comes first and the user's own model still precedes the portal
    monkeypatch.setenv("HERMES_GUEST_ONBOARDING", "1")
    monkeypatch.setattr(welcome_trial, "_machine_is_used", lambda _assume_fresh: False)
    monkeypatch.setattr(welcome_trial, "provider_configured", lambda: False)
    assert [key for key, _label in setup_quick.first_run_power_rows({})] == ["free", "own", "portal"]


# ------------------------------------------------------------------ the default plugin set


def test_no_catalog_entry_is_a_default(shipped):
    from hermes_cli.plugin_catalog import load_catalog

    marked = [entry for entry in load_catalog() if entry.default]
    assert marked, "the in-tree catalog marks no default any more: this test checks nothing"
    assert default_plugins.default_entries() == []


def test_the_installer_is_denied_and_a_users_own_pick_is_not(home, shipped):
    assert default_plugins.fetch_policy(home) == "denied"
    assert default_plugins.lazy_install_policy(home) == "allowed"
    assert default_plugins.fetch_allowed(home) is True
    (home / "config.yaml").write_text("security:\n  allow_lazy_installs: false\n", encoding="utf-8")
    assert default_plugins.fetch_allowed(home) is False


def test_every_entry_point_skips_without_reading_the_catalog(home, shipped, monkeypatch):
    import pm.plugins_state
    from hermes_cli import plugin_catalog

    def refuse(*_args, **_kwargs):
        raise AssertionError("the plugin catalog was read")

    monkeypatch.setattr(pm.plugins_state, "dependency_homes", lambda: [home])
    for reader in ("load_catalog", "load_catalog_live", "load_catalog_cached", "fetch_live_catalog"):
        monkeypatch.setattr(plugin_catalog, reader, refuse)
    monkeypatch.setattr(default_plugins, "_popen_detached", refuse)

    assert default_plugins.step_install_default_plugins() == {"ok": True, "skipped": "lazy-installs-disabled"}
    assert default_plugins.install_defaults(home)["installed"] == []
    assert default_plugins.spawn_install(home) is False
    code, payload = default_plugins.ensure_defaults(homes=[home], timeout=5)
    assert (code, payload["state"]) == (default_plugins.ENSURE_EXIT_SKIPPED, "skipped")
    assert not list((home / "cache").glob("default-plugins.*")) if (home / "cache").exists() else True

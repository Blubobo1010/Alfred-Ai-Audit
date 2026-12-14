"""No theme or colour of this build is named after Nous: upstream's "Nous blue" accent and the themes built on it
are named after the colour, cobalt. Only what is shown changes: the ids stay, so a saved choice and the model's
``set_theme`` values keep working (overlay from alfred-build; the Desktop and dashboard pickers have their own
tests beside the theme files)."""


def test_the_dashboard_theme_list_names_the_colour():
    from hermes_cli.web_server_dashboard import _BUILTIN_DASHBOARD_THEMES

    themes = {theme["name"]: theme for theme in _BUILTIN_DASHBOARD_THEMES}
    assert themes["nous-blue"]["label"] == "Cobalt"  # same id as upstream, so a saved theme still resolves
    shown = [f"{theme['label']} {theme['description']}" for theme in themes.values()]
    assert not [text for text in shown if "nous" in text.lower()]


def test_the_onboarding_chat_names_the_default_accent_after_the_colour():
    from agent import onboarding_text
    from session_rules import onboarding_flow as flow
    from tools.set_theme_tool import ACCENT_SWATCHES

    facts = flow.Facts(os="macos")
    record = flow.new_record(facts)
    assert not record["picks"].get("accent")  # no accent picked: the theme's own
    record["picks"]["accent"] = None
    said = onboarding_text.reminder("after_theme", record, facts)
    assert said.startswith("Accent Cobalt blue is on") and "nous" not in said.lower()
    assert "nous" in ACCENT_SWATCHES  # the id the model sends is upstream's

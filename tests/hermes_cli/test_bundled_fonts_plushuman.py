"""+Human: no shipped page fetches a font from Google; the faces ship in the package (overlay from alfred-build)."""

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
WEB_FONTS = ROOT / "web" / "public" / "fonts"
DESKTOP_FONTS = ROOT / "apps" / "desktop" / "src" / "fonts"
GOOGLE_FONTS = re.compile(r"fonts\.(googleapis|gstatic)\.com")
FACE_URL = re.compile(r"url\('\./([\w.-]+\.woff2)'\)")
# what each surface is built or rendered from: dashboard, Desktop renderer, sign-in pages, export, Webapp policy
SHIPPED = (
    "web/index.html", "web/src/index.css", "web/src/themes/presets.ts", "web/src/themes/fonts.ts",
    "apps/desktop/index.html", "apps/desktop/src/styles.css", "apps/desktop/src/themes/presets.ts",
    "hermes_cli/dashboard_auth/login_page.py", "hermes_cli/session_export_html.py",
    "hermes_cli/webapp_page_policy.py",
)


def _client(monkeypatch, dist: Path, *, surface=None) -> TestClient:
    from hermes_cli import web_server as server
    from hermes_cli.web_server_dashboard import mount_spa

    (dist / "index.html").write_text((ROOT / "web" / "index.html").read_text(encoding="utf-8"))
    (dist / "assets").mkdir(exist_ok=True)
    app = FastAPI()
    if surface is not None:
        app.state.ui_surface = surface
    app.state.web_dist = dist
    monkeypatch.setattr(server, "app", app)
    monkeypatch.delenv("HERMES_SERVE_HEADLESS", raising=False)
    mount_spa(app)
    return TestClient(app)


@pytest.mark.parametrize("rel", SHIPPED)
def test_no_shipped_source_names_a_google_font_host(rel):
    assert not GOOGLE_FONTS.search((ROOT / rel).read_text(encoding="utf-8"))


@pytest.mark.parametrize(("folder", "sheet"), [(WEB_FONTS, "fonts.css"), (DESKTOP_FONTS, "theme-fonts.css")],
                         ids=["dashboard", "desktop"])
def test_every_face_of_a_sheet_is_a_file_beside_it_with_its_licence(folder, sheet):
    css = (folder / sheet).read_text(encoding="utf-8")
    faces = FACE_URL.findall(css)
    assert faces and "://" not in css and css.count("@font-face") == len(faces)
    for name in faces:
        assert (folder / name).read_bytes()[:4] == b"wOF2", name
    licences = set(re.findall(r"\((\w+-OFL\.txt)\)", css))
    assert licences
    for name in licences:
        assert "SIL OPEN FONT LICENSE Version 1.1" in (folder / name).read_text(encoding="utf-8"), name


def test_the_dashboard_folder_holds_no_face_its_sheet_does_not_name():
    named = set(FACE_URL.findall((WEB_FONTS / "fonts.css").read_text(encoding="utf-8")))
    assert {path.name for path in WEB_FONTS.glob("*.woff2")} == named


@pytest.mark.parametrize("surface", ["webapp", None], ids=["webapp", "dashboard"])
def test_the_sheet_is_served_as_a_stylesheet_without_sign_in(monkeypatch, tmp_path, surface):
    from hermes_cli.dashboard_auth.middleware import _path_is_public

    # an empty dist: the sheet comes from the packaged dashboard or the checkout, as its faces do
    response = _client(monkeypatch, tmp_path, surface=surface).get("/fonts/fonts.css")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/css")
    assert response.content == (WEB_FONTS / "fonts.css").read_bytes()
    assert _path_is_public("/fonts/fonts.css") and _path_is_public("/fonts/mona-sans-latin-wght-normal.woff2")


def test_the_dashboard_page_links_the_sheet_inside_a_proxy_mount(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    assert '<link rel="stylesheet" href="/fonts/fonts.css" />' in client.get("/").text
    proxied = client.get("/", headers={"X-Forwarded-Prefix": "/mount"}).text
    assert 'href="/mount/fonts/fonts.css"' in proxied and 'href="/fonts/' not in proxied
    assert not GOOGLE_FONTS.search(proxied)


def test_sign_in_page_loads_the_bundled_sheet_and_notices_load_nothing():
    from hermes_cli.dashboard_auth import clear_providers, register_provider
    from hermes_cli.dashboard_auth.login_page import (
        render_login_html, render_native_sign_in_done_html, render_private_launch_html)
    from tests.hermes_cli.conftest_dashboard_auth import StubAuthProvider

    clear_providers()
    notices = [render_login_html(), render_private_launch_html(), render_native_sign_in_done_html()]
    register_provider(StubAuthProvider())
    try:
        page, proxied = render_login_html(), render_login_html(prefix="/mount")
    finally:
        clear_providers()
    assert page.count("<link") == 1 and '<link rel="stylesheet" href="/fonts/fonts.css">' in page
    assert 'href="/mount/fonts/fonts.css"' in proxied and '"/fonts/' not in proxied
    for html in (*notices, page, proxied):
        assert not GOOGLE_FONTS.search(html)
    for html in notices:  # rendered without the request's prefix: no root-absolute URL to leave a mount
        assert "<link" not in html and "/fonts/" not in html


def test_an_exported_session_loads_nothing_remote():
    from hermes_cli.session_export_html import HTML_TEMPLATE

    assert "<link" not in HTML_TEMPLATE and "font-src" not in HTML_TEMPLATE
    assert not re.search(r"""(?:href|src)=["']https?://""", HTML_TEMPLATE)
    assert "style-src 'unsafe-inline';" in HTML_TEMPLATE


def test_the_browser_hosted_desktop_policy_allows_no_font_host(monkeypatch, tmp_path):
    response = _client(monkeypatch, tmp_path, surface="webapp").get("/")
    policy = {name: sources for name, *sources in
              (part.split() for part in response.headers["content-security-policy"].split(";") if part.strip())}
    assert policy["style-src"] == ["'self'", "'unsafe-inline'"]
    assert policy["font-src"] == ["'self'", "data:"]

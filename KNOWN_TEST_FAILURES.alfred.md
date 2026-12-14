# Known test failures in +Human (vs. upstream Hermes Agent)

+Human (formerly Alfred) is generated from upstream by `alfred-build`. Upstream's suites run on the generated
tree next to pristine upstream at the same tag (`python -m rebrand trial`, workflows in `ops/trial/` of
alfred-build); what fails on the +Human tree only is either fixed in the generator or listed here with its reason.

Last compared: upstream v1.0.0 (about 100,000 Python tests, 3,140 JS test files), 2026-12-10.

## Python suite

`alfred-ci.yml` with `full-suite` reads this table (`scripts/alfred/known_failures.py`): a slice fails on a test
file without a row, or with more failing tests than its row says. Keep one row per file, the path in backticks.

| Test file | Failing | Why it fails |
|---|---|---|
| `tests/gateway/test_multiplex_api_server_routing.py` | 4 | the fixture spells the default profile's handle `Hermes` (handle `hermes`, kept); the rebrand turns the spelling into the product name |
| `tests/hermes_cli/test_peer_cmd.py` | 2 | same `Hermes` handle spelling, in peer targets (`box/Hermes`) |
| `tests/gateway/test_restart_drain.py` | 1 | the detached restart runs the `hermes` launcher (kept, always installed); the test expects the product CLI |
| `tests/hermes_cli/test_gateway_runtime_ensure.py` | 1 | same: the gateway child is started through the `hermes` launcher |
| `tests/tools/test_bot_mode_dm.py` | 6 | same: deliveries run the `hermes` launcher, the expected argv lists were rewritten to the product CLI |
| `tests/hermes_cli/test_update_fetch_failure_classifier.py` | 1 | pins upstream's installer URL; +Human points at its own installer |
| `tests/gateway/test_estop_interactive_turns.py` | 1 | reads the docs site (`website/`, kept pristine and not shipped) for a `plushuman pause` row |
| `tests/hermes_cli/test_gateway_command_parity.py` | 1 | compares a page generated from rebranded sources with its pristine copy under `website/` |
| `tests/hermes_cli/test_plugin_validate_private_imports.py` | 1 | same, for the plugin API page |
| `tests/tools/test_skills_hub.py` | 2 | bundled skills keep upstream's repository as their source (skills.sh namespace); the fixtures were rewritten to the fork |
| `tests/tools/test_skills_upstream_provenance.py` | 1 | same |
| `tests/scripts/test_release_artifacts.py` | 3 | reads upstream's release workflows, which +Human replaces with its own |
| `tests/scripts/test_termux_build_driver.py` | 2 | Termux (Android) release driver: reads the same workflows; Termux builds are not shipped |
| `tests/scripts/test_release_sequencer.py` | 1 | same: reads `stable-release.yml` |
| `tests/scripts/test_stage_apt_repo.py` | 2 | apt repository staging: reads the same workflows; apt packages are not shipped |
| `tests/scripts/test_release_tags.py` | 1 | fixture remaps `https://github.com/NousResearch/` with `pushInsteadOf`; the rebrand rewrites the full repo URL but not the owner-only prefix |
| `tests/hermes_cli/test_session_recovery_lost_and_found.py` | 1 | not the rebrand: fails on pristine upstream too on GitHub's runners (their `sqlite3` CLI) |
| `tests/gateway/test_telegram_rich_messages.py` | 1 | not the rebrand: same kind of wall-clock bound (1.2 s against 1.0 s) |
| `tests/gateway/test_reconnect_inventory_reuse.py` | 1 | not the rebrand: the inventory cache key holds a digest of `config.yaml` while the file is under 2 s old, so the test rebuilds once when it runs past that age; 25 of 90 loaded runs fail on pristine upstream |

Adjusted by a codemod instead of failing:
- `tests/hermes_cli/test_source_release_channels.py`: `test_selected_draft_never_falls_back_to_other_tags` and
  `test_origin_tag_cannot_substitute_a_fork_commit` are skipped. They assume the official repository publishes a
  release pointer on hermes-assets; +Human publishes none and resolves its stable release from GitHub's latest.
- `tests/gateway/test_journey_compress_restart_fifo.py`: compression budget 13000 instead of 12000 tokens. The
  journey is tuned to the size of upstream's prompt; +Human's persona is longer.
- Fixtures that only happen to spell the product name or the launcher: see `neutralise_brand_fixtures` in
  alfred-build's `rebrand/codemods.py`.

Removed from the tree (they test upstream's GitHub workflows, its release plumbing or the docs site, all
replaced): `tests/ci/`, `tests/website/`, `tests/scripts/test_dispatch_log.py`,
`tests/scripts/test_termux_commit_identity.py`, `tests/scripts/test_commit_bundle_entrypoints.py`,
`tests/scripts/test_desktop_build_cache.py`, `tests/scripts/test_signature_cache.py`,
`tests/scripts/test_windows_autoupdate_inspection.py`, `tests/scripts/test_windows_autoupdate_promotion.py`,
`tests/scripts/test_release_waiver.py`, `tests-js/setup-pm-cache.test.mjs`.

On macOS a few more files fail for reasons that are not the rebrand (no `/proc`, a launchd fixture, a real
`~/.hermes` on the machine): judge on Linux.

## JS suites

Not checked by CI (alfred-ci runs the typechecks and the updater tests); compared by hand at each upstream bump.
`apps/shared`, `web`, `ui-tui` and the WhatsApp bridge pass like upstream. These fail on the +Human tree only:

| Test file | Failing | Why it fails |
|---|---|---|
| `apps/desktop/electron/appimage-payload.test.ts` | 2 | Linux packaging paths derive from the product name; +Human ships macOS only |
| `apps/desktop/electron/desktop-uninstall.test.ts` | 2 | same, Linux AppImage and Windows cleanup script |
| `apps/desktop/electron/packaged-working-directory.test.ts` | 1 | same, Windows install folder |
| `apps/desktop/electron/venv-holder-select.test.ts` | 2 | same, Windows paths |
| `apps/desktop/electron/windows-hermes-path.test.ts` | 1 | same, Windows paths |
| `apps/desktop/scripts/batch-sign-binaries.test.mjs` | 1 | same: `+Human.exe` sorts differently from `Hermes.exe` |
| `apps/desktop/e2e/update/harness.unit.test.ts` | 2 | the update harness looks for the packaged Linux executable by upstream's name |
| `apps/desktop/electron/product-identity.test.ts` | 5 | identities of the variants +Human does not build (canary, light, store) |
| `apps/desktop/scripts/commit-stamp-identity.test.mjs` | 1 | same: commit-build launcher names |
| `apps/desktop/scripts/local-pack-publish.test.mjs` | 1 | pins upstream's repository as the publish target |
| `tests-js/notarize.test.mjs` | 1 | on purpose: an Accepted submission ships unstapled when Apple stays unreachable (codemod C0095); upstream fails the build |
| `apps/desktop/src/app/messaging/index.test.tsx` | 1 | on purpose: the managed Telegram bot is a Nous service and its quick setup is off (C0050) |
| `apps/desktop/electron/spellcheck-dictionary-ipc.test.ts` | 2 | the fixture adds the product name to the dictionary; `+Human` is not a word |
| `apps/desktop/src/lib/find-in-page-scope.test.ts` | 2 | the fixture searches the product name in another case |
| `apps/desktop/src/plugins/hermes-bots/data.identity.test.ts` | 1 | the reserved mention is the default agent's handle `hermes` (kept), not the product name |
| `apps/desktop/src/plugins/hermes-bots/cron-prompt.test.ts` | 1 | the test's own parser looks for the `hermes` launcher in the generated prompt |
| `tests-js/install-known-failures.test.ts` | 1 | matches upstream's own past installer failures by name |

Not the rebrand: on GitHub's runners `apps/desktop/electron/updater/checkout-source.test.ts` and one test of
`tests-js/product-builders.test.mjs` take 20 to 27 s of their 30 s limit on pristine upstream too, and time out on
a slower runner.

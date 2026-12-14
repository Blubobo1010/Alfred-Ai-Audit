"""``plushuman setup`` subcommand parser."""

from __future__ import annotations

from typing import Callable


def build_setup_parser(subparsers, *, cmd_setup: Callable) -> None:
    """Attach the ``setup`` subcommand to ``subparsers``."""
    from hermes_cli.observability.shared_metrics_send_config import shared_metrics_offered

    # shared metrics are no part of this build: no `telemetry` section unless the environment opts in
    sections = ["model", "name", "tts", "terminal", "gateway", "tools", "telemetry", "agent"]
    if not shared_metrics_offered():
        sections.remove("telemetry")
    setup_parser = subparsers.add_parser(
        "setup", help="Interactive setup wizard",
        description="Configure +Human with an interactive wizard. "
        "Run a specific section: "
        "plushuman setup " + "|".join(sections))
    setup_parser.add_argument(
        "section", nargs="?",
        choices=sections,
        default=None, help="Run a specific setup section instead of the full wizard")
    setup_parser.add_argument(
        "--non-interactive", action="store_true",
        help="Non-interactive mode (use defaults/env vars)")
    setup_parser.add_argument(
        "--reset", action="store_true", help="Reset configuration to defaults")
    setup_parser.add_argument(
        "--reconfigure", action="store_true",
        help="(Default on existing installs.) Re-run the full wizard, "
        "showing current values as defaults. Kept for backwards "
        "compatibility — a bare 'plushuman setup' now does this.")
    setup_parser.add_argument(
        "--quick", action="store_true",
        help="On existing installs: only prompt for items that are missing "
        "or unset, instead of running the full reconfigure wizard.")
    setup_parser.add_argument(
        "--portal", action="store_true",
        help="One-shot Nous Portal setup: log in via OAuth, pick a Nous "
        "model, set Nous as the inference provider, and opt into the Tool "
        "Gateway. Skips the rest of the wizard.")
    setup_parser.set_defaults(func=cmd_setup)

"""AutoForge TUI entry point.

Run with::

    python -m tui
    python -m tui --url http://127.0.0.1:9999
"""

from __future__ import annotations

import argparse


def main() -> None:
    """Parse CLI arguments and launch the AutoForge TUI."""
    parser = argparse.ArgumentParser(
        prog="autoforge-tui",
        description="AutoForge Terminal User Interface",
    )
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8888",
        help="AutoForge server URL (default: http://127.0.0.1:8888)",
    )
    args = parser.parse_args()

    from tui.app import AutoForgeApp

    app = AutoForgeApp(base_url=args.url)
    app.run()


if __name__ == "__main__":
    main()

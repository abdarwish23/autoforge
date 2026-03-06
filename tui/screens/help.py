"""
Help Screen
=============

Keyboard shortcuts overlay showing all available bindings.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Label, Static

SHORTCUTS = [
    ("Global", [
        ("?", "Show this help"),
        (",", "Open settings"),
        ("Esc", "Go back / close modal"),
        ("q", "Quit application"),
    ]),
    ("Dashboard", [
        ("s", "Start / Stop agent"),
        ("p", "Pause / Resume agent"),
        ("n", "Add new feature"),
        ("Enter", "View feature details"),
        ("a", "Open assistant chat"),
        ("d", "Toggle log viewer"),
        ("r", "Refresh data"),
    ]),
    ("Project Selector", [
        ("n", "Create new project"),
        ("d", "Delete project"),
        ("Enter", "Open project"),
        ("r", "Refresh list"),
    ]),
    ("Feature Detail", [
        ("s", "Skip feature"),
        ("Del", "Delete feature"),
        ("Esc", "Close"),
    ]),
]


class HelpScreen(ModalScreen[None]):
    """Keyboard shortcuts help overlay."""

    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
        Binding("question_mark", "dismiss", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="help-modal"):
            yield Label("  ⌨  Keyboard Shortcuts", id="help-title")
            for section, bindings in SHORTCUTS:
                yield Static(
                    f"\n  [bold #4493f8]── {section} ──[/bold #4493f8]",
                    markup=True,
                )
                for key, desc in bindings:
                    yield Static(
                        f"   [reverse #4493f8] {key:>7} [/reverse #4493f8]  {desc}",
                        markup=True,
                    )
            yield Static("")
            yield Static(
                "  [dim]Press  Esc  or  ?  to close[/dim]",
                markup=True,
            )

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
        ("q", "Quit application"),
        ("Escape", "Go back / close modal"),
        ("?", "Show this help"),
        (",", "Open settings"),
        ("r", "Refresh data"),
    ]),
    ("Dashboard", [
        ("d", "Toggle log viewer"),
        ("g", "Toggle graph/table view"),
        ("n", "Add new feature"),
        ("s", "Start/Stop agent"),
        ("p", "Pause/Resume agent"),
        ("Enter", "View feature details"),
    ]),
    ("Project Selector", [
        ("n", "Create new project"),
        ("d", "Delete project"),
        ("Enter", "Select project"),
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
            yield Label("Keyboard Shortcuts", id="help-title")
            yield Static("")
            for section, bindings in SHORTCUTS:
                yield Static(f"  [bold]{section}[/bold]", markup=True)
                for key, desc in bindings:
                    yield Static(f"    [cyan]{key:>10}[/cyan]  {desc}", markup=True)
                yield Static("")
            yield Static("  Press [bold]Escape[/bold] or [bold]?[/bold] to close", markup=True)

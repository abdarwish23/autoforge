"""
Feature Detail Screen
======================

Modal overlay showing full details of a single feature: its status,
category, priority, description, implementation steps, and dependencies.
Provides actions to skip or delete the feature.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from tui.constants import STATUS_COLORS


class FeatureDetailScreen(ModalScreen[bool]):
    """Feature detail view with skip and delete actions.

    Dismisses with ``True`` if the feature was modified (skipped/deleted)
    so the caller can refresh data, or ``False`` if the user just closed it.
    """

    BINDINGS = [
        Binding("escape", "dismiss_close", "Close"),
        Binding("s", "skip_feature", "Skip"),
        Binding("delete", "delete_feature", "Delete"),
    ]

    def __init__(self, feature: dict) -> None:
        super().__init__()
        self.feature = feature

    # ------------------------------------------------------------------
    # Status derivation
    # ------------------------------------------------------------------

    def _get_status(self) -> str:
        """Derive a status label from the feature's boolean flags."""
        if self.feature.get("passes"):
            return "done"
        if self.feature.get("needs_human_input"):
            return "needs_human_input"
        if self.feature.get("in_progress"):
            return "in_progress"
        if self.feature.get("blocked"):
            return "blocked"
        return "pending"

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        f = self.feature
        status = self._get_status()
        color = STATUS_COLORS.get(status, "white")

        with VerticalScroll(id="feature-detail"):
            yield Label(
                f"Feature #{f['id']}: {f['name']}",
                id="feature-title",
            )
            yield Static(
                f"Status: [{color}]{status.upper()}[/{color}]",
                markup=True,
            )
            yield Static(f"Category: {f.get('category', 'N/A')}")
            yield Static(f"Priority: {f.get('priority', 'N/A')}")
            yield Static("")

            yield Label("Description:", classes="detail-field-label")
            yield Static(
                f.get("description", "No description"),
                classes="detail-field-value",
            )
            yield Static("")

            yield Label("Steps:", classes="detail-field-label")
            steps = f.get("steps", [])
            if steps:
                for i, step in enumerate(steps, 1):
                    yield Static(
                        f"  {i}. {step}", classes="detail-field-value"
                    )
            else:
                yield Static("  (none)", classes="detail-field-value")
            yield Static("")

            deps = f.get("dependencies", [])
            deps_text = ", ".join(str(d) for d in deps) if deps else "None"
            yield Static(f"Dependencies: {deps_text}")

            # Human input request details, if present
            if f.get("human_input_request"):
                yield Static("")
                yield Label(
                    "Human Input Requested:", classes="detail-field-label"
                )
                req = f["human_input_request"]
                yield Static(
                    f"  {req.get('prompt', '')}",
                    classes="detail-field-value",
                )

            yield Static("")
            with Horizontal(id="feature-actions"):
                yield Button("Skip", variant="warning", id="btn-skip")
                yield Button("Delete", variant="error", id="btn-delete")
                yield Button("Close", variant="default", id="btn-close")

    # ------------------------------------------------------------------
    # Button handlers
    # ------------------------------------------------------------------

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Route button presses to the appropriate action."""
        if event.button.id == "btn-skip":
            await self._do_skip()
        elif event.button.id == "btn-delete":
            await self._do_delete()
        elif event.button.id == "btn-close":
            self.dismiss(False)

    async def _do_skip(self) -> None:
        """Skip this feature via the API and dismiss."""
        project = self.app.selected_project  # type: ignore[attr-defined]
        fid = self.feature["id"]
        try:
            await self.app.api.skip_feature(project, fid)  # type: ignore[attr-defined]
            self.notify("Feature skipped", severity="information")
            self.dismiss(True)
        except Exception as exc:
            self.notify(f"Error skipping feature: {exc}", severity="error")

    async def _do_delete(self) -> None:
        """Delete this feature via the API and dismiss."""
        project = self.app.selected_project  # type: ignore[attr-defined]
        fid = self.feature["id"]
        try:
            await self.app.api.delete_feature(project, fid)  # type: ignore[attr-defined]
            self.notify("Feature deleted", severity="information")
            self.dismiss(True)
        except Exception as exc:
            self.notify(f"Error deleting feature: {exc}", severity="error")

    # ------------------------------------------------------------------
    # Binding actions
    # ------------------------------------------------------------------

    async def action_dismiss_close(self) -> None:
        """Close the modal without changes."""
        self.dismiss(False)

    async def action_skip_feature(self) -> None:
        """Skip the feature via keyboard shortcut."""
        await self._do_skip()

    async def action_delete_feature(self) -> None:
        """Delete the feature via keyboard shortcut."""
        await self._do_delete()

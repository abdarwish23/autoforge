"""
Add Feature Screen
===================

Modal form for creating a new feature on the active project. Collects
category, name, description, implementation steps, and optional
dependency IDs, then calls the create_feature API endpoint.

Dismisses with ``True`` on success so the caller can refresh the
feature list, or ``False`` on cancel.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, TextArea


class AddFeatureScreen(ModalScreen[bool]):
    """Form modal for creating a new feature."""

    BINDINGS = [
        Binding("escape", "dismiss_cancel", "Cancel"),
    ]

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        with Vertical(id="add-feature-form"):
            yield Label("Add New Feature", id="add-feature-title")

            yield Label("Category:")
            yield Input(
                placeholder="e.g., Authentication", id="feat-category"
            )

            yield Label("Name:")
            yield Input(
                placeholder="e.g., User Login Form", id="feat-name"
            )

            yield Label("Description:")
            yield TextArea(id="feat-description")

            yield Label("Steps (one per line):")
            yield TextArea(id="feat-steps")

            yield Label("Dependencies (comma-separated IDs):")
            yield Input(placeholder="e.g., 1, 3, 5", id="feat-deps")

            with Horizontal(id="add-feature-buttons"):
                yield Button(
                    "Create", variant="success", id="btn-create-feature"
                )
                yield Button(
                    "Cancel", variant="default", id="btn-cancel-feature"
                )

    # ------------------------------------------------------------------
    # Button handlers
    # ------------------------------------------------------------------

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Route button presses to create or cancel."""
        if event.button.id == "btn-create-feature":
            await self._create_feature()
        elif event.button.id == "btn-cancel-feature":
            self.dismiss(False)

    # ------------------------------------------------------------------
    # Feature creation
    # ------------------------------------------------------------------

    async def _create_feature(self) -> None:
        """Validate inputs and call the create_feature API."""
        category = self.query_one("#feat-category", Input).value.strip()
        name = self.query_one("#feat-name", Input).value.strip()
        description = self.query_one("#feat-description", TextArea).text.strip()
        steps_text = self.query_one("#feat-steps", TextArea).text.strip()
        deps_text = self.query_one("#feat-deps", Input).value.strip()

        # Validate required fields
        if not category:
            self.notify("Category is required", severity="error")
            self.query_one("#feat-category", Input).focus()
            return
        if not name:
            self.notify("Name is required", severity="error")
            self.query_one("#feat-name", Input).focus()
            return

        # Parse steps: split on newlines, discard empty lines
        steps: list[str] = []
        if steps_text:
            steps = [s.strip() for s in steps_text.split("\n") if s.strip()]

        # Parse dependency IDs as a comma-separated list of integers
        deps: list[int] = []
        if deps_text:
            try:
                deps = [
                    int(d.strip())
                    for d in deps_text.split(",")
                    if d.strip()
                ]
            except ValueError:
                self.notify(
                    "Dependencies must be comma-separated numbers",
                    severity="error",
                )
                self.query_one("#feat-deps", Input).focus()
                return

        feature_data: dict = {
            "category": category,
            "name": name,
            "description": description,
            "steps": steps,
        }
        if deps:
            feature_data["dependencies"] = deps

        try:
            await self.app.api.create_feature(  # type: ignore[attr-defined]
                self.app.selected_project,  # type: ignore[attr-defined]
                feature_data,
            )
            self.notify(f"Feature '{name}' created!", severity="information")
            self.dismiss(True)
        except Exception as exc:
            self.notify(f"Error creating feature: {exc}", severity="error")

    # ------------------------------------------------------------------
    # Binding actions
    # ------------------------------------------------------------------

    def action_dismiss_cancel(self) -> None:
        """Close the modal without creating a feature."""
        self.dismiss(False)

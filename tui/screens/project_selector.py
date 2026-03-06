"""
Project Selector Screen
=======================

First screen users see when launching the TUI.  Displays a table of
registered projects with progress bars, and provides actions to create,
delete, refresh, or select a project.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Input, Label, Static

from tui.api_client import APIError
from tui.models import ProjectSummary

# ============================================================================
# Helpers
# ============================================================================

# Width of the unicode block progress bar (in characters)
_PROGRESS_BAR_WIDTH = 10


def _build_progress_text(stats: ProjectSummary | dict) -> str:  # type: ignore[type-arg]
    """Build a ``████░░ 12/25`` style progress string from project stats.

    Accepts either a ``ProjectSummary`` model (with a nested ``stats``
    attribute) or a raw dict from the API.
    """
    if isinstance(stats, dict):
        passing = stats.get("passing", 0)
        total = stats.get("total", 0)
        percentage = stats.get("percentage", 0.0)
    else:
        passing = stats.passing
        total = stats.total
        percentage = stats.percentage

    filled = int(_PROGRESS_BAR_WIDTH * percentage / 100) if total > 0 else 0
    bar = "\u2588" * filled + "\u2591" * (_PROGRESS_BAR_WIDTH - filled)
    return f"{bar} {passing}/{total}"


def _project_status_label(has_spec: bool) -> str:
    """Return a human-readable status string for a project."""
    return "ready" if has_spec else "no spec"


# ============================================================================
# Project Selector Screen
# ============================================================================


class ProjectSelectorScreen(Screen):
    """Main project selection screen.

    Lists all registered projects with their progress and provides
    keyboard shortcuts for common actions.
    """

    BINDINGS = [
        Binding("n", "new_project", "New Project"),
        Binding("enter", "select_project", "Open"),
        Binding("d", "delete_project", "Delete"),
        Binding("r", "refresh", "Refresh"),
        Binding("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Static(
            "  [bold]⚡ AutoForge[/bold]  [dim]─  Autonomous Coding Agent[/dim]",
            id="selector-logo",
            markup=True,
        )
        yield Static(
            "  Select a project to open it, or click [bold]New Project[/bold] below.",
            id="selector-subtitle",
            markup=True,
        )
        with Vertical(id="selector-body"):
            yield DataTable(id="project-table")
            yield Static(
                "\n"
                "  [bold #4493f8]No projects yet![/bold #4493f8]\n\n"
                "  Click  [reverse] New Project [/reverse]  below,\n"
                "  or press  [reverse] N [/reverse]  to get started.",
                id="selector-empty-state",
                markup=True,
            )
        with Horizontal(id="selector-actions"):
            yield Button("⊕  New Project", id="btn-selector-new", variant="success")
            yield Button("⟳  Refresh", id="btn-selector-refresh", variant="default")
        yield Footer()

    async def on_mount(self) -> None:
        """Set up the table columns and load project data."""
        table = self.query_one("#project-table", DataTable)
        table.add_columns("Name", "Path", "Progress", "Status")
        table.cursor_type = "row"
        # Hide empty state until we know whether projects exist
        self.query_one("#selector-empty-state", Static).display = False
        await self.load_projects()

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    async def load_projects(self) -> None:
        """Fetch projects from the API and populate the table."""
        table = self.query_one("#project-table", DataTable)
        empty_state = self.query_one("#selector-empty-state", Static)
        table.clear()

        try:
            projects: list[dict] = await self.app.api.list_projects()  # type: ignore[attr-defined]
        except APIError as exc:
            self.notify(f"API error: {exc.detail}", severity="error")
            return
        except Exception as exc:
            self.notify(f"Error loading projects: {exc}", severity="error")
            return

        if not projects:
            table.display = False
            empty_state.display = True
            return

        table.display = True
        empty_state.display = False

        for project in projects:
            name: str = project["name"]
            path: str = project.get("path", "")
            raw_stats = project.get("stats", {})
            has_spec: bool = project.get("has_spec", False)

            progress_text = _build_progress_text(raw_stats)
            status_text = _project_status_label(has_spec)

            table.add_row(name, path, progress_text, status_text, key=name)

    # ------------------------------------------------------------------
    # Row helpers
    # ------------------------------------------------------------------

    def _get_selected_project_name(self) -> str | None:
        """Return the key (project name) of the currently highlighted row.

        Returns ``None`` if the table is empty or the placeholder row
        is selected.
        """
        table = self.query_one("#project-table", DataTable)
        if table.row_count == 0:
            return None
        row_key, _ = table.coordinate_to_cell_key(table.cursor_coordinate)
        if row_key is None or row_key.value == "empty":
            return None
        return str(row_key.value)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    async def action_select_project(self) -> None:
        """Select the highlighted project and navigate to it."""
        project_name = self._get_selected_project_name()
        if project_name is not None:
            # Delegate to the app-level handler which manages screen transitions
            await self.app.select_project(project_name)  # type: ignore[attr-defined]

    async def on_data_table_row_selected(
        self, event: DataTable.RowSelected
    ) -> None:
        """Handle double-click / Enter on a table row."""
        if event.row_key and event.row_key.value != "empty":
            await self.app.select_project(str(event.row_key.value))  # type: ignore[attr-defined]

    async def action_new_project(self) -> None:
        """Push the new-project creation modal."""
        self.app.push_screen(
            NewProjectModal(), callback=self._handle_new_project_result
        )

    async def _handle_new_project_result(self, created: bool | None) -> None:
        """Reload the project list if a new project was created."""
        if created:
            await self.load_projects()

    async def action_delete_project(self) -> None:
        """Confirm and delete the highlighted project."""
        project_name = self._get_selected_project_name()
        if project_name is None:
            return
        self.app.push_screen(
            ConfirmDeleteModal(project_name),
            callback=self._handle_delete_result,
        )

    async def _handle_delete_result(self, deleted: bool | None) -> None:
        """Reload the project list if a project was deleted."""
        if deleted:
            await self.load_projects()

    async def action_refresh(self) -> None:
        """Reload the project list from the server."""
        await self.load_projects()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Route selector action buttons."""
        if event.button.id == "btn-selector-new":
            await self.action_new_project()
        elif event.button.id == "btn-selector-refresh":
            await self.action_refresh()


# ============================================================================
# New Project Modal
# ============================================================================


class NewProjectModal(Screen):
    """Modal screen for creating a new project.

    Collects a project name and filesystem path, then calls the
    ``create_project`` API endpoint.
    """

    BINDINGS = [
        Binding("escape", "dismiss_modal", "Cancel"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="new-project-dialog"):
            yield Label("Create New Project", id="new-project-title")
            yield Label("Project Name:")
            yield Input(
                placeholder="my-awesome-app", id="project-name-input"
            )
            yield Label("Project Path:")
            yield Input(
                placeholder="/home/user/projects/my-app",
                id="project-path-input",
            )
            with Horizontal(id="new-project-buttons"):
                yield Button(
                    "Create", variant="success", id="btn-create"
                )
                yield Button(
                    "Cancel", variant="default", id="btn-cancel"
                )

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle Create / Cancel button clicks."""
        if event.button.id == "btn-create":
            await self._do_create()
        elif event.button.id == "btn-cancel":
            self.dismiss(False)

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Allow Enter to advance between fields or trigger creation."""
        if event.input.id == "project-name-input":
            self.query_one("#project-path-input", Input).focus()
        elif event.input.id == "project-path-input":
            await self._do_create()

    async def _do_create(self) -> None:
        """Validate inputs and call the create_project API."""
        name = self.query_one("#project-name-input", Input).value.strip()
        path = self.query_one("#project-path-input", Input).value.strip()

        if not name:
            self.notify("Project name is required", severity="error")
            return
        if not path:
            self.notify("Project path is required", severity="error")
            return

        try:
            await self.app.api.create_project(name, path)  # type: ignore[attr-defined]
            self.notify(f"Project '{name}' created!", severity="information")
            self.dismiss(True)
        except APIError as exc:
            self.notify(f"API error: {exc.detail}", severity="error")
        except Exception as exc:
            self.notify(f"Error: {exc}", severity="error")

    def action_dismiss_modal(self) -> None:
        """Close the modal without creating a project."""
        self.dismiss(False)


# ============================================================================
# Confirm Delete Modal
# ============================================================================


class ConfirmDeleteModal(Screen):
    """Confirmation dialog for deleting a project from the registry.

    Only removes the registry entry -- project files on disk are left
    untouched.
    """

    BINDINGS = [
        Binding("escape", "dismiss_cancel", "Cancel"),
        Binding("y", "confirm", "Yes"),
        Binding("n", "dismiss_cancel", "No"),
    ]

    def __init__(self, project_name: str) -> None:
        super().__init__()
        self.project_name = project_name

    def compose(self) -> ComposeResult:
        with Container(id="confirm-dialog"):
            yield Label(
                f"Delete project '{self.project_name}'?",
                id="confirm-message",
            )
            yield Label(
                "This only removes the registry entry, not project files."
            )
            with Horizontal(id="confirm-buttons"):
                yield Button(
                    "Delete", variant="error", id="btn-confirm-delete"
                )
                yield Button(
                    "Cancel", variant="default", id="btn-confirm-cancel"
                )

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle Delete / Cancel button clicks."""
        if event.button.id == "btn-confirm-delete":
            await self._do_delete()
        else:
            self.dismiss(False)

    async def _do_delete(self) -> None:
        """Call the delete_project API and dismiss with a success flag."""
        try:
            await self.app.api.delete_project(self.project_name)  # type: ignore[attr-defined]
            self.notify(
                f"Deleted '{self.project_name}'", severity="information"
            )
            self.dismiss(True)
        except APIError as exc:
            self.notify(f"API error: {exc.detail}", severity="error")
            self.dismiss(False)
        except Exception as exc:
            self.notify(f"Error: {exc}", severity="error")
            self.dismiss(False)

    async def action_confirm(self) -> None:
        """Keyboard shortcut (Y) to confirm deletion."""
        await self._do_delete()

    def action_dismiss_cancel(self) -> None:
        """Keyboard shortcut (N / Escape) to cancel deletion."""
        self.dismiss(False)

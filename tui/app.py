"""
AutoForge TUI Application
==========================

Main Textual application class that coordinates screens, API client,
and WebSocket connection. Acts as the central hub -- delegates all
actual rendering to screen classes to stay lean and focused.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.message import Message
from textual.widgets import Footer, Header

from tui.api_client import AutoForgeAPI
from tui.ws_client import WebSocketManager

# ============================================================================
# Custom Messages
# ============================================================================


class WSEvent(Message):
    """Posted to the active screen when a WebSocket event arrives.

    Attributes:
        event_type: One of "progress", "agent_status", "log",
                    "agent_update", "orchestrator_update", "feature_update",
                    "dev_log", "dev_server_status", "connected", "disconnected".
        data: The corresponding dataclass payload from ws_client, or None
              for "connected"/"disconnected" events.
    """

    def __init__(self, event_type: str, data: Any) -> None:
        super().__init__()
        self.event_type = event_type
        self.data = data


# ============================================================================
# Application
# ============================================================================


class AutoForgeApp(App[None]):
    """AutoForge Terminal User Interface.

    Manages the lifecycle of the API client and WebSocket connection,
    provides keybindings for global actions, and coordinates screen
    transitions between the project selector and dashboard.
    """

    TITLE = "AutoForge"
    SUB_TITLE = "Autonomous Coding Agent"
    CSS_PATH = Path("tui.tcss")

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("escape", "go_back", "Back"),
        Binding("question_mark", "show_help", "Help"),
        Binding("comma", "open_settings", "Settings"),
        Binding("d", "toggle_logs", "Logs", show=True),
        Binding("g", "toggle_view", "Graph/Table"),
        Binding("n", "add_feature", "New Feature"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self, base_url: str = "http://127.0.0.1:8888") -> None:
        super().__init__()
        self.base_url = base_url
        self.api = AutoForgeAPI(base_url)
        self.ws = WebSocketManager(base_url)
        self.selected_project: str | None = None

    # ------------------------------------------------------------------
    # Screen registry (lazy imports to avoid circular dependencies)
    # ------------------------------------------------------------------

    SCREENS = {
        "project_selector": "tui.screens.project_selector:ProjectSelectorScreen",
        "dashboard": "tui.screens.dashboard:DashboardScreen",
    }

    # ------------------------------------------------------------------
    # Compose & Lifecycle
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()

    async def on_mount(self) -> None:
        """Initialize the API client and show the project selector."""
        await self.api.connect()
        self.ws.set_callback(self._handle_ws_event)
        self.push_screen("project_selector")

    async def on_unmount(self) -> None:
        """Clean up connections when the app exits."""
        await self.ws.disconnect()
        await self.api.close()

    # ------------------------------------------------------------------
    # WebSocket event bridge
    # ------------------------------------------------------------------

    async def _handle_ws_event(self, event_type: str, data: Any) -> None:
        """Forward WebSocket events as Textual messages to the active screen."""
        event = WSEvent(event_type, data)
        # Post directly to the current screen so it receives the message
        if self.screen is not None:
            self.screen.post_message(event)
        else:
            self.post_message(event)

    # ------------------------------------------------------------------
    # Project selection
    # ------------------------------------------------------------------

    async def select_project(self, project_name: str) -> None:
        """Select a project and transition to the dashboard.

        Called by the project selector screen when the user picks a project.
        Establishes the WebSocket connection for real-time updates.
        """
        self.selected_project = project_name
        self.sub_title = project_name
        await self.ws.connect(project_name)
        self.push_screen("dashboard")

    async def deselect_project(self) -> None:
        """Return to the project selector, tearing down the WS connection."""
        await self.ws.disconnect()
        self.selected_project = None
        self.sub_title = "Autonomous Coding Agent"
        self.pop_screen()

    # ------------------------------------------------------------------
    # Binding actions
    # ------------------------------------------------------------------

    async def action_go_back(self) -> None:
        """Navigate back one screen, or deselect the project from the dashboard."""
        if self.selected_project is not None:
            await self.deselect_project()
        elif len(self.screen_stack) > 1:
            self.pop_screen()

    async def action_open_settings(self) -> None:
        """Open the settings modal screen."""
        from tui.screens.settings import SettingsScreen

        self.push_screen(SettingsScreen())

    async def action_toggle_logs(self) -> None:
        """Toggle the log panel visibility on the current screen."""
        if hasattr(self.screen, "toggle_logs"):
            self.screen.toggle_logs()  # type: ignore[attr-defined]

    async def action_toggle_view(self) -> None:
        """Toggle between table and graph views on the current screen."""
        if hasattr(self.screen, "toggle_view"):
            self.screen.toggle_view()  # type: ignore[attr-defined]

    async def action_add_feature(self) -> None:
        """Open the add-feature form if a project is selected."""
        if self.selected_project is None:
            self.notify("Select a project first.", severity="warning")
            return
        from tui.screens.add_feature import AddFeatureScreen

        self.push_screen(AddFeatureScreen())

    async def action_refresh(self) -> None:
        """Refresh data on the current screen."""
        if hasattr(self.screen, "refresh_data"):
            await self.screen.refresh_data()  # type: ignore[attr-defined]

    async def action_show_help(self) -> None:
        """Show the keyboard shortcuts help overlay."""
        from tui.screens.help import HelpScreen

        self.push_screen(HelpScreen())

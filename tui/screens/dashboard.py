"""
Dashboard Screen
=================

Main project dashboard displayed after selecting a project. Shows feature
progress, agent controls, a tabbed content area (features table / agent
panel), and a collapsible log viewer at the bottom.

WebSocket events are routed here from the app via ``handle_*`` methods,
each corresponding to an event type dispatched by ``ws_client.py``.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Footer, TabbedContent, TabPane

from tui.widgets.agent_control_bar import AgentControlBar
from tui.widgets.agent_panel import AgentPanel
from tui.widgets.feature_table import FeatureTable
from tui.widgets.log_viewer import LogViewer
from tui.widgets.progress_bar import ProgressDisplay

# Event routing map: ws event_type -> dashboard handler method name
_WS_HANDLERS = {
    "progress": "handle_progress",
    "agent_status": "handle_agent_status",
    "log": "handle_log",
    "agent_update": "handle_agent_update",
    "orchestrator_update": "handle_orchestrator_update",
    "feature_update": "handle_feature_update",
}


class DashboardScreen(Screen):
    """Main project dashboard with progress, features, agents, and logs."""

    BINDINGS = [
        Binding("escape", "go_back", "← Back"),
        Binding("s", "toggle_agent", "Start/Stop"),
        Binding("p", "pause_agent", "Pause"),
        Binding("n", "add_feature", "New Feature"),
        Binding("enter", "view_feature", "View"),
        Binding("a", "open_chat", "Chat"),
        Binding("d", "toggle_logs", "Logs"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._log_visible = True
        self._refresh_timer: Timer | None = None
        # Local cache of active agent state for incremental updates
        self._active_agents: list[dict] = []
        self._orchestrator_status: dict | None = None

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        with Vertical(id="dashboard"):
            yield ProgressDisplay(id="progress")
            yield AgentControlBar(id="controls")
            with TabbedContent(id="content-tabs"):
                with TabPane("Features", id="tab-features"):
                    yield FeatureTable(id="feature-table")
                with TabPane("Agents", id="tab-agents"):
                    yield AgentPanel(id="agent-panel")
            yield LogViewer(id="log-viewer")
        yield Footer()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def on_mount(self) -> None:
        """Load initial data and start the feature polling timer."""
        await self.refresh_data()
        self._refresh_timer = self.set_interval(5.0, self._poll_features)

    def on_ws_event(self, event: object) -> None:
        """Route WSEvent messages from the app to the appropriate handler."""
        event_type = getattr(event, "event_type", None)
        data = getattr(event, "data", None)
        handler_name = _WS_HANDLERS.get(event_type)  # type: ignore[arg-type]
        if handler_name:
            handler = getattr(self, handler_name, None)
            if handler:
                handler(data)

    async def refresh_data(self) -> None:
        """Fetch all dashboard data from the API."""
        await self._fetch_features()
        await self._fetch_agent_status()

    # ------------------------------------------------------------------
    # Data fetching
    # ------------------------------------------------------------------

    async def _fetch_features(self) -> None:
        """Load features from the API and update the table and progress bar."""
        try:
            features = await self.app.api.list_features(self.app.selected_project)  # type: ignore[attr-defined]
            table = self.query_one("#feature-table", FeatureTable)
            table.update_features(features)

            # Derive progress counters from the categorized response
            pending = len(features.get("pending", []))
            in_prog = len(features.get("in_progress", []))
            done = len(features.get("done", []))
            human = len(features.get("needs_human_input", []))
            total = pending + in_prog + done + human
            pct = (done / total * 100) if total > 0 else 0.0

            progress = self.query_one("#progress", ProgressDisplay)
            progress.update_progress(done, in_prog, total, pct, human)
        except Exception as exc:
            self.notify(f"Error loading features: {exc}", severity="error")

    async def _fetch_agent_status(self) -> None:
        """Fetch agent lifecycle status and sync the control bar."""
        try:
            status = await self.app.api.get_agent_status(self.app.selected_project)  # type: ignore[attr-defined]
            controls = self.query_one("#controls", AgentControlBar)
            controls.agent_status = status.get("status", "stopped")
            if status.get("max_concurrency") is not None:
                controls.concurrency = status["max_concurrency"]
            if status.get("yolo_mode") is not None:
                controls.yolo_mode = status["yolo_mode"]
        except Exception:
            # Silently ignore status fetch errors -- the WS will provide updates
            pass

    async def _poll_features(self) -> None:
        """Periodic feature refresh callback."""
        await self._fetch_features()

    # ------------------------------------------------------------------
    # WebSocket event handlers
    #
    # The app routes WSEvent messages to the active screen by calling
    # these methods directly based on the event_type string.
    # ------------------------------------------------------------------

    def handle_progress(self, data: object) -> None:
        """Handle a ``progress`` WebSocket event."""
        progress = self.query_one("#progress", ProgressDisplay)
        progress.update_progress(
            data.passing,  # type: ignore[attr-defined]
            data.in_progress,  # type: ignore[attr-defined]
            data.total,  # type: ignore[attr-defined]
            data.percentage,  # type: ignore[attr-defined]
            data.needs_human_input,  # type: ignore[attr-defined]
        )

    def handle_agent_status(self, data: object) -> None:
        """Handle an ``agent_status`` WebSocket event."""
        controls = self.query_one("#controls", AgentControlBar)
        controls.agent_status = data.status  # type: ignore[attr-defined]

        # Clear agent state when the agent process stops
        if data.status in ("stopped", "crashed"):  # type: ignore[attr-defined]
            self._active_agents = []
            self._orchestrator_status = None
            panel = self.query_one("#agent-panel", AgentPanel)
            panel.update_agents([])

    def handle_log(self, data: object) -> None:
        """Handle a ``log`` WebSocket event."""
        log_viewer = self.query_one("#log-viewer", LogViewer)
        log_viewer.add_log(
            data.line,  # type: ignore[attr-defined]
            data.timestamp,  # type: ignore[attr-defined]
            data.feature_id,  # type: ignore[attr-defined]
            data.agent_index,  # type: ignore[attr-defined]
            data.agent_name,  # type: ignore[attr-defined]
        )

    def handle_agent_update(self, data: object) -> None:
        """Handle an ``agent_update`` WebSocket event.

        Maintains a local list of active agents, adding/removing entries
        as agents start and finish work on features.
        """
        agent_dict = {
            "agent_index": data.agent_index,  # type: ignore[attr-defined]
            "agent_name": data.agent_name,  # type: ignore[attr-defined]
            "agent_type": data.agent_type,  # type: ignore[attr-defined]
            "feature_id": data.feature_id,  # type: ignore[attr-defined]
            "feature_ids": data.feature_ids,  # type: ignore[attr-defined]
            "feature_name": data.feature_name,  # type: ignore[attr-defined]
            "state": data.state,  # type: ignore[attr-defined]
            "thought": data.thought,  # type: ignore[attr-defined]
            "timestamp": data.timestamp,  # type: ignore[attr-defined]
        }

        # Terminal states remove the agent from the active list
        if data.state in ("success", "error"):  # type: ignore[attr-defined]
            if data.agent_index == -1:  # type: ignore[attr-defined]
                # Single-agent mode uses feature_id as the identifier
                self._active_agents = [
                    a for a in self._active_agents
                    if a.get("feature_id") != data.feature_id  # type: ignore[attr-defined]
                ]
            else:
                self._active_agents = [
                    a for a in self._active_agents
                    if a.get("agent_index") != data.agent_index  # type: ignore[attr-defined]
                ]
        else:
            # Update an existing agent entry or append a new one
            existing_idx = next(
                (
                    i for i, a in enumerate(self._active_agents)
                    if a.get("agent_index") == data.agent_index  # type: ignore[attr-defined]
                ),
                None,
            )
            if existing_idx is not None:
                self._active_agents[existing_idx] = agent_dict
            else:
                self._active_agents.append(agent_dict)

        panel = self.query_one("#agent-panel", AgentPanel)
        panel.update_agents(self._active_agents)

    def handle_orchestrator_update(self, data: object) -> None:
        """Handle an ``orchestrator_update`` WebSocket event."""
        self._orchestrator_status = {
            "state": data.state,  # type: ignore[attr-defined]
            "message": data.message,  # type: ignore[attr-defined]
            "coding_agents": data.coding_agents,  # type: ignore[attr-defined]
            "testing_agents": data.testing_agents,  # type: ignore[attr-defined]
            "max_concurrency": data.max_concurrency,  # type: ignore[attr-defined]
            "ready_count": data.ready_count,  # type: ignore[attr-defined]
            "blocked_count": data.blocked_count,  # type: ignore[attr-defined]
        }
        panel = self.query_one("#agent-panel", AgentPanel)
        panel.update_orchestrator(self._orchestrator_status)

    def handle_feature_update(self, data: object) -> None:
        """Handle a ``feature_update`` WebSocket event.

        Triggers a full feature list refresh so the table and progress
        bar reflect the latest state.
        """
        self.call_later(self._fetch_features)

    # ------------------------------------------------------------------
    # Agent control action handler
    # ------------------------------------------------------------------

    async def on_agent_control_bar_agent_action(
        self, event: AgentControlBar.AgentAction
    ) -> None:
        """Dispatch agent control actions from the AgentControlBar to the API."""
        project = self.app.selected_project  # type: ignore[attr-defined]
        try:
            if event.action == "start":
                await self.app.api.start_agent(  # type: ignore[attr-defined]
                    project,
                    yolo_mode=event.kwargs.get("yolo_mode", False),
                    max_concurrency=event.kwargs.get("max_concurrency", 1),
                )
                self.notify("Agent started", severity="information")
            elif event.action == "stop":
                await self.app.api.stop_agent(project)  # type: ignore[attr-defined]
                self.notify("Agent stopped", severity="information")
            elif event.action == "graceful_pause":
                await self.app.api.graceful_pause_agent(project)  # type: ignore[attr-defined]
                self.notify("Agent pausing gracefully...", severity="information")
            elif event.action == "resume":
                await self.app.api.resume_agent(project)  # type: ignore[attr-defined]
                self.notify("Agent resumed", severity="information")
        except Exception as exc:
            self.notify(f"Agent error: {exc}", severity="error")

    # ------------------------------------------------------------------
    # UI toggle helpers
    # ------------------------------------------------------------------

    def toggle_logs(self) -> None:
        """Toggle visibility of the log viewer panel."""
        log_viewer = self.query_one("#log-viewer", LogViewer)
        log_viewer.display = not log_viewer.display
        self._log_visible = not self._log_visible

    def toggle_view(self) -> None:
        """Placeholder for future graph/table view toggle."""

    # ------------------------------------------------------------------
    # Binding actions
    # ------------------------------------------------------------------

    async def action_go_back(self) -> None:
        """Return to the project selector, stopping the refresh timer."""
        if self._refresh_timer is not None:
            self._refresh_timer.stop()
        await self.app.deselect_project()  # type: ignore[attr-defined]

    async def action_toggle_logs(self) -> None:
        """Toggle the log panel visibility."""
        self.toggle_logs()

    async def action_view_feature(self) -> None:
        """Open the detail modal for the currently selected feature."""
        table = self.query_one("#feature-table", FeatureTable)
        feature = table.get_selected_feature()
        if feature:
            from tui.screens.feature_detail import FeatureDetailScreen

            self.app.push_screen(FeatureDetailScreen(feature))

    async def action_add_feature(self) -> None:
        """Open the add-feature form modal."""
        from tui.screens.add_feature import AddFeatureScreen

        self.app.push_screen(AddFeatureScreen())

    async def action_toggle_agent(self) -> None:
        """Start the agent if stopped, or stop it if running."""
        controls = self.query_one("#controls", AgentControlBar)
        if controls.agent_status in ("stopped", "crashed"):
            self.post_message(
                AgentControlBar.AgentAction(
                    "start",
                    yolo_mode=controls.yolo_mode,
                    max_concurrency=controls.concurrency,
                )
            )
        else:
            self.post_message(AgentControlBar.AgentAction("stop"))

    async def action_pause_agent(self) -> None:
        """Pause the agent if running, or resume if paused."""
        controls = self.query_one("#controls", AgentControlBar)
        if controls.agent_status == "running":
            self.post_message(AgentControlBar.AgentAction("graceful_pause"))
        elif controls.agent_status in ("paused", "paused_graceful"):
            self.post_message(AgentControlBar.AgentAction("resume"))

    async def action_open_chat(self) -> None:
        """Open the assistant chat screen for this project."""
        from tui.screens.assistant_chat import AssistantChatScreen

        project = self.app.selected_project  # type: ignore[attr-defined]
        self.app.push_screen(AssistantChatScreen(project))

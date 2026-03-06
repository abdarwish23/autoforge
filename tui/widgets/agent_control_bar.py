"""
Agent Control Bar Widget
=========================

Horizontal bar with start/stop/pause/resume buttons, a YOLO mode toggle,
and a concurrency selector. Emits ``AgentControlBar.AgentAction`` messages
so the parent screen can dispatch API calls without the bar knowing about
networking details.
"""

from __future__ import annotations

from textual.containers import Horizontal
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Button, Label, Static, Switch


class AgentControlBar(Horizontal):
    """Agent start/stop/pause controls with YOLO toggle and concurrency selector."""

    agent_status = reactive("stopped")
    yolo_mode = reactive(False)
    concurrency = reactive(1)

    class AgentAction(Message):
        """Posted when the user clicks an agent control button.

        Attributes:
            action: One of "start", "stop", "graceful_pause", "resume".
            kwargs: Extra parameters for the action (e.g. yolo_mode, max_concurrency).
        """

        def __init__(self, action: str, **kwargs: object) -> None:
            super().__init__()
            self.action = action
            self.kwargs = kwargs

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    def compose(self):  # noqa: ANN201 -- Textual expects untyped compose
        yield Button("\u25b6 Start", id="btn-agent-start", variant="success")
        yield Button("\u23f9 Stop", id="btn-agent-stop", variant="error", disabled=True)
        yield Button("\u23f8 Pause", id="btn-agent-pause", variant="warning", disabled=True)
        yield Button("\u25b6 Resume", id="btn-agent-resume", variant="success", disabled=True)
        yield Static(" \u2502 ", classes="separator")
        yield Label("YOLO:")
        yield Switch(id="yolo-switch", value=False)
        yield Static(" \u2502 ", classes="separator")
        yield Label(f"Agents: {self.concurrency}", id="concurrency-label")
        yield Button("+", id="btn-concurrency-up", variant="default")
        yield Button("-", id="btn-concurrency-down", variant="default")

    # ------------------------------------------------------------------
    # Reactive watchers
    # ------------------------------------------------------------------

    def watch_agent_status(self, status: str) -> None:
        """Enable/disable buttons based on the current agent lifecycle state."""
        is_running = status == "running"
        is_paused = status in ("paused", "paused_graceful")
        is_stopped = status in ("stopped", "crashed")

        start = self.query_one("#btn-agent-start", Button)
        stop = self.query_one("#btn-agent-stop", Button)
        pause = self.query_one("#btn-agent-pause", Button)
        resume = self.query_one("#btn-agent-resume", Button)

        start.disabled = not is_stopped
        stop.disabled = is_stopped
        pause.disabled = not is_running
        resume.disabled = not is_paused

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Translate button presses into AgentAction messages."""
        button_id = event.button.id
        if button_id == "btn-agent-start":
            self.post_message(
                self.AgentAction("start", yolo_mode=self.yolo_mode, max_concurrency=self.concurrency)
            )
        elif button_id == "btn-agent-stop":
            self.post_message(self.AgentAction("stop"))
        elif button_id == "btn-agent-pause":
            self.post_message(self.AgentAction("graceful_pause"))
        elif button_id == "btn-agent-resume":
            self.post_message(self.AgentAction("resume"))
        elif button_id == "btn-concurrency-up":
            if self.concurrency < 5:
                self.concurrency += 1
                self.query_one("#concurrency-label", Label).update(f"Agents: {self.concurrency}")
        elif button_id == "btn-concurrency-down":
            if self.concurrency > 1:
                self.concurrency -= 1
                self.query_one("#concurrency-label", Label).update(f"Agents: {self.concurrency}")

    def on_switch_changed(self, event: Switch.Changed) -> None:
        """Track YOLO mode toggle state."""
        if event.switch.id == "yolo-switch":
            self.yolo_mode = event.value

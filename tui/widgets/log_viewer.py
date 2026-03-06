"""
Log Viewer Widget
==================

Real-time log output viewer built on Textual's RichLog. Supports optional
agent filtering so the user can focus on a single agent's output, and
applies lightweight syntax coloring to highlight errors, warnings, and
success messages.
"""

from __future__ import annotations

from rich.text import Text
from textual.widgets import RichLog

from tui.constants import MAX_LOGS


class LogViewer(RichLog):
    """Real-time scrolling log viewer for agent output."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(highlight=True, markup=True, wrap=True, max_lines=MAX_LOGS, **kwargs)
        self._filter_agent: int | None = None

    def add_log(
        self,
        line: str,
        timestamp: str = "",
        feature_id: int | None = None,
        agent_index: int | None = None,
        agent_name: str | None = None,
    ) -> None:
        """Append a log line with optional metadata badges.

        If an agent filter is active, lines from other agents are silently
        dropped.
        """
        # Apply agent filter when set
        if self._filter_agent is not None and agent_index != self._filter_agent:
            return

        text = Text()

        # Compact timestamp (HH:MM:SS from an ISO timestamp)
        if timestamp:
            short_time = timestamp.split("T")[-1][:8] if "T" in timestamp else timestamp[:8]
            text.append(f"[{short_time}] ", style="dim")

        # Agent identification badge
        if agent_name:
            text.append(f"[{agent_name}] ", style="bold cyan")
        elif agent_index is not None:
            text.append(f"[Agent {agent_index}] ", style="bold cyan")

        # Feature reference badge
        if feature_id is not None:
            text.append(f"(F{feature_id}) ", style="dim yellow")

        # Colorize the log line based on keyword heuristics
        line_lower = line.lower()
        if "error" in line_lower:
            text.append(line, style="red")
        elif "warning" in line_lower:
            text.append(line, style="yellow")
        elif "pass" in line_lower or "success" in line_lower:
            text.append(line, style="green")
        else:
            text.append(line)

        self.write(text)

    def set_agent_filter(self, agent_index: int | None) -> None:
        """Filter displayed logs to a single agent by index.

        Pass ``None`` to remove the filter and show all agents.
        """
        self._filter_agent = agent_index

    def clear_filter(self) -> None:
        """Remove the agent filter, showing logs from all agents."""
        self._filter_agent = None

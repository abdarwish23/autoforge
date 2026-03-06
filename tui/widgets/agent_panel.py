"""
Agent Panel Widget
===================

Displays active coding and testing agents in a scrollable panel, mirroring
the "Mission Control" section of the React UI. Each agent is rendered as
an individual AgentCard with its state, feature assignment, and latest
thought bubble.
"""

from __future__ import annotations

from rich.panel import Panel
from rich.text import Text
from textual.containers import VerticalScroll
from textual.widgets import Static

from tui.constants import AGENT_STATE_COLORS


class AgentCard(Static):
    """Single agent card showing name, state, feature, and thought."""

    def __init__(self, agent_data: dict, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.agent_data = agent_data

    def render(self) -> Panel:
        state = self.agent_data.get("state", "idle")
        color = AGENT_STATE_COLORS.get(state, "white")
        name = self.agent_data.get("agent_name", "Unknown")
        agent_type = self.agent_data.get("agent_type", "coding")
        feature_name = self.agent_data.get("feature_name", "")
        thought = self.agent_data.get("thought", "")
        feature_ids: list[int] = self.agent_data.get("feature_ids", [])

        # Wrench for coding agents, test tube for testing agents
        type_badge = "\U0001f527" if agent_type == "coding" else "\U0001f9ea"

        lines = Text()
        lines.append(f"{type_badge} {name}", style=f"bold {color}")
        lines.append(f" [{state.upper()}]", style=color)
        lines.append(f"\n  Feature: {feature_name}")
        if len(feature_ids) > 1:
            lines.append(f" (+{len(feature_ids) - 1} more)", style="dim")
        if thought:
            # Truncate very long thoughts to keep the card compact
            display_thought = thought if len(thought) <= 120 else thought[:117] + "..."
            lines.append(f"\n  \U0001f4ad {display_thought}", style="italic dim")

        return Panel(lines, border_style=color, height=5)


class AgentPanel(VerticalScroll):
    """Scrollable panel showing all active agents as individual cards."""

    def update_agents(self, agents: list[dict]) -> None:
        """Replace all agent cards with the current set of active agents."""
        self.remove_children()
        if not agents:
            self.mount(Static("No active agents", classes="dim-text"))
            return
        for agent in agents:
            self.mount(AgentCard(agent))

    def update_orchestrator(self, orchestrator: dict | None) -> None:
        """Placeholder for orchestrator status display.

        A future enhancement could render an orchestrator summary header
        above the agent cards when running in parallel mode.
        """

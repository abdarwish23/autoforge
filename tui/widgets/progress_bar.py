"""
Progress Display Widget
========================

Renders a horizontal progress bar showing feature completion statistics.
Uses Unicode block characters for the bar and appends contextual badges
for in-progress and needs-input counts.

Example output::

     Progress: ████████████░░░░░░░░ 12/25 (48%)  [3 in progress]
"""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual.reactive import reactive
from textual.widgets import Static


class ProgressDisplay(Static):
    """Shows feature completion progress as a filled bar with counters."""

    passing = reactive(0)
    in_progress = reactive(0)
    total = reactive(0)
    percentage = reactive(0.0)
    needs_human_input = reactive(0)

    def render(self) -> Text:
        bar_width = 28
        filled = int(bar_width * self.percentage / 100) if self.total > 0 else 0

        t = Text(no_wrap=True)
        t.append("  Progress  ", style=Style(bold=True))
        t.append("█" * filled, style=Style(color="#3fb950", bold=True))
        t.append("░" * (bar_width - filled), style=Style(color="#21262d"))
        t.append(f"  {self.passing}/{self.total}", style=Style(bold=True))
        t.append(f" ({self.percentage:.0f}%)", style=Style(dim=True))

        if self.in_progress > 0:
            t.append("   ⟳ ", style=Style(color="#e3b341"))
            t.append(
                f"{self.in_progress} working",
                style=Style(color="#e3b341", bold=True),
            )
        if self.needs_human_input > 0:
            t.append("   ⚠ ", style=Style(color="#f85149"))
            t.append(
                f"{self.needs_human_input} need input",
                style=Style(color="#f85149", bold=True),
            )

        return t

    def update_progress(
        self,
        passing: int,
        in_progress: int,
        total: int,
        percentage: float,
        needs_human_input: int = 0,
    ) -> None:
        """Batch-update all reactive counters from a progress event."""
        self.passing = passing
        self.in_progress = in_progress
        self.total = total
        self.percentage = percentage
        self.needs_human_input = needs_human_input

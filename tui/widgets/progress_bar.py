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

from textual.reactive import reactive
from textual.widgets import Static


class ProgressDisplay(Static):
    """Shows feature completion progress as a filled bar with counters."""

    passing = reactive(0)
    in_progress = reactive(0)
    total = reactive(0)
    percentage = reactive(0.0)
    needs_human_input = reactive(0)

    def render(self) -> str:
        bar_width = 30
        filled = int(bar_width * self.percentage / 100) if self.total > 0 else 0
        bar = "\u2588" * filled + "\u2591" * (bar_width - filled)

        parts = [f" Progress: {bar} {self.passing}/{self.total} ({self.percentage:.0f}%)"]
        if self.in_progress > 0:
            parts.append(f"  [{self.in_progress} in progress]")
        if self.needs_human_input > 0:
            parts.append(f"  [{self.needs_human_input} need input]")

        return "".join(parts)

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

"""
Feature Table Widget
=====================

A DataTable subclass that displays all project features with color-coded
status indicators. Features are aggregated from the categorized API
response (pending, in_progress, done, needs_human_input) and sorted by
priority for a unified view.
"""

from __future__ import annotations

from rich.text import Text
from textual.widgets import DataTable

from tui.constants import STATUS_COLORS


class FeatureTable(DataTable):
    """Feature list with status-colored rows and row-level cursor."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.cursor_type = "row"
        self._features: list[dict] = []

    def on_mount(self) -> None:
        """Add column headers once the widget is mounted."""
        self.add_columns("ID", "Status", "Category", "Name", "Deps")

    def update_features(self, feature_response: dict) -> None:
        """Update table rows from a FeatureListResponse-shaped dict.

        The response groups features by status. This method flattens them
        into a single sorted list, assigns the appropriate status label,
        and re-populates the table with color-coded Rich Text cells.
        """
        self.clear()
        self._features = []

        # Flatten categorized lists into (feature_dict, status_label) tuples
        all_features: list[tuple[dict, str]] = []
        for f in feature_response.get("needs_human_input", []):
            all_features.append((f, "needs_input"))
        for f in feature_response.get("in_progress", []):
            all_features.append((f, "in_progress"))
        for f in feature_response.get("pending", []):
            blocked = f.get("blocked", False)
            all_features.append((f, "blocked" if blocked else "pending"))
        for f in feature_response.get("done", []):
            all_features.append((f, "done"))

        # Stable sort by priority so the table mirrors the kanban order
        all_features.sort(key=lambda x: x[0].get("priority", 999))

        for feature, status in all_features:
            color = STATUS_COLORS.get(status, "white")
            fid = feature.get("id", 0)
            deps = feature.get("dependencies", [])
            deps_str = ", ".join(str(d) for d in deps) if deps else "-"

            self.add_row(
                Text(str(fid), style=color),
                Text(status.upper(), style=f"bold {color}"),
                Text(feature.get("category", ""), style=color),
                Text(feature.get("name", ""), style=color),
                Text(deps_str, style="dim"),
                key=str(fid),
            )
            self._features.append(feature)

    def get_selected_feature(self) -> dict | None:
        """Return the feature dict for the currently highlighted row, or None."""
        if self.row_count == 0:
            return None
        row_key, _ = self.coordinate_to_cell_key(self.cursor_coordinate)
        if row_key:
            fid = int(row_key.value)
            return next((f for f in self._features if f.get("id") == fid), None)
        return None

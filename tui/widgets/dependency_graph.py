"""
Dependency Graph Widget
========================

ASCII-based dependency graph visualization for features.
Uses topological layering and box-drawing characters.
"""

from __future__ import annotations

from collections import defaultdict

from rich.text import Text
from textual.widgets import Static

from tui.constants import STATUS_COLORS


class DependencyGraphWidget(Static):
    """ASCII dependency graph for feature relationships."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._graph_data: dict | None = None

    def update_graph(self, graph_data: dict) -> None:
        """Update the graph with data from the API.

        Args:
            graph_data: Dict with "nodes" and "edges" keys, matching
                        the DependencyGraph schema.
        """
        self._graph_data = graph_data
        self.refresh()

    def render(self) -> Text:  # type: ignore[override]
        if not self._graph_data:
            return Text("No dependency data available. Press 'r' to refresh.", style="dim")

        nodes = self._graph_data.get("nodes", [])
        edges = self._graph_data.get("edges", [])

        if not nodes:
            return Text("No features to display.", style="dim")

        # Build adjacency and reverse-adjacency
        node_map = {n["id"]: n for n in nodes}
        children: dict[int, list[int]] = defaultdict(list)
        parents: dict[int, list[int]] = defaultdict(list)
        for edge in edges:
            src, tgt = edge["source"], edge["target"]
            children[src].append(tgt)
            parents[tgt].append(src)

        # Assign layers via topological sort (BFS)
        layers: dict[int, int] = {}
        in_degree: dict[int, int] = {n["id"]: 0 for n in nodes}
        for edge in edges:
            in_degree[edge["target"]] = in_degree.get(edge["target"], 0) + 1

        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        for nid in queue:
            layers[nid] = 0

        while queue:
            current = queue.pop(0)
            for child in children.get(current, []):
                layers[child] = max(layers.get(child, 0), layers[current] + 1)
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        # Handle any remaining nodes (cycles) -- assign to max layer + 1
        max_layer = max(layers.values()) if layers else 0
        for n in nodes:
            if n["id"] not in layers:
                layers[n["id"]] = max_layer + 1

        # Group nodes by layer
        layer_groups: dict[int, list[dict]] = defaultdict(list)
        for n in nodes:
            layer_groups[layers[n["id"]]].append(n)

        # Sort each layer by priority
        for layer in layer_groups.values():
            layer.sort(key=lambda n: n.get("priority", 999))

        # Render
        result = Text()
        result.append("Dependency Graph\n", style="bold underline")
        result.append("\n")

        total_layers = max(layer_groups.keys()) + 1 if layer_groups else 0

        for layer_idx in range(total_layers):
            layer_nodes = layer_groups.get(layer_idx, [])
            if not layer_nodes:
                continue

            if layer_idx > 0:
                # Draw connector lines
                for _n in layer_nodes:
                    parent_ids = parents.get(_n["id"], [])
                    if parent_ids:
                        result.append("    │\n", style="dim")
                        result.append("    ▼\n", style="dim")
                        break

            for node in layer_nodes:
                status = node.get("status", "pending")
                color = STATUS_COLORS.get(status, "white")
                nid = node["id"]
                name = node.get("name", "")
                category = node.get("category", "")

                # Status icon
                icons = {
                    "done": "✓",
                    "in_progress": "◉",
                    "pending": "○",
                    "blocked": "✗",
                    "needs_human_input": "?",
                }
                icon = icons.get(status, "○")

                # Build node line
                result.append(f"  [{nid:>3}] ", style="dim")
                result.append(f"{icon} ", style=f"bold {color}")
                result.append(f"{name}", style=color)
                if category:
                    result.append(f" ({category})", style="dim")
                result.append(f" [{status.upper()}]", style=f"bold {color}")

                # Show dependencies inline
                deps = node.get("dependencies", [])
                if deps:
                    dep_str = ", ".join(str(d) for d in deps)
                    result.append(f"  ← depends on [{dep_str}]", style="dim")

                result.append("\n")

        # Summary
        result.append("\n")
        done_count = sum(1 for n in nodes if n.get("status") == "done")
        result.append(
            f"  {done_count}/{len(nodes)} features complete",
            style="bold green" if done_count == len(nodes) else "bold",
        )
        result.append("\n")

        return result

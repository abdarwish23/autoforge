"""
TUI Constants
=============

Shared constants for the AutoForge terminal UI including color mappings,
mascot names, connection parameters, and display limits.
"""

from __future__ import annotations

# ============================================================================
# Agent Mascot Names
# ============================================================================

AGENT_MASCOTS: list[str] = [
    "Spark", "Fizz", "Octo", "Hoot", "Buzz",      # Original 5
    "Pixel", "Byte", "Nova", "Chip", "Bolt",       # Tech-inspired
    "Dash", "Zap", "Gizmo", "Turbo", "Blip",       # Energetic
    "Neon", "Widget", "Zippy", "Quirk", "Flux",     # Playful
]

# ============================================================================
# Color Mappings (Rich color names)
# ============================================================================

# Feature status colors for progress display
STATUS_COLORS: dict[str, str] = {
    "pending": "yellow",
    "in_progress": "cyan",
    "done": "green",
    "blocked": "red",
    "needs_human_input": "magenta",
}

# Agent state colors for Mission Control display
AGENT_STATE_COLORS: dict[str, str] = {
    "idle": "dim",
    "thinking": "yellow",
    "working": "cyan",
    "testing": "blue",
    "success": "green",
    "error": "red",
    "struggling": "magenta",
}

# Agent status colors for overall agent lifecycle
AGENT_STATUS_COLORS: dict[str, str] = {
    "stopped": "dim",
    "running": "green",
    "paused": "yellow",
    "crashed": "red",
    "loading": "cyan",
    "pausing": "yellow",
    "paused_graceful": "yellow",
}

# ============================================================================
# Display Limits
# ============================================================================

# Maximum number of log lines to retain in the log buffer
MAX_LOGS: int = 500

# Maximum number of recent activity entries to display
MAX_ACTIVITY: int = 20

# Maximum number of per-agent log entries to retain
MAX_AGENT_LOGS: int = 500

# ============================================================================
# WebSocket Connection Parameters
# ============================================================================

# Initial delay (seconds) before first reconnection attempt
RECONNECT_BASE_DELAY: float = 1.0

# Maximum delay (seconds) between reconnection attempts (exponential backoff cap)
RECONNECT_MAX_DELAY: float = 30.0

# Interval (seconds) between WebSocket ping/keepalive messages
PING_INTERVAL: int = 30

# ============================================================================
# Schedule Display
# ============================================================================

# Mapping of bitfield values to day-of-week names for schedule display.
# Bitfield encoding: Mon=1, Tue=2, Wed=4, Thu=8, Fri=16, Sat=32, Sun=64
DAYS_OF_WEEK: dict[int, str] = {
    1: "Monday",
    2: "Tuesday",
    4: "Wednesday",
    8: "Thursday",
    16: "Friday",
    32: "Saturday",
    64: "Sunday",
}

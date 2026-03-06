"""
WebSocket client for real-time project updates.

Equivalent to ui/src/hooks/useWebSocket.ts -- connects to the FastAPI
WebSocket endpoint at /ws/projects/{project_name} and dispatches typed
dataclass events to a callback supplied by the Textual application.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any, Callable, Coroutine
from urllib.parse import quote

import websockets
from websockets.asyncio.client import connect as ws_connect

logger = logging.getLogger(__name__)


# ============================================================================
# Dataclass payloads posted to the TUI app via the callback
# ============================================================================


@dataclass
class ProgressUpdate:
    """Aggregate feature-progress counters."""

    passing: int
    in_progress: int
    total: int
    percentage: float
    needs_human_input: int = 0


@dataclass
class AgentStatusUpdate:
    """Top-level agent process status (running / stopped / crashed / ...)."""

    status: str  # matches AgentStatus union in the React UI


@dataclass
class LogEntry:
    """Single log line emitted by an agent subprocess."""

    line: str
    timestamp: str
    feature_id: int | None = None
    agent_index: int | None = None
    agent_name: str | None = None


@dataclass
class AgentUpdate:
    """State change for an individual coding or testing agent."""

    agent_index: int
    agent_name: str
    agent_type: str  # "coding" | "testing"
    feature_id: int
    feature_ids: list[int]
    feature_name: str
    state: str  # matches AgentState (thinking / working / testing / success / error)
    thought: str | None = None
    timestamp: str = ""
    synthetic: bool = False


@dataclass
class OrchestratorUpdate:
    """Orchestrator lifecycle event (parallel mode)."""

    event_type: str
    state: str  # matches OrchestratorState
    message: str
    timestamp: str
    coding_agents: int = 0
    testing_agents: int = 0
    max_concurrency: int = 3
    ready_count: int = 0
    blocked_count: int = 0
    feature_id: int | None = None
    feature_name: str | None = None


@dataclass
class FeatureUpdate:
    """Notification that a feature's pass/fail status changed."""

    feature_id: int
    passes: bool


@dataclass
class DevLogEntry:
    """Log line from the dev server process."""

    line: str
    timestamp: str


@dataclass
class DevServerStatusUpdate:
    """Dev server lifecycle status change."""

    status: str  # matches DevServerStatus (stopped / starting / running / error)
    url: str | None = None


# ============================================================================
# WebSocket Manager
# ============================================================================

# Reconnection parameters matching the React hook
_RECONNECT_BASE_DELAY_S = 1.0
_RECONNECT_MAX_DELAY_S = 30.0

# Keep-alive interval (seconds) -- matches React hook's setInterval(sendPing, 30000)
_PING_INTERVAL_S = 30


class WebSocketManager:
    """Manages a WebSocket connection for real-time project updates.

    Usage::

        mgr = WebSocketManager("http://127.0.0.1:8888")
        mgr.set_callback(my_async_handler)
        await mgr.connect("my-project")
        # ...later...
        await mgr.disconnect()

    The *callback* receives ``(event_type: str, data)`` where *data* is one
    of the dataclass types above (or ``None`` for "connected"/"disconnected").
    """

    def __init__(self, base_url: str = "http://127.0.0.1:8888") -> None:
        self.base_url = base_url
        self._ws: Any = None  # websockets connection object
        self._task: asyncio.Task[None] | None = None
        self._ping_task: asyncio.Task[None] | None = None
        self._project_name: str | None = None
        self._reconnect_attempts: int = 0
        self._running: bool = False

        # Async callback: ``async def callback(event_type: str, data: Any) -> None``
        self._callback: Callable[[str, Any], Coroutine[Any, Any, None]] | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_callback(self, callback: Callable[[str, Any], Coroutine[Any, Any, None]]) -> None:
        """Set the async callback that receives dispatched events."""
        self._callback = callback

    async def connect(self, project_name: str) -> None:
        """Connect (or reconnect) to the WebSocket for *project_name*."""
        await self.disconnect()
        self._project_name = project_name
        self._running = True
        self._reconnect_attempts = 0
        self._task = asyncio.create_task(self._listen_loop())

    async def disconnect(self) -> None:
        """Gracefully tear down the connection and background tasks."""
        self._running = False

        if self._ping_task is not None and not self._ping_task.done():
            self._ping_task.cancel()
            self._ping_task = None

        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None

        self._project_name = None

    @property
    def is_connected(self) -> bool:
        return self._ws is not None and self._running

    # ------------------------------------------------------------------
    # Internal: connection loop with exponential-backoff reconnection
    # ------------------------------------------------------------------

    async def _listen_loop(self) -> None:
        """Main loop: connect, receive messages, reconnect on failure."""
        while self._running:
            try:
                ws_url = self._build_ws_url()
                async with ws_connect(ws_url) as ws:
                    self._ws = ws
                    self._reconnect_attempts = 0
                    await self._dispatch("connected", None)

                    # Start keep-alive pings in background
                    self._ping_task = asyncio.create_task(self._ping_loop(ws))

                    async for raw_message in ws:
                        if not self._running:
                            break
                        await self._handle_message(raw_message)

            except (websockets.exceptions.ConnectionClosed, ConnectionRefusedError, OSError) as exc:
                self._ws = None
                await self._dispatch("disconnected", None)
                if not self._running:
                    break

                # Exponential backoff: 1s, 2s, 4s, 8s, ... capped at 30s
                delay = min(
                    _RECONNECT_BASE_DELAY_S * (2 ** self._reconnect_attempts),
                    _RECONNECT_MAX_DELAY_S,
                )
                self._reconnect_attempts += 1
                logger.debug("WebSocket reconnecting in %.1fs (attempt %d): %s", delay, self._reconnect_attempts, exc)
                await asyncio.sleep(delay)

            except asyncio.CancelledError:
                break

            except Exception as exc:
                self._ws = None
                logger.error("WebSocket unexpected error: %s", exc)
                if not self._running:
                    break
                await asyncio.sleep(_RECONNECT_MAX_DELAY_S / 6)  # ~5s fallback

    def _build_ws_url(self) -> str:
        """Convert the HTTP base URL to a ws:// endpoint path."""
        url = self.base_url.replace("https://", "wss://").replace("http://", "ws://")
        return f"{url}/ws/projects/{quote(self._project_name or '')}"

    async def _ping_loop(self, ws: Any) -> None:
        """Send a JSON ping every ``_PING_INTERVAL_S`` seconds."""
        try:
            while self._running:
                await asyncio.sleep(_PING_INTERVAL_S)
                try:
                    await ws.send(json.dumps({"type": "ping"}))
                except websockets.exceptions.ConnectionClosed:
                    break
        except asyncio.CancelledError:
            pass

    # ------------------------------------------------------------------
    # Message parsing -- translates camelCase JSON to snake_case dataclasses
    # ------------------------------------------------------------------

    async def _handle_message(self, raw: str | bytes) -> None:
        """Parse a raw WebSocket frame and dispatch the appropriate event."""
        try:
            msg: dict[str, Any] = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            logger.warning("WebSocket received unparseable message")
            return

        msg_type = msg.get("type")

        if msg_type == "progress":
            await self._dispatch(
                "progress",
                ProgressUpdate(
                    passing=msg["passing"],
                    in_progress=msg["in_progress"],
                    total=msg["total"],
                    percentage=msg["percentage"],
                    needs_human_input=msg.get("needs_human_input", 0),
                ),
            )

        elif msg_type == "agent_status":
            await self._dispatch(
                "agent_status",
                AgentStatusUpdate(status=msg["status"]),
            )

        elif msg_type == "log":
            await self._dispatch(
                "log",
                LogEntry(
                    line=msg["line"],
                    timestamp=msg["timestamp"],
                    feature_id=msg.get("featureId"),
                    agent_index=msg.get("agentIndex"),
                    agent_name=msg.get("agentName"),
                ),
            )

        elif msg_type == "agent_update":
            feature_id = msg["featureId"]
            await self._dispatch(
                "agent_update",
                AgentUpdate(
                    agent_index=msg["agentIndex"],
                    agent_name=msg.get("agentName", "Unknown"),
                    agent_type=msg.get("agentType", "coding"),
                    feature_id=feature_id,
                    feature_ids=msg.get("featureIds", [feature_id]),
                    feature_name=msg["featureName"],
                    state=msg["state"],
                    thought=msg.get("thought"),
                    timestamp=msg.get("timestamp", ""),
                    synthetic=msg.get("synthetic", False),
                ),
            )

        elif msg_type == "orchestrator_update":
            await self._dispatch(
                "orchestrator_update",
                OrchestratorUpdate(
                    event_type=msg["eventType"],
                    state=msg["state"],
                    message=msg["message"],
                    timestamp=msg["timestamp"],
                    coding_agents=msg.get("codingAgents", 0),
                    testing_agents=msg.get("testingAgents", 0),
                    max_concurrency=msg.get("maxConcurrency", 3),
                    ready_count=msg.get("readyCount", 0),
                    blocked_count=msg.get("blockedCount", 0),
                    feature_id=msg.get("featureId"),
                    feature_name=msg.get("featureName"),
                ),
            )

        elif msg_type == "feature_update":
            await self._dispatch(
                "feature_update",
                FeatureUpdate(
                    feature_id=msg["feature_id"],
                    passes=msg["passes"],
                ),
            )

        elif msg_type == "dev_log":
            await self._dispatch(
                "dev_log",
                DevLogEntry(
                    line=msg["line"],
                    timestamp=msg["timestamp"],
                ),
            )

        elif msg_type == "dev_server_status":
            await self._dispatch(
                "dev_server_status",
                DevServerStatusUpdate(
                    status=msg["status"],
                    url=msg.get("url"),
                ),
            )

        elif msg_type == "pong":
            pass  # Heartbeat response -- no action needed

        else:
            logger.debug("WebSocket received unknown message type: %s", msg_type)

    # ------------------------------------------------------------------
    # Callback dispatch
    # ------------------------------------------------------------------

    async def _dispatch(self, event_type: str, data: Any) -> None:
        """Forward an event to the registered callback, swallowing errors."""
        if self._callback is None:
            return
        try:
            await self._callback(event_type, data)
        except Exception as exc:
            logger.error("WebSocket callback error for %s: %s", event_type, exc)

"""
Assistant Chat Screen
======================

Real-time streaming chat interface for the AutoForge project assistant.
Connects to /api/assistant/ws/{project_name} using the same WebSocket
protocol as the React UI's AssistantPanel.

Protocol (client → server):
    {"type": "start", "conversation_id": null}   – start new session
    {"type": "message", "content": "..."}        – send user message
    {"type": "ping"}                              – keep-alive

Protocol (server → client):
    {"type": "conversation_created", ...}
    {"type": "text", "content": "..."}            – streaming chunk
    {"type": "tool_call", "tool": "..."}          – tool being called
    {"type": "response_done"}                     – response finished
    {"type": "error", "content": "..."}           – error
"""

from __future__ import annotations

import json
from typing import Any

import websockets
from rich.panel import Panel
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Static

# ============================================================================
# Message Widgets
# ============================================================================


class UserMessage(Static):
    """A user message rendered as a right-labelled panel."""

    def __init__(self, text: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._text = text

    def render(self) -> Panel:
        return Panel(
            Text(self._text, style="#e6edf3"),
            title="[bold #3fb950]You[/bold #3fb950]",
            title_align="right",
            border_style="#3fb950",
        )


class AssistantMessage(Static):
    """An assistant message that supports incremental text streaming."""

    def __init__(self, text: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._text = text

    def render(self) -> Panel:
        display = self._text if self._text else "[dim italic]…[/dim italic]"
        return Panel(
            Text.from_markup(display),
            title="[bold #4493f8]⚡  AutoForge Assistant[/bold #4493f8]",
            title_align="left",
            border_style="#21262d",
        )

    def append(self, chunk: str) -> None:
        """Append a streaming text chunk and trigger a re-render."""
        self._text += chunk
        self.refresh()


class SystemNotice(Static):
    """An inline system notice (connection status, errors, tool use)."""

    def __init__(self, text: str, **kwargs: Any) -> None:
        super().__init__(
            f"[dim]  ─  {text}  ─[/dim]",
            markup=True,
            classes="chat-system-notice",
            **kwargs,
        )


# ============================================================================
# Chat Screen
# ============================================================================


class AssistantChatScreen(Screen):
    """Full-screen streaming chat interface for the project assistant."""

    BINDINGS = [
        Binding("escape", "go_back", "← Back"),
        Binding("ctrl+n", "new_conversation", "New Chat"),
    ]

    def __init__(self, project_name: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.project_name = project_name
        self._ws: Any = None
        self._conversation_id: int | None = None
        self._receiving = False
        self._current_msg: AssistantMessage | None = None
        self._connected = False

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Static(
            f"  [bold #4493f8]💬  Assistant Chat[/bold #4493f8]"
            f"  [dim]─  {self.project_name}[/dim]",
            id="chat-header",
            markup=True,
        )
        yield VerticalScroll(id="chat-messages")
        with Horizontal(id="chat-input-row"):
            yield Input(
                placeholder="Ask anything about your project…",
                id="chat-input",
            )
            yield Button("Send ↵", id="btn-chat-send", variant="success")
        yield Footer()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def on_mount(self) -> None:
        self._add_notice("Connecting to assistant…")
        self.query_one("#chat-input", Input).focus()
        self.run_worker(self._connect_and_listen(), exclusive=True, name="chat-ws")

    async def on_unmount(self) -> None:
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # WebSocket connection + message loop
    # ------------------------------------------------------------------

    async def _connect_and_listen(self) -> None:
        """Open the assistant WebSocket and stream all messages."""
        base_url: str = self.app.base_url  # type: ignore[attr-defined]
        ws_url = (
            base_url.replace("http://", "ws://").replace("https://", "wss://")
            + f"/api/assistant/ws/{self.project_name}"
        )
        try:
            async with websockets.connect(ws_url) as ws:
                self._ws = ws
                self._connected = True
                await ws.send(json.dumps({"type": "start", "conversation_id": None}))
                async for raw in ws:
                    await self._handle_server_message(json.loads(raw))
        except Exception as exc:
            self.call_later(self._add_notice, f"Connection closed: {exc}")
        finally:
            self._ws = None
            self._connected = False

    async def _handle_server_message(self, msg: dict) -> None:
        """Dispatch a parsed server message to the appropriate handler."""
        msg_type = msg.get("type", "")

        if msg_type == "conversation_created":
            self._conversation_id = msg.get("conversation_id")
            # Remove the "Connecting…" notice now that the session is live
            self.call_later(self._remove_notices)

        elif msg_type == "text":
            chunk: str = msg.get("content", "")
            if self._current_msg is None:
                self.call_later(self._start_streaming_message)
            # Append regardless — the widget is updated via call_later below
            # so we buffer the chunk and flush once the widget exists
            self.call_later(self._append_chunk, chunk)

        elif msg_type == "response_done":
            self._current_msg = None
            self._receiving = False
            self.call_later(self._set_inputs_disabled, False)

        elif msg_type == "tool_call":
            tool: str = msg.get("tool", "?")
            self.call_later(self._add_notice, f"Using tool: {tool}")

        elif msg_type == "error":
            content: str = msg.get("content", "Unknown error")
            self.call_later(self._add_notice, f"Error: {content}")
            self._receiving = False
            self.call_later(self._set_inputs_disabled, False)

    # ------------------------------------------------------------------
    # UI helpers (called on main loop via call_later)
    # ------------------------------------------------------------------

    def _start_streaming_message(self) -> None:
        msg = AssistantMessage()
        self._current_msg = msg
        scroll = self.query_one("#chat-messages", VerticalScroll)
        scroll.mount(msg)
        scroll.scroll_end(animate=False)

    def _append_chunk(self, chunk: str) -> None:
        if self._current_msg is not None:
            self._current_msg.append(chunk)
            self.query_one("#chat-messages", VerticalScroll).scroll_end(animate=False)

    def _add_notice(self, text: str) -> None:
        scroll = self.query_one("#chat-messages", VerticalScroll)
        scroll.mount(SystemNotice(text))
        scroll.scroll_end(animate=False)

    def _remove_notices(self) -> None:
        for w in self.query(SystemNotice):
            w.remove()

    def _set_inputs_disabled(self, disabled: bool) -> None:
        self.query_one("#chat-input", Input).disabled = disabled
        self.query_one("#btn-chat-send", Button).disabled = disabled

    # ------------------------------------------------------------------
    # Sending messages
    # ------------------------------------------------------------------

    async def _send(self) -> None:
        inp = self.query_one("#chat-input", Input)
        text = inp.value.strip()
        if not text or self._receiving:
            return
        if not self._connected or self._ws is None:
            self.notify("Not connected — please wait…", severity="warning")
            return

        inp.value = ""
        self._receiving = True
        self._set_inputs_disabled(True)

        # Render user message immediately
        scroll = self.query_one("#chat-messages", VerticalScroll)
        scroll.mount(UserMessage(text))
        scroll.scroll_end(animate=False)

        try:
            await self._ws.send(json.dumps({"type": "message", "content": text}))
        except Exception as exc:
            self._add_notice(f"Send failed: {exc}")
            self._receiving = False
            self._set_inputs_disabled(False)

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-chat-send":
            await self._send()

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "chat-input":
            await self._send()

    # ------------------------------------------------------------------
    # Binding actions
    # ------------------------------------------------------------------

    def action_go_back(self) -> None:
        self.app.pop_screen()

    async def action_new_conversation(self) -> None:
        """Start a fresh conversation, clearing the message history."""
        if not self._connected or self._ws is None:
            self.notify("Not connected", severity="warning")
            return
        try:
            await self._ws.send(
                json.dumps({"type": "start", "conversation_id": None})
            )
            for w in list(self.query("#chat-messages > *")):
                w.remove()
            self._current_msg = None
            self._conversation_id = None
            self._receiving = False
            self._set_inputs_disabled(False)
        except Exception as exc:
            self.notify(f"Error: {exc}", severity="error")

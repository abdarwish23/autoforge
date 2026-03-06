"""
Settings Screen
================

Global settings modal overlay that mirrors the React UI's SettingsModal.
Allows the user to configure YOLO mode, model selection, API provider,
batch size, testing agent ratio, and headless browser mode.

Settings are loaded from and saved to the server via the REST API.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Select, Switch


class SettingsScreen(ModalScreen[None]):
    """Global settings modal with save/cancel actions."""

    BINDINGS = [
        Binding("escape", "dismiss", "Close"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._settings: dict = {}

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        with Vertical(id="settings-modal"):
            yield Label("Settings", id="settings-title")

            with Horizontal(classes="settings-row"):
                yield Label("YOLO Mode (skip testing):")
                yield Switch(id="setting-yolo", value=False)

            with Horizontal(classes="settings-row"):
                yield Label("Model:")
                yield Select([], id="setting-model", allow_blank=False)  # type: ignore[arg-type]

            with Horizontal(classes="settings-row"):
                yield Label("API Provider:")
                yield Select([], id="setting-provider", allow_blank=False)  # type: ignore[arg-type]

            with Horizontal(classes="settings-row"):
                yield Label("Batch Size (1-3):")
                yield Select(
                    [(str(i), i) for i in range(1, 4)],
                    id="setting-batch-size",
                    value=3,
                    allow_blank=False,
                )

            with Horizontal(classes="settings-row"):
                yield Label("Testing Agents (0-3):")
                yield Select(
                    [(str(i), i) for i in range(4)],
                    id="setting-testing-ratio",
                    value=0,
                    allow_blank=False,
                )

            with Horizontal(classes="settings-row"):
                yield Label("Headless Browser:")
                yield Switch(id="setting-headless", value=True)

            with Horizontal(id="settings-buttons"):
                yield Button("Save", variant="success", id="btn-save-settings")
                yield Button("Cancel", variant="default", id="btn-cancel-settings")

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    async def on_mount(self) -> None:
        """Load current settings from the server and populate form controls."""
        try:
            self._settings = await self.app.api.get_settings()  # type: ignore[attr-defined]
            models_resp = await self.app.api.get_available_models()  # type: ignore[attr-defined]
            providers_resp = await self.app.api.get_available_providers()  # type: ignore[attr-defined]

            # YOLO toggle
            yolo_switch = self.query_one("#setting-yolo", Switch)
            yolo_switch.value = self._settings.get("yolo_mode", False)

            # Headless browser toggle
            headless_switch = self.query_one("#setting-headless", Switch)
            headless_switch.value = self._settings.get("playwright_headless", True)

            # Model selector
            models = models_resp.get("models", [])
            model_select = self.query_one("#setting-model", Select)
            model_options = [(m["name"], m["id"]) for m in models]
            model_select.set_options(model_options)
            current_model = self._settings.get(
                "model", models_resp.get("default", "")
            )
            if current_model:
                model_select.value = current_model

            # Provider selector
            providers = providers_resp.get("providers", [])
            provider_select = self.query_one("#setting-provider", Select)
            provider_options = [(p["name"], p["id"]) for p in providers]
            provider_select.set_options(provider_options)
            current_provider = self._settings.get(
                "api_provider", providers_resp.get("current", "")
            )
            if current_provider:
                provider_select.value = current_provider

            # Batch size
            batch_select = self.query_one("#setting-batch-size", Select)
            batch_select.value = self._settings.get("batch_size", 3)

            # Testing agent ratio
            testing_select = self.query_one("#setting-testing-ratio", Select)
            testing_select.value = self._settings.get("testing_agent_ratio", 0)

        except Exception as exc:
            self.notify(f"Error loading settings: {exc}", severity="error")

    # ------------------------------------------------------------------
    # Button handlers
    # ------------------------------------------------------------------

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Route button presses to save or cancel."""
        if event.button.id == "btn-save-settings":
            await self._save_settings()
        elif event.button.id == "btn-cancel-settings":
            self.dismiss()

    async def _save_settings(self) -> None:
        """Collect form values and persist them to the server."""
        try:
            update: dict = {}

            yolo = self.query_one("#setting-yolo", Switch)
            update["yolo_mode"] = yolo.value

            headless = self.query_one("#setting-headless", Switch)
            update["playwright_headless"] = headless.value

            model = self.query_one("#setting-model", Select)
            if model.value is not None and model.value != Select.BLANK:
                update["model"] = model.value

            provider = self.query_one("#setting-provider", Select)
            if provider.value is not None and provider.value != Select.BLANK:
                update["api_provider"] = provider.value

            batch = self.query_one("#setting-batch-size", Select)
            if batch.value is not None and batch.value != Select.BLANK:
                update["batch_size"] = batch.value

            testing = self.query_one("#setting-testing-ratio", Select)
            if testing.value is not None and testing.value != Select.BLANK:
                update["testing_agent_ratio"] = testing.value

            await self.app.api.update_settings(update)  # type: ignore[attr-defined]
            self.notify("Settings saved!", severity="information")
            self.dismiss()
        except Exception as exc:
            self.notify(f"Error saving settings: {exc}", severity="error")

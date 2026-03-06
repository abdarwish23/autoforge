"""Async HTTP client for the AutoForge REST API.

Mirrors all REST endpoints from the React UI's api.ts, providing a typed
Python interface for the TUI to interact with the AutoForge server.
"""

from __future__ import annotations

import urllib.parse
from types import TracebackType
from typing import Any

import httpx


class APIError(Exception):
    """Raised when the AutoForge API returns an error response."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"HTTP {status_code}: {detail}")


class AutoForgeAPI:
    """Async HTTP client for AutoForge REST API.

    Usage::

        async with AutoForgeAPI("http://127.0.0.1:8888") as api:
            projects = await api.list_projects()
    """

    def __init__(self, base_url: str = "http://127.0.0.1:8888") -> None:
        self.base_url = base_url
        self._client: httpx.AsyncClient | None = None

    # -- Lifecycle ------------------------------------------------------------

    async def connect(self) -> None:
        """Create the underlying HTTP client."""
        if self._client is not None:
            return
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=30.0,
            headers={"Content-Type": "application/json"},
        )

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "AutoForgeAPI":
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.close()

    # -- Internal helpers -----------------------------------------------------

    @property
    def _http(self) -> httpx.AsyncClient:
        """Return the active client, raising if not connected."""
        if self._client is None:
            raise RuntimeError(
                "API client is not connected. Call connect() or use 'async with'."
            )
        return self._client

    @staticmethod
    def _encode(name: str) -> str:
        """URL-encode a project name for path segments."""
        return urllib.parse.quote(name, safe="")

    async def _request(
        self, method: str, path: str, **kwargs: Any
    ) -> dict[str, Any] | list[Any] | None:
        """Make an HTTP request to /api{path} and return parsed JSON.

        Raises APIError on non-2xx responses.  Returns None for 204 No Content.
        """
        response = await self._http.request(method, f"/api{path}", **kwargs)

        if not response.is_success:
            try:
                body = response.json()
                detail = body.get("detail", f"HTTP {response.status_code}")
            except Exception:
                detail = response.text or f"HTTP {response.status_code}"
            raise APIError(response.status_code, detail)

        if response.status_code == 204 or not response.content:
            return None

        return response.json()  # type: ignore[no-any-return]

    async def _get(self, path: str) -> Any:
        return await self._request("GET", path)

    async def _post(self, path: str, json: Any = None) -> Any:
        kwargs: dict[str, Any] = {"json": json} if json is not None else {}
        return await self._request("POST", path, **kwargs)

    async def _put(self, path: str, json: Any = None) -> Any:
        kwargs: dict[str, Any] = {"json": json} if json is not None else {}
        return await self._request("PUT", path, **kwargs)

    async def _patch(self, path: str, json: Any = None) -> Any:
        kwargs: dict[str, Any] = {"json": json} if json is not None else {}
        return await self._request("PATCH", path, **kwargs)

    async def _delete(self, path: str) -> Any:
        return await self._request("DELETE", path)

    # ========================================================================
    # Projects API
    # ========================================================================

    async def list_projects(self) -> list[dict[str, Any]]:
        """List all registered projects."""
        return await self._get("/projects")  # type: ignore[return-value]

    async def create_project(
        self,
        name: str,
        path: str,
        spec_method: str = "manual",
    ) -> dict[str, Any]:
        """Create and register a new project."""
        return await self._post(
            "/projects",
            json={"name": name, "path": path, "spec_method": spec_method},
        )

    async def get_project(self, name: str) -> dict[str, Any]:
        """Get detailed information about a project."""
        return await self._get(f"/projects/{self._encode(name)}")

    async def delete_project(self, name: str) -> None:
        """Delete a project from the registry."""
        await self._delete(f"/projects/{self._encode(name)}")

    async def get_project_prompts(self, name: str) -> dict[str, Any]:
        """Get prompt templates for a project."""
        return await self._get(f"/projects/{self._encode(name)}/prompts")

    async def update_project_prompts(
        self, name: str, prompts: dict[str, Any]
    ) -> None:
        """Update prompt templates for a project."""
        await self._put(f"/projects/{self._encode(name)}/prompts", json=prompts)

    async def update_project_settings(
        self, name: str, settings: dict[str, Any]
    ) -> dict[str, Any]:
        """Update project-level settings (e.g. allowed commands)."""
        return await self._patch(
            f"/projects/{self._encode(name)}/settings", json=settings
        )

    async def reset_project(
        self, name: str, full_reset: bool = False
    ) -> dict[str, Any]:
        """Reset a project's features database.

        Args:
            name: Project name.
            full_reset: If True, also deletes generated files.
        """
        params = "?full_reset=true" if full_reset else ""
        return await self._post(
            f"/projects/{self._encode(name)}/reset{params}"
        )

    # ========================================================================
    # Features API
    # ========================================================================

    async def list_features(self, project_name: str) -> dict[str, Any]:
        """List all features for a project."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/features"
        )

    async def create_feature(
        self, project_name: str, feature: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a single feature."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/features", json=feature
        )

    async def get_feature(
        self, project_name: str, feature_id: int
    ) -> dict[str, Any]:
        """Get a single feature by ID."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/features/{feature_id}"
        )

    async def delete_feature(
        self, project_name: str, feature_id: int
    ) -> None:
        """Delete a feature."""
        await self._delete(
            f"/projects/{self._encode(project_name)}/features/{feature_id}"
        )

    async def skip_feature(
        self, project_name: str, feature_id: int
    ) -> None:
        """Skip a feature (move to end of queue)."""
        await self._patch(
            f"/projects/{self._encode(project_name)}/features/{feature_id}/skip"
        )

    async def update_feature(
        self, project_name: str, feature_id: int, update: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a feature's fields."""
        return await self._patch(
            f"/projects/{self._encode(project_name)}/features/{feature_id}",
            json=update,
        )

    async def create_features_bulk(
        self, project_name: str, bulk: dict[str, Any]
    ) -> dict[str, Any]:
        """Bulk-create features from a list."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/features/bulk", json=bulk
        )

    async def resolve_human_input(
        self,
        project_name: str,
        feature_id: int,
        response: dict[str, Any],
    ) -> dict[str, Any]:
        """Resolve a human-input request on a feature.

        Args:
            response: Dict with a ``fields`` key mapping field names to values.
        """
        return await self._post(
            f"/projects/{self._encode(project_name)}/features/{feature_id}/resolve-human-input",
            json=response,
        )

    # ========================================================================
    # Dependency Graph API
    # ========================================================================

    async def get_dependency_graph(
        self, project_name: str
    ) -> dict[str, Any]:
        """Get the full dependency graph for a project's features."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/features/graph"
        )

    async def add_dependency(
        self, project_name: str, feature_id: int, dependency_id: int
    ) -> dict[str, Any]:
        """Add a dependency between two features."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/features/{feature_id}"
            f"/dependencies/{dependency_id}"
        )

    async def remove_dependency(
        self, project_name: str, feature_id: int, dependency_id: int
    ) -> dict[str, Any]:
        """Remove a dependency between two features."""
        return await self._delete(
            f"/projects/{self._encode(project_name)}/features/{feature_id}"
            f"/dependencies/{dependency_id}"
        )

    async def set_dependencies(
        self,
        project_name: str,
        feature_id: int,
        dependency_ids: list[int],
    ) -> dict[str, Any]:
        """Set the complete list of dependencies for a feature."""
        return await self._put(
            f"/projects/{self._encode(project_name)}/features/{feature_id}/dependencies",
            json={"dependency_ids": dependency_ids},
        )

    # ========================================================================
    # Agent API
    # ========================================================================

    async def get_agent_status(self, project_name: str) -> dict[str, Any]:
        """Get the current agent status for a project."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/agent/status"
        )

    async def start_agent(
        self,
        project_name: str,
        *,
        yolo_mode: bool = False,
        parallel_mode: bool = False,
        max_concurrency: int | None = None,
        testing_agent_ratio: float | None = None,
    ) -> dict[str, Any]:
        """Start the coding agent for a project."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/agent/start",
            json={
                "yolo_mode": yolo_mode,
                "parallel_mode": parallel_mode,
                "max_concurrency": max_concurrency,
                "testing_agent_ratio": testing_agent_ratio,
            },
        )

    async def stop_agent(self, project_name: str) -> dict[str, Any]:
        """Stop the coding agent."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/agent/stop"
        )

    async def pause_agent(self, project_name: str) -> dict[str, Any]:
        """Immediately pause the coding agent."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/agent/pause"
        )

    async def resume_agent(self, project_name: str) -> dict[str, Any]:
        """Resume a paused agent."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/agent/resume"
        )

    async def graceful_pause_agent(
        self, project_name: str
    ) -> dict[str, Any]:
        """Gracefully pause the agent (finish current feature first)."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/agent/graceful-pause"
        )

    async def graceful_resume_agent(
        self, project_name: str
    ) -> dict[str, Any]:
        """Resume a gracefully paused agent."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/agent/graceful-resume"
        )

    # ========================================================================
    # Spec Creation API
    # ========================================================================

    async def get_spec_status(self, project_name: str) -> dict[str, Any]:
        """Get the spec file status for a project."""
        return await self._get(
            f"/spec/status/{self._encode(project_name)}"
        )

    # ========================================================================
    # Setup API
    # ========================================================================

    async def get_setup_status(self) -> dict[str, Any]:
        """Get the server setup status (API keys, Claude CLI, etc.)."""
        return await self._get("/setup/status")

    async def health_check(self) -> dict[str, Any]:
        """Check server health."""
        return await self._get("/health")

    # ========================================================================
    # Filesystem API
    # ========================================================================

    async def list_directory(
        self, path: str | None = None
    ) -> dict[str, Any]:
        """List directory contents for the folder browser."""
        params = f"?path={urllib.parse.quote(path, safe='')}" if path else ""
        return await self._get(f"/filesystem/list{params}")

    async def create_directory(
        self, parent_path: str, name: str
    ) -> dict[str, Any]:
        """Create a new directory."""
        return await self._post(
            "/filesystem/create-directory",
            json={"parent_path": parent_path, "name": name},
        )

    async def validate_path(self, path: str) -> dict[str, Any]:
        """Validate a filesystem path."""
        return await self._post(
            "/filesystem/validate", json={"path": path}
        )

    # ========================================================================
    # Assistant Chat API
    # ========================================================================

    async def list_assistant_conversations(
        self, project_name: str
    ) -> list[dict[str, Any]]:
        """List assistant chat conversations for a project."""
        return await self._get(  # type: ignore[return-value]
            f"/assistant/conversations/{self._encode(project_name)}"
        )

    async def get_assistant_conversation(
        self, project_name: str, conversation_id: int
    ) -> dict[str, Any]:
        """Get a single assistant conversation with messages."""
        return await self._get(
            f"/assistant/conversations/{self._encode(project_name)}/{conversation_id}"
        )

    async def create_assistant_conversation(
        self, project_name: str
    ) -> dict[str, Any]:
        """Create a new assistant conversation."""
        return await self._post(
            f"/assistant/conversations/{self._encode(project_name)}"
        )

    async def delete_assistant_conversation(
        self, project_name: str, conversation_id: int
    ) -> None:
        """Delete an assistant conversation."""
        await self._delete(
            f"/assistant/conversations/{self._encode(project_name)}/{conversation_id}"
        )

    # ========================================================================
    # Settings API
    # ========================================================================

    async def get_settings(self) -> dict[str, Any]:
        """Get global settings."""
        return await self._get("/settings")

    async def update_settings(
        self, settings: dict[str, Any]
    ) -> dict[str, Any]:
        """Update global settings."""
        return await self._patch("/settings", json=settings)

    async def get_available_models(self) -> dict[str, Any]:
        """Get available AI models."""
        return await self._get("/settings/models")

    async def get_available_providers(self) -> dict[str, Any]:
        """Get available API providers."""
        return await self._get("/settings/providers")

    # ========================================================================
    # Dev Server API
    # ========================================================================

    async def get_dev_server_status(
        self, project_name: str
    ) -> dict[str, Any]:
        """Get the dev server status for a project."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/devserver/status"
        )

    async def start_dev_server(
        self, project_name: str, command: str | None = None
    ) -> dict[str, Any]:
        """Start the dev server for a project."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/devserver/start",
            json={"command": command},
        )

    async def stop_dev_server(self, project_name: str) -> dict[str, Any]:
        """Stop the dev server for a project."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/devserver/stop"
        )

    async def get_dev_server_config(
        self, project_name: str
    ) -> dict[str, Any]:
        """Get the dev server configuration."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/devserver/config"
        )

    async def update_dev_server_config(
        self, project_name: str, custom_command: str | None
    ) -> dict[str, Any]:
        """Update the dev server custom command."""
        return await self._patch(
            f"/projects/{self._encode(project_name)}/devserver/config",
            json={"custom_command": custom_command},
        )

    # ========================================================================
    # Terminal API
    # ========================================================================

    async def list_terminals(
        self, project_name: str
    ) -> list[dict[str, Any]]:
        """List active terminal sessions for a project."""
        return await self._get(  # type: ignore[return-value]
            f"/terminal/{self._encode(project_name)}"
        )

    async def create_terminal(
        self, project_name: str, name: str | None = None
    ) -> dict[str, Any]:
        """Create a new terminal session."""
        return await self._post(
            f"/terminal/{self._encode(project_name)}",
            json={"name": name},
        )

    async def rename_terminal(
        self, project_name: str, terminal_id: str, name: str
    ) -> dict[str, Any]:
        """Rename a terminal session."""
        return await self._patch(
            f"/terminal/{self._encode(project_name)}/{terminal_id}",
            json={"name": name},
        )

    async def delete_terminal(
        self, project_name: str, terminal_id: str
    ) -> None:
        """Delete a terminal session."""
        await self._delete(
            f"/terminal/{self._encode(project_name)}/{terminal_id}"
        )

    # ========================================================================
    # Schedule API
    # ========================================================================

    async def list_schedules(self, project_name: str) -> dict[str, Any]:
        """List all schedules for a project."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/schedules"
        )

    async def create_schedule(
        self, project_name: str, schedule: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a new schedule."""
        return await self._post(
            f"/projects/{self._encode(project_name)}/schedules",
            json=schedule,
        )

    async def get_schedule(
        self, project_name: str, schedule_id: int
    ) -> dict[str, Any]:
        """Get a single schedule by ID."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/schedules/{schedule_id}"
        )

    async def update_schedule(
        self, project_name: str, schedule_id: int, update: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a schedule."""
        return await self._patch(
            f"/projects/{self._encode(project_name)}/schedules/{schedule_id}",
            json=update,
        )

    async def delete_schedule(
        self, project_name: str, schedule_id: int
    ) -> None:
        """Delete a schedule."""
        await self._delete(
            f"/projects/{self._encode(project_name)}/schedules/{schedule_id}"
        )

    async def get_next_scheduled_run(
        self, project_name: str
    ) -> dict[str, Any]:
        """Get the next scheduled run time for a project."""
        return await self._get(
            f"/projects/{self._encode(project_name)}/schedules/next"
        )

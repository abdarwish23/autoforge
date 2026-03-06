"""
Tests for TUI modules
======================

Tests for the AutoForge TUI: models, constants, API client, WebSocket client,
and widget imports. These are unit tests that don't require a running server.
"""

from __future__ import annotations

import asyncio
import json

import pytest


# ============================================================================
# Model Tests
# ============================================================================


class TestModels:
    """Test Pydantic model serialization/deserialization."""

    def test_project_summary_from_dict(self):
        from tui.models import ProjectSummary

        data = {
            "name": "test-project",
            "path": "/tmp/test",
            "has_spec": True,
            "stats": {"passing": 5, "in_progress": 2, "total": 10, "percentage": 50.0},
            "default_concurrency": 3,
        }
        p = ProjectSummary(**data)
        assert p.name == "test-project"
        assert p.stats.passing == 5
        assert p.stats.percentage == 50.0
        assert p.default_concurrency == 3

    def test_feature_from_dict(self):
        from tui.models import Feature

        data = {
            "id": 1,
            "priority": 1,
            "category": "Auth",
            "name": "Login",
            "description": "User login",
            "steps": ["Step 1", "Step 2"],
            "passes": False,
            "in_progress": True,
            "dependencies": [2, 3],
        }
        f = Feature(**data)
        assert f.id == 1
        assert f.category == "Auth"
        assert f.steps == ["Step 1", "Step 2"]
        assert f.dependencies == [2, 3]
        assert f.in_progress is True

    def test_feature_optional_fields(self):
        from tui.models import Feature

        data = {
            "id": 1,
            "priority": 1,
            "category": "Core",
            "name": "Init",
            "description": "Initialize",
            "steps": [],
            "passes": False,
            "in_progress": False,
        }
        f = Feature(**data)
        assert f.dependencies is None
        assert f.blocked is None

    def test_settings_model(self):
        from tui.models import Settings

        data = {
            "yolo_mode": True,
            "model": "claude-opus-4-6",
            "glm_mode": False,
            "ollama_mode": False,
            "testing_agent_ratio": 1,
            "playwright_headless": True,
            "batch_size": 3,
            "api_provider": "claude",
            "api_base_url": None,
            "api_has_auth_token": False,
            "api_model": None,
        }
        s = Settings(**data)
        assert s.yolo_mode is True
        assert s.model == "claude-opus-4-6"
        assert s.batch_size == 3

    def test_agent_status_response(self):
        from tui.models import AgentStatusResponse

        data = {
            "status": "running",
            "pid": 12345,
            "started_at": "2024-01-01T00:00:00",
            "yolo_mode": False,
            "model": "claude-opus-4-6",
            "parallel_mode": True,
            "max_concurrency": 3,
            "testing_agent_ratio": 1,
        }
        r = AgentStatusResponse(**data)
        assert r.status == "running"
        assert r.pid == 12345
        assert r.max_concurrency == 3

    def test_ws_progress_message(self):
        from tui.models import WSProgressMessage

        data = {
            "type": "progress",
            "passing": 5,
            "in_progress": 2,
            "total": 10,
            "percentage": 50.0,
            "needs_human_input": 1,
        }
        m = WSProgressMessage(**data)
        assert m.type == "progress"
        assert m.passing == 5
        assert m.needs_human_input == 1

    def test_ws_agent_update_message_camelcase(self):
        from tui.models import WSAgentUpdateMessage

        data = {
            "type": "agent_update",
            "agentIndex": 0,
            "agentName": "Spark",
            "agentType": "coding",
            "featureId": 5,
            "featureName": "Login",
            "state": "working",
            "thought": "Implementing...",
            "timestamp": "2024-01-01T00:00:00",
        }
        m = WSAgentUpdateMessage(**data)
        assert m.agent_index == 0
        assert m.agent_name == "Spark"
        assert m.feature_id == 5

    def test_graph_node(self):
        from tui.models import GraphNode

        data = {
            "id": 1,
            "name": "Feature 1",
            "category": "Core",
            "status": "done",
            "priority": 1,
            "dependencies": [2],
        }
        n = GraphNode(**data)
        assert n.status == "done"
        assert n.dependencies == [2]

    def test_schedule_model(self):
        from tui.models import Schedule

        data = {
            "id": 1,
            "project_name": "test",
            "start_time": "09:00",
            "duration_minutes": 60,
            "days_of_week": 31,
            "enabled": True,
            "yolo_mode": False,
            "model": None,
            "max_concurrency": 3,
            "crash_count": 0,
            "created_at": "2024-01-01T00:00:00",
        }
        s = Schedule(**data)
        assert s.start_time == "09:00"
        assert s.days_of_week == 31


# ============================================================================
# Constants Tests
# ============================================================================


class TestConstants:
    """Test TUI constants."""

    def test_agent_mascots_count(self):
        from tui.constants import AGENT_MASCOTS

        assert len(AGENT_MASCOTS) == 20
        assert "Spark" in AGENT_MASCOTS
        assert "Flux" in AGENT_MASCOTS

    def test_status_colors(self):
        from tui.constants import STATUS_COLORS

        assert "pending" in STATUS_COLORS
        assert "in_progress" in STATUS_COLORS
        assert "done" in STATUS_COLORS
        assert "blocked" in STATUS_COLORS

    def test_agent_state_colors(self):
        from tui.constants import AGENT_STATE_COLORS

        assert "thinking" in AGENT_STATE_COLORS
        assert "working" in AGENT_STATE_COLORS
        assert "error" in AGENT_STATE_COLORS

    def test_agent_status_colors(self):
        from tui.constants import AGENT_STATUS_COLORS

        assert "running" in AGENT_STATUS_COLORS
        assert "stopped" in AGENT_STATUS_COLORS
        assert "crashed" in AGENT_STATUS_COLORS

    def test_days_of_week(self):
        from tui.constants import DAYS_OF_WEEK

        assert "Mon" in DAYS_OF_WEEK[1] or "mon" in DAYS_OF_WEEK[1].lower()
        assert "Sun" in DAYS_OF_WEEK[64] or "sun" in DAYS_OF_WEEK[64].lower()
        assert len(DAYS_OF_WEEK) == 7

    def test_reconnect_constants(self):
        from tui.constants import RECONNECT_BASE_DELAY, RECONNECT_MAX_DELAY, PING_INTERVAL

        assert RECONNECT_BASE_DELAY == 1.0
        assert RECONNECT_MAX_DELAY == 30.0
        assert PING_INTERVAL == 30


# ============================================================================
# API Client Tests
# ============================================================================


class TestAPIClient:
    """Test API client construction and error handling."""

    def test_create_client(self):
        from tui.api_client import AutoForgeAPI

        client = AutoForgeAPI("http://localhost:9999")
        assert client.base_url == "http://localhost:9999"

    def test_api_error(self):
        from tui.api_client import APIError

        err = APIError(404, "Not found")
        assert err.status_code == 404
        assert err.detail == "Not found"
        assert "404" in str(err)

    def test_default_url(self):
        from tui.api_client import AutoForgeAPI

        client = AutoForgeAPI()
        assert "8888" in client.base_url


# ============================================================================
# WebSocket Client Tests
# ============================================================================


class TestWSClient:
    """Test WebSocket client message parsing."""

    def test_create_manager(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager("http://localhost:9999")
        assert mgr.base_url == "http://localhost:9999"

    def test_build_ws_url(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager("http://localhost:8888")
        mgr._project_name = "my-project"
        url = mgr._build_ws_url()
        assert url.startswith("ws://")
        assert "my-project" in url
        assert "/ws/projects/" in url

    def test_build_ws_url_https(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager("https://example.com")
        mgr._project_name = "test"
        url = mgr._build_ws_url()
        assert url.startswith("wss://")

    def test_progress_update_dataclass(self):
        from tui.ws_client import ProgressUpdate

        p = ProgressUpdate(passing=5, in_progress=2, total=10, percentage=50.0)
        assert p.passing == 5
        assert p.needs_human_input == 0  # default

    def test_agent_update_dataclass(self):
        from tui.ws_client import AgentUpdate

        a = AgentUpdate(
            agent_index=0,
            agent_name="Spark",
            agent_type="coding",
            feature_id=1,
            feature_ids=[1],
            feature_name="Login",
            state="working",
        )
        assert a.agent_name == "Spark"
        assert a.synthetic is False  # default

    def test_handle_message_progress(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager()
        received = []

        async def callback(event_type, data):
            received.append((event_type, data))

        mgr.set_callback(callback)

        msg = json.dumps({
            "type": "progress",
            "passing": 3,
            "in_progress": 1,
            "total": 10,
            "percentage": 30.0,
        })

        asyncio.run(mgr._handle_message(msg))
        assert len(received) == 1
        assert received[0][0] == "progress"
        assert received[0][1].passing == 3

    def test_handle_message_agent_status(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager()
        received = []

        async def callback(event_type, data):
            received.append((event_type, data))

        mgr.set_callback(callback)

        msg = json.dumps({"type": "agent_status", "status": "running"})
        asyncio.run(mgr._handle_message(msg))
        assert received[0][0] == "agent_status"
        assert received[0][1].status == "running"

    def test_handle_message_log(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager()
        received = []

        async def callback(event_type, data):
            received.append((event_type, data))

        mgr.set_callback(callback)

        msg = json.dumps({
            "type": "log",
            "line": "Hello world",
            "timestamp": "2024-01-01T00:00:00",
            "featureId": 5,
            "agentIndex": 0,
            "agentName": "Spark",
        })
        asyncio.run(mgr._handle_message(msg))
        assert received[0][0] == "log"
        assert received[0][1].line == "Hello world"
        assert received[0][1].feature_id == 5
        assert received[0][1].agent_name == "Spark"

    def test_handle_message_pong_ignored(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager()
        received = []

        async def callback(event_type, data):
            received.append((event_type, data))

        mgr.set_callback(callback)

        msg = json.dumps({"type": "pong"})
        asyncio.run(mgr._handle_message(msg))
        assert len(received) == 0  # pong is silently ignored

    def test_handle_message_invalid_json(self):
        from tui.ws_client import WebSocketManager

        mgr = WebSocketManager()
        received = []

        async def callback(event_type, data):
            received.append((event_type, data))

        mgr.set_callback(callback)

        asyncio.run(mgr._handle_message("not json"))
        assert len(received) == 0  # invalid JSON is silently skipped


# ============================================================================
# Widget Import Tests
# ============================================================================


class TestWidgetImports:
    """Verify all widgets import and construct without errors."""

    def test_progress_display(self):
        from tui.widgets.progress_bar import ProgressDisplay

        assert ProgressDisplay is not None

    def test_feature_table(self):
        from tui.widgets.feature_table import FeatureTable

        assert FeatureTable is not None

    def test_agent_panel(self):
        from tui.widgets.agent_panel import AgentPanel, AgentCard

        assert AgentPanel is not None
        assert AgentCard is not None

    def test_log_viewer(self):
        from tui.widgets.log_viewer import LogViewer

        assert LogViewer is not None

    def test_agent_control_bar(self):
        from tui.widgets.agent_control_bar import AgentControlBar

        assert AgentControlBar is not None

    def test_dependency_graph(self):
        from tui.widgets.dependency_graph import DependencyGraphWidget

        assert DependencyGraphWidget is not None


# ============================================================================
# Screen Import Tests
# ============================================================================


class TestScreenImports:
    """Verify all screens import without errors."""

    def test_project_selector(self):
        from tui.screens.project_selector import ProjectSelectorScreen, NewProjectModal

        assert ProjectSelectorScreen is not None
        assert NewProjectModal is not None

    def test_dashboard(self):
        from tui.screens.dashboard import DashboardScreen

        assert DashboardScreen is not None

    def test_settings(self):
        from tui.screens.settings import SettingsScreen

        assert SettingsScreen is not None

    def test_feature_detail(self):
        from tui.screens.feature_detail import FeatureDetailScreen

        assert FeatureDetailScreen is not None

    def test_add_feature(self):
        from tui.screens.add_feature import AddFeatureScreen

        assert AddFeatureScreen is not None

    def test_help(self):
        from tui.screens.help import HelpScreen

        assert HelpScreen is not None


# ============================================================================
# App Import Tests
# ============================================================================


class TestAppImports:
    """Verify app and message classes import."""

    def test_app(self):
        from tui.app import AutoForgeApp

        assert AutoForgeApp is not None

    def test_ws_event(self):
        from tui.app import WSEvent

        assert WSEvent is not None

    def test_entry_point(self):
        from tui.__main__ import main

        assert callable(main)

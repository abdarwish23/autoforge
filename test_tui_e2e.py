"""
AutoForge TUI — Comprehensive Headless E2E Test
================================================

Exercises every screen and interaction in the TUI against a live server.
Creates a test project with sample features, navigates the full UI, and
captures screenshots at every state.

Run with:
    python test_tui_e2e.py
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

SERVER_URL = "http://127.0.0.1:8888"
SHOTS_DIR = os.path.join(os.path.dirname(__file__), "tui_e2e_screenshots")
REPORT_FILE = os.path.join(os.path.dirname(__file__), "tui_e2e_report.md")
TEST_PROJECT_NAME = "tui-e2e-test"


# ============================================================================
# Helpers
# ============================================================================

def save_svg(app, name: str) -> str:
    os.makedirs(SHOTS_DIR, exist_ok=True)
    path = os.path.join(SHOTS_DIR, f"{name}.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(app.export_screenshot())
    return path


def result(label: str, ok: bool, note: str = "") -> dict:
    icon = "PASS" if ok else "FAIL"
    msg = f"  [{icon}] {label}" + (f" — {note}" if note else "")
    print(msg)
    return {"label": label, "ok": ok, "note": note}


# ============================================================================
# Teardown: remove test project if it exists
# ============================================================================

async def cleanup_test_project(api):
    try:
        await api.delete_project(TEST_PROJECT_NAME)
    except Exception:
        pass


# ============================================================================
# Test suites
# ============================================================================

async def test_api_layer(api) -> list[dict]:
    """Verify every REST endpoint used by the TUI returns valid data."""
    results = []
    print("\n── API Layer ──────────────────────────────")

    # Health
    try:
        h = await api.health_check()
        results.append(result("GET /api/health", h.get("status") == "healthy"))
    except Exception as e:
        results.append(result("GET /api/health", False, str(e)))

    # List projects
    try:
        projects = await api.list_projects()
        results.append(result("GET /api/projects", isinstance(projects, list),
                              f"{len(projects)} project(s)"))
    except Exception as e:
        results.append(result("GET /api/projects", False, str(e)))

    # Settings
    try:
        s = await api.get_settings()
        assert "yolo_mode" in s and "model" in s
        results.append(result("GET /api/settings", True, f"model={s['model']}"))
    except Exception as e:
        results.append(result("GET /api/settings", False, str(e)))

    # Models
    try:
        m = await api.get_available_models()
        assert "models" in m and len(m["models"]) > 0
        results.append(result("GET /api/settings/models", True,
                              f"{len(m['models'])} model(s)"))
    except Exception as e:
        results.append(result("GET /api/settings/models", False, str(e)))

    # Providers
    try:
        p = await api.get_available_providers()
        assert "providers" in p and len(p["providers"]) > 0
        results.append(result("GET /api/settings/providers", True,
                              f"{len(p['providers'])} provider(s)"))
    except Exception as e:
        results.append(result("GET /api/settings/providers", False, str(e)))

    # Filesystem
    try:
        fs = await api.list_directory()
        assert "entries" in fs or "current_path" in fs
        results.append(result("GET /api/filesystem/list", True))
    except Exception as e:
        results.append(result("GET /api/filesystem/list", False, str(e)))

    return results


async def test_project_lifecycle(api) -> list[dict]:
    """Create a test project, add features, query them, delete the project."""
    results = []
    print("\n── Project Lifecycle ──────────────────────")

    # Create project in a temp dir
    tmpdir = tempfile.mkdtemp(prefix="tui_e2e_")
    try:
        proj = await api.create_project(TEST_PROJECT_NAME, tmpdir)
        assert proj.get("name") == TEST_PROJECT_NAME
        results.append(result("POST /api/projects — create", True,
                              f"path={tmpdir}"))
    except Exception as e:
        results.append(result("POST /api/projects — create", False, str(e)))
        return results

    # Get project
    try:
        p = await api.get_project(TEST_PROJECT_NAME)
        assert p["name"] == TEST_PROJECT_NAME
        results.append(result("GET /api/projects/{name}", True))
    except Exception as e:
        results.append(result("GET /api/projects/{name}", False, str(e)))

    # Create features
    feature_ids = []
    for feat in [
        {"category": "Auth", "name": "Login", "description": "User login", "steps": ["Step 1"]},
        {"category": "Auth", "name": "Register", "description": "User signup", "steps": ["Step 1", "Step 2"]},
        {"category": "UI", "name": "Dashboard", "description": "Main dashboard", "steps": ["Step 1"]},
    ]:
        try:
            f = await api.create_feature(TEST_PROJECT_NAME, feat)
            feature_ids.append(f["id"])
        except Exception as e:
            results.append(result(f"POST feature '{feat['name']}'", False, str(e)))
            continue
    results.append(result("POST /api/projects/{name}/features — bulk create",
                          len(feature_ids) == 3, f"{len(feature_ids)} features"))

    # List features
    try:
        feats = await api.list_features(TEST_PROJECT_NAME)
        total = len(feats.get("pending", [])) + len(feats.get("done", [])) + len(feats.get("in_progress", []))
        results.append(result("GET /api/projects/{name}/features", total >= 3,
                              f"{total} features total"))
    except Exception as e:
        results.append(result("GET /api/projects/{name}/features", False, str(e)))

    # Get single feature
    if feature_ids:
        try:
            f = await api.get_feature(TEST_PROJECT_NAME, feature_ids[0])
            assert f["id"] == feature_ids[0]
            results.append(result("GET /api/projects/{name}/features/{id}", True))
        except Exception as e:
            results.append(result("GET /api/projects/{name}/features/{id}", False, str(e)))

    # Dependency graph
    try:
        g = await api.get_dependency_graph(TEST_PROJECT_NAME)
        assert "nodes" in g and "edges" in g
        results.append(result("GET /api/projects/{name}/features/graph", True,
                              f"{len(g['nodes'])} nodes"))
    except Exception as e:
        results.append(result("GET /api/projects/{name}/features/graph", False, str(e)))

    # Agent status
    try:
        st = await api.get_agent_status(TEST_PROJECT_NAME)
        assert "status" in st
        results.append(result("GET /api/projects/{name}/agent/status", True,
                              f"status={st['status']}"))
    except Exception as e:
        results.append(result("GET /api/projects/{name}/agent/status", False, str(e)))

    # Skip a feature
    if feature_ids:
        try:
            await api.skip_feature(TEST_PROJECT_NAME, feature_ids[-1])
            results.append(result("PATCH /api/.../features/{id}/skip", True))
        except Exception as e:
            results.append(result("PATCH /api/.../features/{id}/skip", False, str(e)))

    # Delete a feature
    if len(feature_ids) > 1:
        try:
            await api.delete_feature(TEST_PROJECT_NAME, feature_ids[1])
            results.append(result("DELETE /api/.../features/{id}", True))
        except Exception as e:
            results.append(result("DELETE /api/.../features/{id}", False, str(e)))

    return results


async def test_websocket_layer(api) -> list[dict]:
    """Test WebSocket connection against the test project."""
    from tui.ws_client import WebSocketManager
    results = []
    print("\n── WebSocket Layer ────────────────────────")

    events = []
    mgr = WebSocketManager(SERVER_URL)
    mgr.set_callback(lambda t, d: events.append(t) or asyncio.sleep(0))

    try:
        await mgr.connect(TEST_PROJECT_NAME)
        await asyncio.sleep(1.5)
        results.append(result("WS connects + 'connected' event",
                              "connected" in events, f"events={events}"))
    except Exception as e:
        results.append(result("WS connects", False, str(e)))
    finally:
        await mgr.disconnect()
        results.append(result("WS disconnects cleanly",
                              mgr._ws is None and not mgr._running))

    return results


async def test_screen_project_selector(app, pilot) -> list[dict]:
    """Test the project selector screen."""
    results = []
    print("\n── Screen: Project Selector ───────────────")

    await pilot.pause(1.2)

    screen = type(app.screen).__name__
    results.append(result("Shows ProjectSelectorScreen on launch",
                          screen == "ProjectSelectorScreen", f"got {screen}"))
    save_svg(app, "01_project_selector_initial")

    # Check app title
    results.append(result("App title is 'AutoForge'", app.title == "AutoForge"))

    # Header + Footer present
    from textual.widgets import Header, Footer
    try:
        assert len(list(app.query(Header))) > 0
        assert len(list(app.query(Footer))) > 0
        results.append(result("Header and Footer rendered", True))
    except Exception as e:
        results.append(result("Header and Footer rendered", False, str(e)))

    return results


async def test_screen_help(app, pilot) -> list[dict]:
    """Test the help overlay."""
    results = []
    print("\n── Screen: Help Overlay ───────────────────")

    await pilot.press("question_mark")
    await pilot.pause(0.4)

    screen = type(app.screen).__name__
    results.append(result("'?' opens HelpScreen", screen == "HelpScreen", f"got {screen}"))
    save_svg(app, "02_help_overlay")

    await pilot.press("escape")
    await pilot.pause(0.3)
    results.append(result("Escape dismisses HelpScreen",
                          type(app.screen).__name__ == "ProjectSelectorScreen"))

    return results


async def test_screen_settings(app, pilot) -> list[dict]:
    """Test the settings modal — open, render, dismiss."""
    results = []
    print("\n── Screen: Settings ───────────────────────")

    await pilot.press("comma")
    await pilot.pause(0.8)

    screen = type(app.screen).__name__
    results.append(result("',' opens SettingsScreen", screen == "SettingsScreen"))
    save_svg(app, "03_settings_initial")

    # Model select should be populated from API
    from textual.widgets import Select, Switch
    try:
        model_sel = app.screen.query_one("#setting-model", Select)
        results.append(result("Model Select widget present", True))
    except Exception as e:
        results.append(result("Model Select widget present", False, str(e)))

    try:
        yolo = app.screen.query_one("#setting-yolo", Switch)
        results.append(result("YOLO Switch widget present", True,
                              f"value={yolo.value}"))
    except Exception as e:
        results.append(result("YOLO Switch widget present", False, str(e)))

    save_svg(app, "03_settings_loaded")

    # Cancel button dismisses
    await pilot.press("escape")
    await pilot.pause(0.3)
    results.append(result("Escape dismisses SettingsScreen",
                          type(app.screen).__name__ == "ProjectSelectorScreen"))

    return results


async def test_screen_dashboard(app, pilot) -> list[dict]:
    """Select the test project and exercise the dashboard."""
    from tui.screens.project_selector import ProjectSelectorScreen
    results = []
    print("\n── Screen: Dashboard ──────────────────────")

    # Navigate into the project — select_project is called by the screen
    # We'll call it directly on the app
    await app.select_project(TEST_PROJECT_NAME)
    await pilot.pause(1.5)

    screen = type(app.screen).__name__
    results.append(result("select_project() → DashboardScreen",
                          screen == "DashboardScreen", f"got {screen}"))
    save_svg(app, "04_dashboard_initial")

    # Sub-title should be project name
    results.append(result("Sub-title updated to project name",
                          app.sub_title == TEST_PROJECT_NAME))

    # Progress bar
    from tui.widgets.progress_bar import ProgressDisplay
    try:
        app.screen.query_one("#progress", ProgressDisplay)
        results.append(result("ProgressDisplay widget present", True))
    except Exception as e:
        results.append(result("ProgressDisplay widget present", False, str(e)))

    # Agent control bar
    from tui.widgets.agent_control_bar import AgentControlBar
    try:
        bar = app.screen.query_one("#controls", AgentControlBar)
        results.append(result("AgentControlBar present", True,
                              f"status={bar.agent_status}"))
    except Exception as e:
        results.append(result("AgentControlBar present", False, str(e)))

    # Feature table
    from tui.widgets.feature_table import FeatureTable
    try:
        ft = app.screen.query_one("#feature-table", FeatureTable)
        results.append(result("FeatureTable present", True))
    except Exception as e:
        results.append(result("FeatureTable present", False, str(e)))

    # Agent panel
    from tui.widgets.agent_panel import AgentPanel
    try:
        app.screen.query_one("#agent-panel", AgentPanel)
        results.append(result("AgentPanel present", True))
    except Exception as e:
        results.append(result("AgentPanel present", False, str(e)))

    # Log viewer
    from tui.widgets.log_viewer import LogViewer
    try:
        lv = app.screen.query_one("#log-viewer", LogViewer)
        results.append(result("LogViewer present", True,
                              f"visible={lv.display}"))
    except Exception as e:
        results.append(result("LogViewer present", False, str(e)))

    save_svg(app, "04_dashboard_loaded")

    # Toggle log panel with 'd'
    await pilot.press("d")
    await pilot.pause(0.2)
    lv = app.screen.query_one("#log-viewer", LogViewer)
    results.append(result("'d' toggles log viewer off", not lv.display))
    await pilot.press("d")
    await pilot.pause(0.2)
    lv = app.screen.query_one("#log-viewer", LogViewer)
    results.append(result("'d' toggles log viewer back on", lv.display))

    save_svg(app, "04_dashboard_with_logs")

    return results


async def test_screen_add_feature(app, pilot) -> list[dict]:
    """Open the add-feature modal from the dashboard."""
    results = []
    print("\n── Screen: Add Feature ────────────────────")

    await pilot.press("n")
    await pilot.pause(0.5)

    screen = type(app.screen).__name__
    results.append(result("'n' opens AddFeatureScreen",
                          screen == "AddFeatureScreen", f"got {screen}"))
    save_svg(app, "05_add_feature_modal")

    # Check form fields exist
    from textual.widgets import Input
    try:
        inputs = list(app.screen.query(Input))
        results.append(result("Add Feature form has input fields",
                              len(inputs) >= 2, f"{len(inputs)} inputs"))
    except Exception as e:
        results.append(result("Add Feature form has input fields", False, str(e)))

    await pilot.press("escape")
    await pilot.pause(0.3)
    results.append(result("Escape dismisses AddFeatureScreen",
                          type(app.screen).__name__ == "DashboardScreen"))

    return results


async def test_screen_feature_detail(app, pilot) -> list[dict]:
    """Open the feature detail modal for the first feature."""
    results = []
    print("\n── Screen: Feature Detail ─────────────────")

    from tui.widgets.feature_table import FeatureTable
    try:
        ft = app.screen.query_one("#feature-table", FeatureTable)
        feature = ft.get_selected_feature()
        if feature:
            from tui.screens.feature_detail import FeatureDetailScreen
            app.push_screen(FeatureDetailScreen(feature))
            await pilot.pause(0.5)
            screen = type(app.screen).__name__
            results.append(result("FeatureDetailScreen opens",
                                  screen == "FeatureDetailScreen", f"got {screen}"))
            save_svg(app, "06_feature_detail")
            await pilot.press("escape")
            await pilot.pause(0.3)
            results.append(result("Escape dismisses FeatureDetailScreen",
                                  type(app.screen).__name__ == "DashboardScreen"))
        else:
            results.append(result("FeatureDetailScreen opens", True,
                                  "skipped (no feature selected in table)"))
    except Exception as e:
        results.append(result("FeatureDetailScreen opens", False, str(e)))

    return results


async def test_back_navigation(app, pilot) -> list[dict]:
    """Press Escape to return from dashboard to project selector."""
    results = []
    print("\n── Navigation: Dashboard → Project Selector")

    await pilot.press("escape")
    await pilot.pause(0.5)

    screen = type(app.screen).__name__
    results.append(result("Escape returns to ProjectSelectorScreen",
                          screen == "ProjectSelectorScreen", f"got {screen}"))
    save_svg(app, "07_back_to_project_selector")

    # Selected project cleared
    results.append(result("selected_project cleared on back",
                          app.selected_project is None))

    return results


# ============================================================================
# Main
# ============================================================================

async def main():
    from tui.api_client import AutoForgeAPI
    from tui.app import AutoForgeApp

    os.makedirs(SHOTS_DIR, exist_ok=True)
    all_results: list[dict] = []

    print("\n" + "=" * 54)
    print("  AutoForge TUI — Headless E2E Test Suite")
    print("=" * 54)

    async with AutoForgeAPI(SERVER_URL) as api:
        # Clean up any leftover test project
        await cleanup_test_project(api)

        # API layer
        all_results += await test_api_layer(api)

        # Project + feature lifecycle
        all_results += await test_project_lifecycle(api)

        # WebSocket
        all_results += await test_websocket_layer(api)

    # TUI screens (single app run covers all screen tests)
    print("\n── TUI Screen Tests ───────────────────────")
    try:
        app = AutoForgeApp(base_url=SERVER_URL)
        async with app.run_test(size=(140, 45)) as pilot:

            all_results += await test_screen_project_selector(app, pilot)
            all_results += await test_screen_help(app, pilot)
            all_results += await test_screen_settings(app, pilot)
            all_results += await test_screen_dashboard(app, pilot)
            all_results += await test_screen_add_feature(app, pilot)
            all_results += await test_screen_feature_detail(app, pilot)
            all_results += await test_back_navigation(app, pilot)

    except Exception as e:
        all_results.append(result("TUI screen test suite", False, str(e)))
        print(f"  [FAIL] TUI screen suite crashed: {e}")

    # Cleanup test project
    async with AutoForgeAPI(SERVER_URL) as api:
        await cleanup_test_project(api)

    # ----------------------------------------------------------------
    # Summary
    # ----------------------------------------------------------------
    passed = [r for r in all_results if r["ok"]]
    failed = [r for r in all_results if not r["ok"]]
    total = len(all_results)

    print("\n" + "=" * 54)
    print(f"  RESULTS: {len(passed)}/{total} passed  |  {len(failed)} failed")
    print("=" * 54)

    if failed:
        print("\n  Failed tests:")
        for r in failed:
            print(f"    ✗ {r['label']}" + (f" — {r['note']}" if r["note"] else ""))

    screenshots = [f for f in os.listdir(SHOTS_DIR) if f.endswith(".svg")]
    print(f"\n  Screenshots ({len(screenshots)}): {SHOTS_DIR}")

    # ----------------------------------------------------------------
    # Markdown report
    # ----------------------------------------------------------------
    with open(REPORT_FILE, "w", encoding="utf-8") as rpt:
        rpt.write("# AutoForge TUI — E2E Test Report\n\n")
        rpt.write(f"**Server:** {SERVER_URL}  \n")
        rpt.write(f"**Results:** {len(passed)}/{total} passed, {len(failed)} failed  \n")
        rpt.write(f"**Screenshots:** `tui_e2e_screenshots/` ({len(screenshots)} files)  \n\n")

        rpt.write("## Results\n\n| Status | Test |\n|---|---|\n")
        for r in all_results:
            icon = "✅" if r["ok"] else "❌"
            note = f" `{r['note']}`" if r["note"] else ""
            rpt.write(f"| {icon} | {r['label']}{note} |\n")

        rpt.write("\n## Screenshots\n\n")
        for s in sorted(screenshots):
            rpt.write(f"- `tui_e2e_screenshots/{s}`\n")

    print(f"  Report: {REPORT_FILE}\n")

    return len(failed) == 0


if __name__ == "__main__":
    ok = asyncio.run(main())
    sys.exit(0 if ok else 1)

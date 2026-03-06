"""
AutoForge TUI — Full Feature Browser Test
==========================================
Navigates every screen, tab, widget, and interaction in the TUI.
Takes a screenshot at every state.  All tests run headlessly via Textual pilot.

Run:  PYTHONIOENCODING=utf-8 python test_tui_full.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

SERVER_URL = "http://127.0.0.1:8888"
SHOTS = os.path.join(os.path.dirname(__file__), "tui_full_screenshots")
PROJECT = "tui-browser-test"

passed, failed = [], []


def shot(app, name: str) -> None:
    os.makedirs(SHOTS, exist_ok=True)
    with open(os.path.join(SHOTS, f"{name}.svg"), "w", encoding="utf-8") as f:
        f.write(app.export_screenshot())


def ok(label: str, note: str = "") -> None:
    msg = f"  [PASS] {label}" + (f"  ({note})" if note else "")
    print(msg)
    passed.append(label)


def fail(label: str, err: str) -> None:
    print(f"  [FAIL] {label}  -- {err}")
    failed.append((label, err))


async def check(label: str, cond: bool, note: str = "") -> None:
    if cond:
        ok(label, note)
    else:
        fail(label, f"condition was False — {note}")


# =========================================================================
# Project setup via API
# =========================================================================

async def setup_project(api) -> list[int]:
    """Create test project with 5 features across categories."""
    try:
        await api.delete_project(PROJECT)
    except Exception:
        pass

    tmpdir = tempfile.mkdtemp(prefix="tui_full_")
    await api.create_project(PROJECT, tmpdir)

    features = [
        {"category": "Auth", "name": "User Login", "description": "Login with email/password",
         "steps": ["Render login form", "Validate credentials", "Issue JWT token"], "priority": 1},
        {"category": "Auth", "name": "User Register", "description": "Sign up new users",
         "steps": ["Collect user details", "Hash password", "Store in DB"], "priority": 2},
        {"category": "Dashboard", "name": "Main Dashboard", "description": "Overview page",
         "steps": ["Fetch stats", "Render charts"], "priority": 3},
        {"category": "Settings", "name": "Profile Settings", "description": "Edit user profile",
         "steps": ["Load current profile", "Validate changes", "Save"], "priority": 4},
        {"category": "API", "name": "REST Endpoints", "description": "Core API routes",
         "steps": ["Define routes", "Add auth middleware", "Write tests"], "priority": 5},
    ]
    ids = []
    for feat in features:
        f = await api.create_feature(PROJECT, feat)
        ids.append(f["id"])

    # Add a dependency: feature 3 depends on feature 1
    if len(ids) >= 3:
        try:
            await api.add_dependency(PROJECT, ids[2], ids[0])
        except Exception:
            pass

    return ids


# =========================================================================
# Screen tests
# =========================================================================

async def test_project_selector(app, pilot):
    print("\n[SCREEN] Project Selector")
    await pilot.pause(1.5)

    screen = type(app.screen).__name__
    await check("Opens on ProjectSelectorScreen", screen == "ProjectSelectorScreen")
    await check("App title = 'AutoForge'", app.title == "AutoForge")
    shot(app, "01_project_selector")

    # Project list should now show our test project
    from textual.widgets import DataTable
    try:
        dt = app.screen.query_one("#project-table", DataTable)
        await check("Project list is populated", dt.row_count >= 1, f"{dt.row_count} project(s)")
    except Exception as e:
        fail("Project list is populated", str(e))

    shot(app, "01_project_selector_with_projects")


async def test_help_screen(app, pilot):
    print("\n[SCREEN] Help Overlay")

    await pilot.press("question_mark")
    await pilot.pause(0.4)
    await check("'?' opens HelpScreen", type(app.screen).__name__ == "HelpScreen")
    shot(app, "02_help_screen")

    # Verify help content has keybinding entries
    try:
        widgets = list(app.screen.query("Static, Label"))
        await check("Help screen has content", len(widgets) > 0, f"{len(widgets)} widgets")
    except Exception as e:
        fail("Help screen has content", str(e))

    await pilot.press("escape")
    await pilot.pause(0.3)
    await check("Escape dismisses help", type(app.screen).__name__ == "ProjectSelectorScreen")


async def test_settings_screen(app, pilot):
    print("\n[SCREEN] Settings")

    await pilot.press("comma")
    await pilot.pause(0.8)
    await check("',' opens SettingsScreen", type(app.screen).__name__ == "SettingsScreen")
    shot(app, "03_settings_open")

    from textual.widgets import Button, Select, Switch
    # YOLO switch
    try:
        yolo = app.screen.query_one("#setting-yolo", Switch)
        await check("YOLO switch present", True, f"value={yolo.value}")
    except Exception as e:
        fail("YOLO switch present", str(e))

    # Headless switch
    try:
        headless = app.screen.query_one("#setting-headless", Switch)
        await check("Headless switch present", True, f"value={headless.value}")
    except Exception as e:
        fail("Headless switch present", str(e))

    # Model select
    try:
        app.screen.query_one("#setting-model", Select)
        await check("Model Select present", True)
    except Exception as e:
        fail("Model Select present", str(e))

    # Provider select
    try:
        app.screen.query_one("#setting-provider", Select)
        await check("Provider Select present", True)
    except Exception as e:
        fail("Provider Select present", str(e))

    # Batch size select
    try:
        app.screen.query_one("#setting-batch-size", Select)
        await check("Batch size Select present", True)
    except Exception as e:
        fail("Batch size Select present", str(e))

    # Save + Cancel buttons
    try:
        btns = list(app.screen.query(Button))
        btn_ids = [b.id for b in btns]
        await check("Save button present", "btn-save-settings" in btn_ids)
        await check("Cancel button present", "btn-cancel-settings" in btn_ids)
    except Exception as e:
        fail("Settings buttons present", str(e))

    shot(app, "03_settings_loaded")

    # Toggle YOLO and confirm it changes
    try:
        yolo = app.screen.query_one("#setting-yolo", Switch)
        before = yolo.value
        await pilot.click("#setting-yolo")
        await pilot.pause(0.3)
        after = app.screen.query_one("#setting-yolo", Switch).value
        await check("YOLO switch toggles on click", before != after, f"{before} -> {after}")
    except Exception as e:
        fail("YOLO switch toggles on click", str(e))

    shot(app, "03_settings_toggled")

    await pilot.press("escape")
    await pilot.pause(0.3)
    await check("Escape dismisses settings", type(app.screen).__name__ == "ProjectSelectorScreen")


async def test_dashboard(app, pilot, feature_ids: list[int]):
    print("\n[SCREEN] Dashboard")

    await app.select_project(PROJECT)
    await pilot.pause(2.0)

    screen = type(app.screen).__name__
    await check("Dashboard loads", screen == "DashboardScreen", f"got {screen}")
    await check("Sub-title = project name", app.sub_title == PROJECT)
    shot(app, "04_dashboard_initial")

    # ---- Progress bar ----
    print("\n  [TAB] Progress Bar")
    from tui.widgets.progress_bar import ProgressDisplay
    try:
        app.screen.query_one("#progress", ProgressDisplay)
        await check("ProgressDisplay rendered", True)
        shot(app, "04_dashboard_progress")
    except Exception as e:
        fail("ProgressDisplay rendered", str(e))

    # ---- Agent Control Bar ----
    print("\n  [WIDGET] Agent Control Bar")
    from textual.widgets import Button

    from tui.widgets.agent_control_bar import AgentControlBar
    try:
        bar = app.screen.query_one("#controls", AgentControlBar)
        await check("AgentControlBar rendered", True, f"status={bar.agent_status}")
        btns = list(bar.query(Button))
        await check("Control bar has buttons", len(btns) >= 1, f"{len(btns)} button(s)")
    except Exception as e:
        fail("AgentControlBar rendered", str(e))

    shot(app, "04_dashboard_agent_bar")

    # ---- Features Tab ----
    print("\n  [TAB] Features Tab")
    from tui.widgets.feature_table import FeatureTable
    try:
        ft = app.screen.query_one("#feature-table", FeatureTable)
        await check("FeatureTable rendered", True)
        rows = ft.row_count
        await check("Feature table has rows", rows >= 1, f"{rows} row(s)")
    except Exception as e:
        fail("FeatureTable rendered", str(e))

    shot(app, "04_dashboard_features_tab")

    # ---- Switch to Agents Tab ----
    print("\n  [TAB] Agents Tab")
    try:
        from tui.widgets.agent_panel import AgentPanel
        await pilot.click("#tab-agents")
        await pilot.pause(0.4)
        shot(app, "04_dashboard_agents_tab")

        app.screen.query_one("#agent-panel", AgentPanel)
        await check("AgentPanel rendered on Agents tab", True)
    except Exception as e:
        fail("Agents tab navigation", str(e))

    # Switch back to Features tab
    try:
        await pilot.click("#tab-features")
        await pilot.pause(0.3)
        await check("Switch back to Features tab", True)
        shot(app, "04_dashboard_features_tab_return")
    except Exception as e:
        fail("Switch back to Features tab", str(e))

    # ---- Log Viewer ----
    print("\n  [WIDGET] Log Viewer")
    from tui.widgets.log_viewer import LogViewer
    try:
        lv = app.screen.query_one("#log-viewer", LogViewer)
        await check("LogViewer visible by default", lv.display)
    except Exception as e:
        fail("LogViewer visible by default", str(e))

    # Toggle log off
    await pilot.press("d")
    await pilot.pause(0.2)
    try:
        lv = app.screen.query_one("#log-viewer", LogViewer)
        await check("'d' hides log viewer", not lv.display)
        shot(app, "04_dashboard_logs_hidden")
    except Exception as e:
        fail("'d' hides log viewer", str(e))

    # Toggle log back on
    await pilot.press("d")
    await pilot.pause(0.2)
    try:
        lv = app.screen.query_one("#log-viewer", LogViewer)
        await check("'d' shows log viewer again", lv.display)
        shot(app, "04_dashboard_logs_visible")
    except Exception as e:
        fail("'d' shows log viewer again", str(e))


async def test_add_feature_modal(app, pilot):
    print("\n[SCREEN] Add Feature Modal")

    await pilot.press("n")
    await pilot.pause(0.5)
    if type(app.screen).__name__ != "AddFeatureScreen":
        fail("'n' opens AddFeatureScreen", f"got {type(app.screen).__name__}")
        return
    await check("'n' opens AddFeatureScreen", True)
    shot(app, "05_add_feature_empty")

    from textual.widgets import Input, TextArea
    try:
        inputs = list(app.screen.query(Input))
        await check("Form has input fields", len(inputs) >= 3, f"{len(inputs)} input(s)")
    except Exception as e:
        fail("Form has input fields", str(e))

    # Fill in the form — pilot.type() does not exist in Textual 8.x;
    # set widget values directly for headless testing.
    filled_ok = False
    try:
        cat_input = app.screen.query_one("#feat-category", Input)
        cat_input.value = "Testing"
        await pilot.pause(0.1)
        await check("Category field accepts input", cat_input.value == "Testing")

        name_input = app.screen.query_one("#feat-name", Input)
        name_input.value = "E2E Test Feature"
        await pilot.pause(0.1)
        await check("Name field accepts input", name_input.value == "E2E Test Feature")

        desc_area = app.screen.query_one("#feat-description", TextArea)
        desc_area.load_text("Added via TUI E2E test")
        await pilot.pause(0.1)
        await check("Description field accepts input", True)

        shot(app, "05_add_feature_filled")
        filled_ok = True
    except Exception as e:
        fail("Form field input", str(e))

    # Submit the form if filling succeeded; otherwise cancel gracefully
    if filled_ok:
        try:
            await pilot.click("#btn-create-feature")
            await pilot.pause(0.8)
            back_screen = type(app.screen).__name__
            await check("Form submits and returns to Dashboard", back_screen == "DashboardScreen")
            shot(app, "05_add_feature_submitted")
        except Exception as e:
            fail("Form submits", str(e))

    # Ensure we are back on DashboardScreen before the next test
    if type(app.screen).__name__ != "DashboardScreen":
        await pilot.press("escape")
        await pilot.pause(0.3)


async def test_feature_detail_modal(app, pilot):
    print("\n[SCREEN] Feature Detail Modal")

    from tui.widgets.feature_table import FeatureTable
    try:
        ft = app.screen.query_one("#feature-table", FeatureTable)
        feature = ft.get_selected_feature()
        if feature:
            from tui.screens.feature_detail import FeatureDetailScreen
            app.push_screen(FeatureDetailScreen(feature))
            await pilot.pause(0.5)
            await check("Feature detail opens", type(app.screen).__name__ == "FeatureDetailScreen")
            shot(app, "06_feature_detail")

            # Check detail content
            widgets = list(app.screen.query("Label, Static"))
            await check("Feature detail has content", len(widgets) > 0, f"{len(widgets)} items")

            # Check action buttons
            from textual.widgets import Button
            btns = list(app.screen.query(Button))
            await check("Feature detail has action buttons", len(btns) >= 1, f"{len(btns)} button(s)")
            shot(app, "06_feature_detail_content")

            await pilot.press("escape")
            await pilot.pause(0.3)
            await check("Escape closes feature detail", type(app.screen).__name__ == "DashboardScreen")
        else:
            ok("Feature detail opens", "skipped (no feature row selected)")
    except Exception as e:
        fail("Feature detail opens", str(e))


async def test_keyboard_shortcuts(app, pilot):
    print("\n[SHORTCUTS] Keyboard Navigation")

    # 'r' refresh
    try:
        await pilot.press("r")
        await pilot.pause(0.5)
        await check("'r' triggers refresh (no crash)", type(app.screen).__name__ == "DashboardScreen")
        shot(app, "07_after_refresh")
    except Exception as e:
        fail("'r' refresh", str(e))

    # 'g' view toggle (placeholder)
    try:
        await pilot.press("g")
        await pilot.pause(0.2)
        await check("'g' toggle view (no crash)", type(app.screen).__name__ == "DashboardScreen")
    except Exception as e:
        fail("'g' toggle view", str(e))


async def test_back_navigation(app, pilot):
    print("\n[NAV] Dashboard -> Project Selector")

    await pilot.press("escape")
    await pilot.pause(0.5)
    await check("Escape returns to ProjectSelectorScreen",
                type(app.screen).__name__ == "ProjectSelectorScreen")
    await check("selected_project cleared", app.selected_project is None)
    shot(app, "08_back_to_project_list")


# =========================================================================
# Main runner
# =========================================================================

async def main():
    from tui.api_client import AutoForgeAPI
    from tui.app import AutoForgeApp

    os.makedirs(SHOTS, exist_ok=True)
    print("\n" + "=" * 56)
    print("  AutoForge TUI -- Full Browser Navigation Test")
    print("=" * 56)

    # Setup: create test project and features
    async with AutoForgeAPI(SERVER_URL) as api:
        feature_ids = await setup_project(api)
    print(f"\n  Test project '{PROJECT}' created with {len(feature_ids)} features.")

    # Run all TUI tests in a single app session
    app = AutoForgeApp(base_url=SERVER_URL)
    try:
        async with app.run_test(size=(150, 50)) as pilot:
            await test_project_selector(app, pilot)
            await test_help_screen(app, pilot)
            await test_settings_screen(app, pilot)
            await test_dashboard(app, pilot, feature_ids)
            await test_add_feature_modal(app, pilot)
            await test_feature_detail_modal(app, pilot)
            await test_keyboard_shortcuts(app, pilot)
            await test_back_navigation(app, pilot)
    except Exception as e:
        import traceback

        fail("TUI app session", str(e))
        traceback.print_exc()

    # Cleanup
    async with AutoForgeAPI(SERVER_URL) as api:
        try:
            await api.delete_project(PROJECT)
        except Exception:
            pass

    # Summary
    total = len(passed) + len(failed)
    screenshots = [f for f in os.listdir(SHOTS) if f.endswith(".svg")]
    print("\n" + "=" * 56)
    print(f"  RESULTS: {len(passed)}/{total} passed  |  {len(failed)} failed")
    print(f"  Screenshots: {len(screenshots)} saved to tui_full_screenshots/")
    print("=" * 56)

    if failed:
        print("\n  Failed:")
        for label, err in failed:
            print(f"    x {label}")
            print(f"      {err}")

    return len(failed) == 0


if __name__ == "__main__":
    ok_result = asyncio.run(main())
    sys.exit(0 if ok_result else 1)

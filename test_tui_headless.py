"""
Headless integration test for AutoForge TUI.
Runs the Textual app against the live server, captures screenshots,
and exercises key interactions without a real terminal.
"""
from __future__ import annotations

import asyncio
import os
import sys

# Ensure tui package is importable from project root
sys.path.insert(0, os.path.dirname(__file__))

SERVER_URL = "http://127.0.0.1:8888"
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "tui_screenshots")


async def run_headless_test():
    from tui.app import AutoForgeApp

    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    results = []

    print("\n=== AutoForge TUI Headless Test ===\n")

    # ----------------------------------------------------------------
    # Test 1: App starts and shows project selector
    # ----------------------------------------------------------------
    print("[1/5] Testing: App launches and shows project selector...")
    try:
        app = AutoForgeApp(base_url=SERVER_URL)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(1.0)  # let on_mount finish

            # Check we're on the project selector screen
            screen_name = type(app.screen).__name__
            assert screen_name == "ProjectSelectorScreen", (
                f"Expected ProjectSelectorScreen, got {screen_name}"
            )

            svg = app.export_screenshot()
            path = os.path.join(SCREENSHOT_DIR, "01_project_selector.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)

            print(f"   PASS  Screen: {screen_name}")
            print(f"   Screenshot saved: {path}")
            results.append(("App launch / Project selector", True, None))
    except Exception as e:
        print(f"   FAIL  {e}")
        results.append(("App launch / Project selector", False, str(e)))

    # ----------------------------------------------------------------
    # Test 2: Help overlay opens with '?'
    # ----------------------------------------------------------------
    print("\n[2/5] Testing: Help overlay (press '?')...")
    try:
        app = AutoForgeApp(base_url=SERVER_URL)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(1.0)
            await pilot.press("question_mark")
            await pilot.pause(0.3)

            screen_name = type(app.screen).__name__
            assert screen_name == "HelpScreen", (
                f"Expected HelpScreen, got {screen_name}"
            )

            svg = app.export_screenshot()
            path = os.path.join(SCREENSHOT_DIR, "02_help_overlay.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)

            # Dismiss help
            await pilot.press("escape")
            await pilot.pause(0.2)
            assert type(app.screen).__name__ == "ProjectSelectorScreen"

            print("   PASS  Help overlay opens and dismisses correctly")
            print(f"   Screenshot saved: {path}")
            results.append(("Help overlay", True, None))
    except Exception as e:
        print(f"   FAIL  {e}")
        results.append(("Help overlay", False, str(e)))

    # ----------------------------------------------------------------
    # Test 3: Settings screen opens with ','
    # ----------------------------------------------------------------
    print("\n[3/5] Testing: Settings screen (press ',')...")
    try:
        app = AutoForgeApp(base_url=SERVER_URL)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(1.0)
            await pilot.press("comma")
            await pilot.pause(0.5)

            screen_name = type(app.screen).__name__
            assert screen_name == "SettingsScreen", (
                f"Expected SettingsScreen, got {screen_name}"
            )

            svg = app.export_screenshot()
            path = os.path.join(SCREENSHOT_DIR, "03_settings_screen.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)

            await pilot.press("escape")
            await pilot.pause(0.2)

            print("   PASS  Settings screen opens correctly")
            print(f"   Screenshot saved: {path}")
            results.append(("Settings screen", True, None))
    except Exception as e:
        print(f"   FAIL  {e}")
        results.append(("Settings screen", False, str(e)))

    # ----------------------------------------------------------------
    # Test 4: API connectivity - projects list loads
    # ----------------------------------------------------------------
    print("\n[4/5] Testing: API connectivity (project list loads)...")
    try:
        from tui.api_client import AutoForgeAPI
        async with AutoForgeAPI(SERVER_URL) as api:
            projects = await api.list_projects()
            assert isinstance(projects, list), "Expected list of projects"
            print(f"   PASS  API reachable, {len(projects)} project(s) registered")
            results.append(("API connectivity", True, None))
    except Exception as e:
        print(f"   FAIL  {e}")
        results.append(("API connectivity", False, str(e)))

    # ----------------------------------------------------------------
    # Test 5: WebSocket connects and receives event
    # ----------------------------------------------------------------
    print("\n[5/5] Testing: WebSocket manager connects to server...")
    try:
        from tui.api_client import AutoForgeAPI
        from tui.ws_client import WebSocketManager

        # First get a project to test with
        async with AutoForgeAPI(SERVER_URL) as api:
            projects = await api.list_projects()

        if not projects:
            print("   SKIP  No projects registered — WebSocket test skipped")
            results.append(("WebSocket connection", True, "skipped (no projects)"))
        else:
            project_name = projects[0]["name"]
            received = []

            async def on_event(event_type, data):
                received.append(event_type)

            mgr = WebSocketManager(SERVER_URL)
            mgr.set_callback(on_event)
            await mgr.connect(project_name)
            await asyncio.sleep(1.5)
            await mgr.disconnect()

            assert "connected" in received, f"Expected 'connected' event, got {received}"
            print(f"   PASS  WebSocket connected to project '{project_name}'")
            print(f"   Events received: {received}")
            results.append(("WebSocket connection", True, None))
    except Exception as e:
        print(f"   FAIL  {e}")
        results.append(("WebSocket connection", False, str(e)))

    # ----------------------------------------------------------------
    # Summary
    # ----------------------------------------------------------------
    print("\n" + "=" * 50)
    print("RESULTS SUMMARY")
    print("=" * 50)
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    for name, ok, err in results:
        status = "PASS" if ok else "FAIL"
        note = f" ({err})" if err and ok else f": {err}" if err else ""
        print(f"  [{status}] {name}{note}")
    print(f"\n  {passed}/{total} tests passed")
    print(f"\n  Screenshots saved to: {SCREENSHOT_DIR}")
    print("=" * 50 + "\n")

    return passed == total


if __name__ == "__main__":
    ok = asyncio.run(run_headless_test())
    sys.exit(0 if ok else 1)

#!/usr/bin/env python3
"""
One-time Discord login for maplestory.watch, kept in a dedicated Chrome profile.

  python3 browser_login.py          Open a normal (non-automated) Chrome window to log in.
  python3 browser_login.py --save   Attach to that window, check the login and save the
                                    session to .browser_profile/storage_state.json.

The login window is plain Chrome with nothing attached to it, because Discord and
Cloudflare loop their human checks when the browser is driven by automation.
Keep the window open until --save has run.
"""
import json
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(BASE_DIR, ".browser_profile")
STATE_PATH = os.path.join(PROFILE_DIR, "storage_state.json")
START_URL = "https://maplestory.watch/market"
DEBUG_PORT = 9333


def open_login_window() -> int:
    os.makedirs(PROFILE_DIR, exist_ok=True)
    subprocess.run(
        [
            "open", "-na", "Google Chrome", "--args",
            f"--user-data-dir={PROFILE_DIR}",
            f"--remote-debugging-port={DEBUG_PORT}",
            "--no-first-run",
            "--no-default-browser-check",
            START_URL,
        ],
        check=True,
    )
    print("[login] Chrome opened. Log in with Discord and leave the window open.")
    return 0


def save_session() -> int:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{DEBUG_PORT}")
        context = browser.contexts[0]
        resp = context.request.get("https://maplestory.watch/api/me")
        print("[login] /api/me ->", resp.status, resp.text()[:300])
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(context.storage_state(), f)
        os.chmod(STATE_PATH, 0o600)
        print("[login] Session saved to", STATE_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(save_session() if "--save" in sys.argv[1:] else open_login_window())

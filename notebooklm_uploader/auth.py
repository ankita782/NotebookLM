"""
Handles Google authentication for NotebookLM via Playwright.
Saves browser session state to a local file so subsequent runs
skip manual login. Auth state is stored with owner-only permissions.
"""

import os
import json
import logging
from pathlib import Path
from playwright.sync_api import sync_playwright, Page, BrowserContext

logger = logging.getLogger(__name__)

NOTEBOOKLM_URL = "https://notebooklm.google.com/"
AUTH_STATE_FILE = Path(".auth_state.json")


def _set_secure_permissions(file_path: Path) -> None:
    # Rule 11: owner read/write only — prevents other users reading session tokens
    os.chmod(file_path, 0o600)


def login_and_save_session() -> None:
    """
    Opens a visible browser for the user to log in manually with Google.
    Saves the authenticated session state to AUTH_STATE_FILE.
    Must be run once before bulk_upload can operate headlessly.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("\n" + "=" * 60)
        print("ACTION REQUIRED: Log in to NotebookLM in the browser window.")
        print("Once you see your notebooks, come back here and press Enter.")
        print("=" * 60 + "\n")

        page.goto(NOTEBOOKLM_URL)
        input("Press Enter after you have successfully logged in...")

        context.storage_state(path=str(AUTH_STATE_FILE))
        _set_secure_permissions(AUTH_STATE_FILE)
        browser.close()

    print(f"Session saved to {AUTH_STATE_FILE}. Future runs will not require login.")


def load_authenticated_context(playwright, headed: bool = False) -> BrowserContext:
    """
    Returns a browser context loaded with the saved session state.
    Pass headed=True (via --headed flag) to see the browser while it runs —
    useful for debugging selector issues.
    Raises FileNotFoundError if login_and_save_session() has not been run.
    """
    if not AUTH_STATE_FILE.exists():
        raise FileNotFoundError(
            f"Auth state not found at '{AUTH_STATE_FILE}'.\n"
            "Run:  python -m notebooklm_uploader.main --login"
        )

    browser = playwright.chromium.launch(headless=not headed)
    context = browser.new_context(storage_state=str(AUTH_STATE_FILE))
    return context


def is_session_valid(page: Page) -> bool:
    """
    Checks whether the loaded session is still authenticated by
    navigating to NotebookLM and checking for a known logged-in element.
    """
    page.goto(NOTEBOOKLM_URL, wait_until="domcontentloaded", timeout=45_000)
    # If we are redirected to accounts.google.com the session has expired
    return "accounts.google.com" not in page.url

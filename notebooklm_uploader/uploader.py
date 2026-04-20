"""
Core Playwright logic for adding sources to NotebookLM notebooks.
Supports two source types:
  - file : uploads a local PDF/TXT/DOCX/PPTX via the file upload dialog
  - url  : pastes a website URL into the Websites source dialog
"""

import logging
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)

# Timeouts (ms)
PAGE_LOAD_TIMEOUT = 45_000
DIALOG_TIMEOUT    = 20_000
UPLOAD_TIMEOUT    = 90_000


class UploadError(Exception):
    pass


# ---------------------------------------------------------------------------
# Notebook navigation
# ---------------------------------------------------------------------------

def _source_picker_is_open(page: Page) -> bool:
    """
    Returns True if the Add Sources dialog is already visible on screen.
    The dialog shows 'Upload files', 'Websites', 'Drive', 'Copied text' buttons.
    This dialog opens automatically when NotebookLM loads with ?addSource=true.
    """
    try:
        page.wait_for_selector("text=Upload files", timeout=5_000)
        return True
    except PlaywrightTimeout:
        return False


def _open_source_picker(page: Page) -> None:
    """
    Ensures the Add Sources dialog is open.
    If it is already open (auto-opened on page load), does nothing.
    Otherwise clicks the '+ Add sources' button.
    """
    if _source_picker_is_open(page):
        logger.debug("Source picker is already open.")
        return

    logger.debug("Source picker not open — clicking '+ Add sources'.")
    add_source_selectors = [
        "text=Add sources",
        "text=Add source",
        '[aria-label="Add sources"]',
        "button:has-text('Add sources')",
    ]
    clicked = False
    for selector in add_source_selectors:
        try:
            btn = page.locator(selector).first
            if btn.is_visible(timeout=3_000):
                btn.click()
                # Wait for the dialog to appear
                page.wait_for_selector("text=Upload files", timeout=DIALOG_TIMEOUT)
                clicked = True
                logger.debug("Opened source picker via: %s", selector)
                break
        except PlaywrightTimeout:
            continue

    if not clicked:
        raise UploadError(
            "Could not open the Add Sources dialog.\n"
            "Run with --headed to inspect the page."
        )


def open_notebook(page: Page, notebook_url: str) -> None:
    """
    Navigate to a notebook and confirm the source picker is ready.
    Appends ?addSource=true so NotebookLM auto-opens the Add Sources dialog.
    Uses domcontentloaded (not networkidle) because NotebookLM is a live SPA
    that never stops background requests and would always timeout on networkidle.
    """
    # Append ?addSource=true to auto-open the source picker dialog on load
    url_with_param = notebook_url.rstrip("?") + "?addSource=true"
    logger.info("Opening notebook: %s", url_with_param)
    page.goto(url_with_param, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)

    # Wait for the 'Upload files' button inside the auto-opened source picker
    ready_selectors = [
        "text=Upload files",   # source picker auto-opened via ?addSource=true
        "text=Add sources",    # fallback: picker closed, button in sidebar visible
        "text=Add source",
    ]
    loaded = False
    for selector in ready_selectors:
        try:
            page.wait_for_selector(selector, timeout=15_000)
            loaded = True
            logger.debug("Notebook ready — matched: %s", selector)
            break
        except PlaywrightTimeout:
            continue

    if not loaded:
        raise UploadError(
            f"Notebook did not load.\nURL: {url_with_param}\n"
            "Run with --headed to inspect the page."
        )


# ---------------------------------------------------------------------------
# Source upload helpers
# ---------------------------------------------------------------------------

def _source_already_exists(page: Page, label: str) -> bool:
    """
    Returns True if a source with a matching label is already listed,
    preventing duplicate uploads on re-runs.
    """
    # Close source picker first so we can see the sources list
    _close_source_picker(page)
    exists = page.locator(f"text={label[:40]}").count() > 0
    return exists


def _close_source_picker(page: Page) -> None:
    """Closes the source picker dialog if it is open (press Escape)."""
    try:
        if page.locator("text=Upload files").is_visible(timeout=1_500):
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
    except Exception:
        pass


def add_file_source(page: Page, file_path: Path) -> None:
    """
    Uploads a local file to the open notebook.
    Skips if a source with the same filename already exists.
    """
    filename = file_path.name

    if _source_already_exists(page, filename):
        logger.info("  [SKIP] '%s' already exists as a source.", filename)
        return

    logger.info("  [FILE] Uploading '%s' ...", filename)

    # Ensure the source picker dialog is open
    _open_source_picker(page)

    try:
        # Wrap the 'Upload files' click inside expect_file_chooser so
        # Playwright intercepts the OS file dialog before it opens.
        page.locator("text=Upload files").first.wait_for(state="visible", timeout=DIALOG_TIMEOUT)
        with page.expect_file_chooser(timeout=DIALOG_TIMEOUT) as fc_info:
            page.locator("text=Upload files").first.click()

        fc_info.value.set_files(str(file_path))
        logger.debug("File attached to chooser: %s", file_path)

        # After selection, NotebookLM may show an Insert/Add button
        confirm_selectors = [
            "button:has-text('Insert')",
            "button:has-text('Add')",
            "button:has-text('Upload')",
            "text=Insert",
        ]
        for sel in confirm_selectors:
            try:
                btn = page.locator(sel).last
                if btn.is_visible(timeout=4_000):
                    btn.click()
                    logger.debug("Confirmed via: %s", sel)
                    break
            except PlaywrightTimeout:
                continue

        # Wait for the source card to appear in the sources list
        page.wait_for_selector(f"text={filename[:40]}", timeout=UPLOAD_TIMEOUT)
        logger.info("  [OK]   '%s' uploaded.", filename)

    except PlaywrightTimeout as exc:
        raise UploadError(f"Timeout uploading '{filename}'") from exc


def add_url_source(page: Page, url: str) -> None:
    """
    Adds a website URL as a source to the open notebook.
    Skips if the same URL is already present.
    """
    if _source_already_exists(page, url):
        logger.info("  [SKIP] URL already exists as a source: %s", url)
        return

    logger.info("  [URL]  Adding source URL: %s", url)

    _open_source_picker(page)

    try:
        # Click the 'Websites' button — exact label from the NotebookLM UI
        websites_btn = page.locator("text=Websites").first
        websites_btn.wait_for(state="visible", timeout=DIALOG_TIMEOUT)
        websites_btn.click()
        page.wait_for_timeout(600)

        url_input = page.locator(
            'input[type="url"], input[type="text"][placeholder*="http"], '
            'input[placeholder*="URL"], input[placeholder*="url"], '
            'input[placeholder*="link"], input[placeholder*="website"]'
        ).first
        url_input.fill(url)

        # Click Insert/Add to confirm
        confirm_selectors = [
            "button:has-text('Insert')",
            "button:has-text('Add')",
            "text=Insert",
        ]
        for sel in confirm_selectors:
            try:
                btn = page.locator(sel).last
                if btn.is_visible(timeout=4_000):
                    btn.click()
                    break
            except PlaywrightTimeout:
                continue

        page.wait_for_timeout(4_000)
        logger.info("  [OK]   URL source added: %s", url)

    except PlaywrightTimeout as exc:
        raise UploadError(f"Timeout adding URL '{url}'") from exc


# ---------------------------------------------------------------------------
# Main per-notebook routine
# ---------------------------------------------------------------------------

def upload_sources_to_notebook(page: Page, notebook: dict[str, Any]) -> dict[str, Any]:
    """
    Processes all sources for one notebook entry.
    Returns a summary dict with counts of successes, skips, and failures.
    """
    name    = notebook["name"]
    url     = notebook["url"]
    sources = notebook["sources"]

    result = {"name": name, "total": len(sources), "ok": 0, "skipped": 0, "failed": 0, "errors": []}

    if not sources:
        logger.info("[%s] No sources configured — skipping.", name)
        return result

    try:
        open_notebook(page, url)
    except UploadError as exc:
        logger.error("[%s] Could not open notebook: %s", name, exc)
        result["failed"] = len(sources)
        result["errors"].append(str(exc))
        return result

    for source in sources:
        try:
            if source["type"] == "file":
                add_file_source(page, source["path"])
            elif source["type"] == "url":
                add_url_source(page, source["url"])
            result["ok"] += 1
        except UploadError as exc:
            logger.error("[%s] Failed to add source: %s", name, exc)
            result["failed"] += 1
            result["errors"].append(str(exc))

        time.sleep(2)

    logger.info(
        "[%s] Done — %d uploaded, %d failed out of %d sources.",
        name, result["ok"], result["failed"], result["total"],
    )
    return result

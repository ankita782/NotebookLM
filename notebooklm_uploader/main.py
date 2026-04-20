"""
Entry point for NotebookLM bulk uploader.

Usage
-----
# Step 1 — one-time login (opens a browser window):
    python -m notebooklm_uploader.main --login

# Step 2 — bulk upload all configured notebooks:
    python -m notebooklm_uploader.main

# Upload only specific notebooks by name:
    python -m notebooklm_uploader.main --only "Daily Ops" "KnowledgeTransfer"

# Dry run — validates config and lists what would be uploaded without doing it:
    python -m notebooklm_uploader.main --dry-run

# Use a custom config file:
    python -m notebooklm_uploader.main --config /path/to/my_notebooks.json

# Run with visible browser (headed) to debug selector issues:
    python -m notebooklm_uploader.main --only "RLM" --headed
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from .auth import login_and_save_session, load_authenticated_context, is_session_valid
from .config import load_config, ConfigError
from .uploader import upload_sources_to_notebook

DEFAULT_CONFIG = Path(__file__).parent.parent / "config" / "notebooks.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bulk-upload documents to NotebookLM notebooks via Playwright."
    )
    parser.add_argument(
        "--login",
        action="store_true",
        help="Open browser for manual Google login and save session. Run once before uploading.",
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG),
        help=f"Path to notebooks.json config (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        metavar="NOTEBOOK_NAME",
        help="Upload only the named notebooks (case-sensitive, space-separated).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate config and print plan without uploading anything.",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in visible (headed) mode. Use this to debug selector issues.",
    )
    return parser.parse_args()


def _print_dry_run(notebooks: list) -> None:
    print("\n=== DRY RUN — nothing will be uploaded ===\n")
    for nb in notebooks:
        sources = nb["sources"]
        print(f"  Notebook : {nb['name']}")
        print(f"  URL      : {nb['url']}")
        if sources:
            for s in sources:
                if s["type"] == "file":
                    print(f"    [FILE] {s['path']}")
                else:
                    print(f"    [URL]  {s['url']}")
        else:
            print("    (no sources configured)")
        print()


def _print_summary(results: list) -> None:
    print("\n" + "=" * 60)
    print("UPLOAD SUMMARY")
    print("=" * 60)
    total_ok = total_failed = 0
    for r in results:
        status = "OK" if r["failed"] == 0 else "PARTIAL" if r["ok"] > 0 else "FAILED"
        print(f"  [{status:7}] {r['name']}  —  {r['ok']} uploaded, {r['failed']} failed")
        if r["errors"]:
            for err in r["errors"]:
                print(f"             ERROR: {err}")
        total_ok += r["ok"]
        total_failed += r["failed"]
    print("-" * 60)
    print(f"  Total uploaded: {total_ok}   Total failed: {total_failed}")
    print("=" * 60 + "\n")


def main() -> None:
    args = _parse_args()

    # --login: interactive session setup, then exit
    if args.login:
        login_and_save_session()
        return

    # Load and validate config
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        logger.error("Config error: %s", exc)
        sys.exit(1)

    notebooks = config["notebooks"]

    # Filter to --only list if provided
    if args.only:
        requested = set(args.only)
        notebooks = [nb for nb in notebooks if nb["name"] in requested]
        missing = requested - {nb["name"] for nb in notebooks}
        if missing:
            logger.warning("Notebook(s) not found in config: %s", ", ".join(missing))
        if not notebooks:
            logger.error("No matching notebooks found. Check --only names against config.")
            sys.exit(1)

    if not notebooks:
        logger.info("No notebooks with sources to upload. Add entries to notebooks.json.")
        return

    # Dry run: just print the plan
    if args.dry_run:
        _print_dry_run(notebooks)
        return

    logger.info("Starting upload for %d notebook(s).", len(notebooks))

    if args.headed:
        logger.info("Running in headed mode — browser window will be visible.")

    results = []
    with sync_playwright() as p:
        context = load_authenticated_context(p, headed=args.headed)
        page = context.new_page()

        # Validate session is still alive before starting bulk work
        if not is_session_valid(page):
            logger.error(
                "Session has expired. Re-run with --login to refresh it."
            )
            context.browser.close()
            sys.exit(1)

        for notebook in notebooks:
            result = upload_sources_to_notebook(page, notebook)
            results.append(result)

        context.browser.close()

    _print_summary(results)


if __name__ == "__main__":
    main()

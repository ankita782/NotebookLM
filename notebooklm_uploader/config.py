"""
Loads and validates the notebooks.json configuration.
All file paths are resolved and sandboxed to base_docs_dir
to prevent path traversal (Rule 1: Do Not Use User Input in File Paths).
"""

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

NOTEBOOKLM_BASE = "https://notebooklm.google.com/notebook/"
ALLOWED_FILE_EXTENSIONS = {".pdf", ".txt", ".md", ".docx", ".pptx"}


class ConfigError(Exception):
    pass


def _safe_resolve_path(base_dir: Path, relative_path: str) -> Path:
    """
    Resolves a relative doc path against base_dir and validates
    the resolved path stays within base_dir (prevents path traversal).
    """
    resolved = (base_dir / relative_path).resolve()
    # Rule 1: Ensure resolved path is inside the declared base directory
    if not str(resolved).startswith(str(base_dir.resolve())):
        raise ConfigError(
            f"Path traversal detected: '{relative_path}' resolves outside base_docs_dir."
        )
    return resolved


def _validate_url(url: str) -> str:
    """Accepts only https:// URLs to prevent javascript: or file: injection."""
    if not url.startswith("https://"):
        raise ConfigError(f"Only https:// URLs are allowed. Got: '{url}'")
    return url


def _validate_notebook_url(url: str) -> str:
    """Ensures the notebook URL points to notebooklm.google.com."""
    if not url.startswith(NOTEBOOKLM_BASE):
        raise ConfigError(
            f"Notebook URL must start with '{NOTEBOOKLM_BASE}'. Got: '{url}'"
        )
    return url


def load_config(config_path: str) -> dict[str, Any]:
    """
    Loads notebooks.json, validates all paths and URLs, and returns
    a config dict with fully resolved file paths ready for use.
    """
    config_file = Path(config_path).resolve()
    if not config_file.exists():
        raise ConfigError(f"Config file not found: {config_file}")

    with config_file.open("r", encoding="utf-8") as f:
        # Rule 7: json is safe; no pickle/yaml with untrusted data
        raw: dict[str, Any] = json.load(f)

    base_docs_dir = Path(raw.get("base_docs_dir", "")).resolve()
    if not base_docs_dir.exists():
        raise ConfigError(f"base_docs_dir does not exist: '{base_docs_dir}'")

    notebooks = raw.get("notebooks", [])
    if not isinstance(notebooks, list):
        raise ConfigError("'notebooks' must be a list in config.")

    validated_notebooks = []
    for nb in notebooks:
        name = nb.get("name", "").strip()
        if not name:
            raise ConfigError("Each notebook entry must have a non-empty 'name'.")

        nb_url = nb.get("url", "")
        if "REPLACE_WITH_NOTEBOOK_ID" in nb_url:
            logger.warning("Notebook '%s' has a placeholder URL — skipping.", name)
            continue

        _validate_notebook_url(nb_url)

        validated_sources = []
        for source in nb.get("sources", []):
            source_type = source.get("type")

            if source_type == "file":
                rel_path = source.get("path", "")
                resolved = _safe_resolve_path(base_docs_dir, rel_path)
                ext = resolved.suffix.lower()
                if ext not in ALLOWED_FILE_EXTENSIONS:
                    raise ConfigError(
                        f"Unsupported file type '{ext}' in notebook '{name}'. "
                        f"Allowed: {ALLOWED_FILE_EXTENSIONS}"
                    )
                if not resolved.exists():
                    logger.warning(
                        "File not found for notebook '%s': %s — skipping.", name, resolved
                    )
                    continue
                validated_sources.append({"type": "file", "path": resolved})

            elif source_type == "url":
                validated_sources.append(
                    {"type": "url", "url": _validate_url(source.get("url", ""))}
                )
            else:
                raise ConfigError(
                    f"Unknown source type '{source_type}' in notebook '{name}'. "
                    "Use 'file' or 'url'."
                )

        validated_notebooks.append({
            "name": name,
            "url": nb_url,
            "sources": validated_sources,
        })

    logger.info("Config loaded: %d notebooks ready for upload.", len(validated_notebooks))
    return {"base_docs_dir": base_docs_dir, "notebooks": validated_notebooks}

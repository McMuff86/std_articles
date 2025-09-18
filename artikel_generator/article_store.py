"""
Data store utilities for the Article Generator.

Responsibilities:
- Load articles from JSON (robust against missing/corrupt files)
- Add an article with validation and duplicate-id check
- Save articles using atomic write semantics and a backup file

Notes:
- Code is intentionally verbose and explicit for readability.
- All user-facing strings are managed by the GUI; this module returns
  status messages in English.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Tuple, Any


def _ensure_parent_directory(target_file: Path) -> None:
    """Ensure the parent directory for the target file exists."""
    target_file.parent.mkdir(parents=True, exist_ok=True)


def _backup_file_if_exists(main_path: Path, backup_path: Path) -> None:
    """Create/replace backup file with the current main file contents if main exists."""
    if main_path.exists():
        try:
            # Read current content and write it to backup (overwrite if exists)
            data = main_path.read_bytes()
            backup_path.write_bytes(data)
        except Exception:
            # Backup best-effort; never raise here to avoid blocking save
            pass


def load_articles(path: str | Path) -> Dict[str, Any]:
    """
    Load articles JSON from the given path.

    Behavior:
    - If the file does not exist, return {"articles": []}.
    - If the JSON is corrupt, write a backup to articles.bak.json and return an empty list.
    - If the file exists and is valid, return its JSON object.
    """
    file_path = Path(path)

    if not file_path.exists():
        return {"articles": []}

    try:
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        # Normalize structure
        if not isinstance(data, dict) or "articles" not in data or not isinstance(data["articles"], list):
            return {"articles": []}
        return data
    except json.JSONDecodeError:
        # Corrupt file: create/replace backup and recover to empty
        backup_path = file_path.with_name("articles.bak.json")
        try:
            # Copy raw bytes to backup for forensic recovery
            raw = file_path.read_bytes()
            backup_path.write_bytes(raw)
        except Exception:
            # Best-effort backup
            pass
        return {"articles": []}
    except OSError:
        # I/O error: treat as empty to allow the app to continue
        return {"articles": []}


def add_article(
    data: Dict[str, Any],
    article_id: str,
    name: str,
    image_path: str | None = None,
    cad_3dm_path: str | None = None,
) -> Tuple[bool, str]:
    """
    Validate and add a new article to the in-memory data structure.

    Returns (ok, message):
    - ok=True when appended; ok=False on validation/duplicate errors
    - message is a user-friendly English text
    """
    # Normalize and validate inputs
    normalized_id = (article_id or "").strip()
    normalized_name = (name or "").strip()
    normalized_image = (image_path or "").strip()
    normalized_cad = (cad_3dm_path or "").strip()

    if not normalized_id:
        return False, "ID is required."
    if not normalized_name:
        return False, "Name is required."

    # Ensure structure exists
    if not isinstance(data, dict):
        data = {"articles": []}
    articles = data.setdefault("articles", [])

    # Duplicate check (exact id match)
    existing_ids = {str(item.get("id", "")) for item in articles}
    if normalized_id in existing_ids:
        return False, "ID already exists."

    # Append new article, include optional fields only when provided
    new_article: Dict[str, Any] = {"id": normalized_id, "name": normalized_name}
    if normalized_image:
        new_article["image_path"] = normalized_image
    if normalized_cad:
        new_article["cad_3dm_path"] = normalized_cad
    articles.append(new_article)
    return True, "Article added."


def delete_article(data: Dict[str, Any], article_id: str) -> Tuple[bool, str]:
    """
    Delete an article by id from the in-memory data structure.

    Returns (ok, message):
    - ok=True when an item was removed; ok=False if not found/invalid input
    - message is a user-friendly English text
    """
    normalized_id = (article_id or "").strip()
    if not normalized_id:
        return False, "ID is required."

    if not isinstance(data, dict) or not isinstance(data.get("articles"), list):
        return False, "No data available."

    articles = data["articles"]
    index_to_remove = None
    for idx, item in enumerate(articles):
        if str(item.get("id", "")) == normalized_id:
            index_to_remove = idx
            break

    if index_to_remove is None:
        return False, "ID not found."

    del articles[index_to_remove]
    return True, "Article deleted."


def update_article(
    data: Dict[str, Any],
    original_id: str,
    new_article_id: str,
    name: str,
    image_path: str | None = None,
    cad_3dm_path: str | None = None,
) -> Tuple[bool, str]:
    """
    Update an existing article identified by original_id with new values.

    - Validates required fields (id, name)
    - Prevents duplicate ids if id is changed
    - Optional fields are set when provided, removed when blank/None

    Returns (ok, message).
    """
    if not isinstance(data, dict) or not isinstance(data.get("articles"), list):
        return False, "No data available."

    normalized_original_id = (original_id or "").strip()
    normalized_new_id = (new_article_id or "").strip()
    normalized_name = (name or "").strip()
    normalized_image = (image_path or "").strip()
    normalized_cad = (cad_3dm_path or "").strip()

    if not normalized_original_id:
        return False, "Original ID is required."
    if not normalized_new_id:
        return False, "ID is required."
    if not normalized_name:
        return False, "Name is required."

    articles = data["articles"]

    # Find the article to update
    index_to_update = None
    for idx, item in enumerate(articles):
        if str(item.get("id", "")) == normalized_original_id:
            index_to_update = idx
            break

    if index_to_update is None:
        return False, "ID not found."

    # Duplicate check if ID is being changed
    if normalized_new_id != normalized_original_id:
        existing_ids = {str(item.get("id", "")) for item in articles}
        if normalized_new_id in existing_ids:
            return False, "ID already exists."

    # Update fields
    target = articles[index_to_update]
    target["id"] = normalized_new_id
    target["name"] = normalized_name

    if normalized_image:
        target["image_path"] = normalized_image
    else:
        # Remove if blank
        if "image_path" in target:
            del target["image_path"]

    if normalized_cad:
        target["cad_3dm_path"] = normalized_cad
    else:
        if "cad_3dm_path" in target:
            del target["cad_3dm_path"]

    return True, "Article updated."

def save_articles(path: str | Path, data: Dict[str, Any]) -> None:
    """
    Save the given data to JSON using atomic write and a prior backup.

    Steps:
    1) Ensure parent directory exists
    2) If the target file exists, write/replace a backup file articles.bak.json
    3) Write to a temporary file in the same directory
    4) fsync the temp file and atomically replace the target
    """
    file_path = Path(path)
    _ensure_parent_directory(file_path)

    # Step 2: backup if main exists
    backup_path = file_path.with_name("articles.bak.json")
    _backup_file_if_exists(file_path, backup_path)

    # Step 3: write to temp and atomically replace
    temp_path = file_path.with_name("articles.tmp.json")

    # Normalize structure before writing
    serializable: Dict[str, Any] = {"articles": []}
    if isinstance(data, dict) and isinstance(data.get("articles"), list):
        serializable = {"articles": list(data["articles"])}

    # Write JSON to temporary file
    with temp_path.open("w", encoding="utf-8") as tf:
        json.dump(serializable, tf, indent=2, ensure_ascii=False)
        tf.flush()
        os.fsync(tf.fileno())

    # Atomic replace (works on Windows and POSIX)
    os.replace(temp_path, file_path)



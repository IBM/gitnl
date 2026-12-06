# SPDX-License-Identifier: Apache-2.0
"""Merge artifact persistence for gitnl.

Manages the `.gitnl/merges/` directory:

- Writing merged intent text to `.gitnl/merges/<sha>/intent.md`, where
  <sha> is a content hash of the intent.
- Updating `.gitnl/merges/index` to map each merged file path to its
  artifact hash.
- Reading existing artifacts for future analysis or display.
"""

# this file has been modified with the assistance of IBM Bob

from __future__ import annotations

import hashlib
from pathlib import Path


def _merges_dir(repo_root: str) -> Path:
    return Path(repo_root) / ".gitnl" / "merges"


def _index_path(repo_root: str) -> Path:
    return _merges_dir(repo_root) / "index"


def save_merged_intent(
    file_path: str, intent_text: str, repo_root: str = "."
) -> None:
    """Persist *intent_text* as the merged intent for *file_path*.

    Storage layout::

        .gitnl/merges/<sha>/intent.md   ← intent text (content-addressed)
        .gitnl/merges/index             ← one line per file: "<file_path> <sha>"

    Idempotent: writing the same intent twice does not duplicate files or
    index entries.  Writing a new intent for the same file path updates the
    index entry in place.

    Args:
        file_path:   Repository-relative path of the merged file.
        intent_text: Merged intent paragraph to persist.
        repo_root:   Root of the repository (default: current directory).
    """
    sha = hashlib.sha256(intent_text.encode("utf-8")).hexdigest()

    # Create the content-addressed directory and write intent.md
    intent_dir = _merges_dir(repo_root) / sha
    intent_dir.mkdir(parents=True, exist_ok=True)

    intent_file = intent_dir / "intent.md"
    if not intent_file.exists():
        intent_file.write_text(intent_text, encoding="utf-8")

    # Read existing index (create empty if absent)
    index_file = _index_path(repo_root)
    index_file.parent.mkdir(parents=True, exist_ok=True)

    if index_file.exists():
        lines = index_file.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    # Replace or append the entry for this file_path
    new_line = f"{file_path} {sha}"
    updated = [new_line if line.startswith(f"{file_path} ") else line for line in lines]
    if new_line not in updated:
        updated.append(new_line)

    index_file.write_text("\n".join(updated) + "\n", encoding="utf-8")


def read_merged_intent(file_path: str, repo_root: str = ".") -> str | None:
    """Return the stored merged intent for *file_path*, or ``None`` if absent.

    Args:
        file_path: Repository-relative path of the merged file.
        repo_root: Root of the repository (default: current directory).

    Returns:
        Intent text string, or ``None`` if no artifact exists for *file_path*.
    """
    index_file = _index_path(repo_root)
    if not index_file.exists():
        return None

    prefix = f"{file_path} "
    for line in index_file.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            sha = line[len(prefix):].strip()
            intent_file = _merges_dir(repo_root) / sha / "intent.md"
            if intent_file.exists():
                return intent_file.read_text(encoding="utf-8")
            return None

    return None

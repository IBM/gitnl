# SPDX-License-Identifier: Apache-2.0
"""File classification logic for gitnl.

Determines whether a given file path is a natural-language (NL) file or a
code file.  Classification is based on:

1. Explicit overrides in .gitnl/config ([nl] and [code] sections with
   glob patterns).
2. File extension defaults (.prompt, .md, .txt → NL; everything else →
   code).

Override rules always take precedence over extension-based defaults.
Precedence (highest to lowest): [code] globs > [nl] globs > extension.
"""

# this file has been modified with the assistance of IBM Bob

import fnmatch
from pathlib import PurePosixPath

_NL_EXTENSIONS = {".prompt", ".md", ".txt"}


def is_nl_file(path: str, rules: dict) -> bool:
    """Return True if *path* is classified as a natural-language file.

    Args:
        path: The file path to classify (any separator style accepted).
        rules: Dict with keys "nl" and "code", each a list of glob patterns.
               Typically produced by :func:`gitnl.config.get_classification_rules`.

    Returns:
        True for NL files, False for code files.
    """
    # Normalise separators to forward-slash for consistent glob matching
    normalised = str(PurePosixPath(path))

    # [code] globs win over everything
    for pattern in rules.get("code", []):
        if fnmatch.fnmatch(normalised, pattern):
            return False

    # [nl] globs override extension defaults
    for pattern in rules.get("nl", []):
        if fnmatch.fnmatch(normalised, pattern):
            return True

    # Extension-based default
    suffix = PurePosixPath(normalised).suffix.lower()
    return suffix in _NL_EXTENSIONS


def classify_files(paths: list[str], rules: dict) -> dict:
    """Split *paths* into NL and code buckets.

    Args:
        paths: File paths to classify.
        rules: Classification rules dict (see :func:`is_nl_file`).

    Returns:
        {"nl": list[str], "code": list[str]}
    """
    nl: list[str] = []
    code: list[str] = []
    for path in paths:
        if is_nl_file(path, rules):
            nl.append(path)
        else:
            code.append(path)
    return {"nl": nl, "code": code}

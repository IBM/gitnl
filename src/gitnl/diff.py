# SPDX-License-Identifier: Apache-2.0
"""Diff command implementation for gitnl.

Implements ``gitnl diff`` which augments the standard Git diff with an
LLM-generated intent description for NL files.  Code files receive only
the standard diff output.  LLM failures degrade gracefully — the diff is
always shown, and a warning is printed if intent generation fails.
"""

# this file has been modified with the assistance of IBM Bob

from __future__ import annotations

import sys

from gitnl import classify, git, llm
from gitnl.config import ConfigError, get_classification_rules, get_llm_config

_INTENT_HEADER = "--- NL Intent ---"
_INTENT_FOOTER = "-----------------"


def run_diff(refs: list[str], config) -> None:
    """Execute ``gitnl diff`` for the given ref arguments.

    Args:
        refs:   List of ref strings from the CLI (0, 1, or 2 items).
        config: Merged ConfigParser from :func:`gitnl.config.load_config`.
    """
    # Resolve refs to a (ref_a, ref_b) pair
    ref_a, ref_b = _resolve_refs(refs)

    rules = get_classification_rules(config)

    changed = git.get_changed_files(ref_a, ref_b)
    if not changed:
        return

    classified = classify.classify_files(changed, rules)

    # Code files — plain diff
    for path in classified["code"]:
        diff_text = git.get_diff(ref_a, ref_b, path)
        print(diff_text)

    # NL files — diff + intent block. Validate the LLM config and build
    # the client once, so a config problem warns once instead of per file.
    client = model = None
    if classified["nl"]:
        try:
            llm_cfg = get_llm_config(config)
            client = llm.make_client(llm_cfg)
            model = llm_cfg["model"]
        except ConfigError as exc:
            print(f"[gitnl] Warning: {exc} Intent not generated.", file=sys.stderr)
        except Exception as exc:
            print(
                f"[gitnl] Warning: could not create LLM client ({exc}); "
                "intent not generated.",
                file=sys.stderr,
            )
    for path in classified["nl"]:
        diff_text = git.get_diff(ref_a, ref_b, path)
        print(diff_text)
        if client is not None:
            _print_intent(diff_text, ref_a, ref_b, path, client, model)


def _resolve_refs(refs: list[str]) -> tuple[str, str | None]:
    """Normalise a 0-, 1-, or 2-element ref list to a (ref_a, ref_b) pair."""
    if len(refs) == 0:
        return "HEAD", None  # diff working tree against HEAD
    elif len(refs) == 1:
        if ".." in refs[0]:
            parts = refs[0].split("..", 1)
            return parts[0], parts[1]
        return refs[0], None  # diff working tree against ref
    else:
        return refs[0], refs[1]


def _print_intent(
    diff_text: str,
    ref_a: str,
    ref_b: str | None,
    path: str,
    client,
    model: str,
) -> None:
    """Attempt to generate and print the intent block for an NL file.

    On any LLM failure a warning is printed to stderr and the diff output
    is left intact.
    """
    try:
        print(f"[gitnl] Generating intent for {path}...", file=sys.stderr, flush=True)

        base_content = git.get_file_at_ref(ref_a, path) or ""
        if ref_b is not None:
            changed_content = git.get_file_at_ref(ref_b, path) or ""
        else:
            changed_content = git.get_working_tree_file(path) or ""

        intent = llm.generate_intent(client, model, base_content, changed_content, diff_text)
        print(_INTENT_HEADER)
        print(intent)
        print(_INTENT_FOOTER)
    except Exception as exc:
        print(
            f"[gitnl] Warning: LLM request failed for {path} ({exc}); "
            "intent not generated.",
            file=sys.stderr,
        )

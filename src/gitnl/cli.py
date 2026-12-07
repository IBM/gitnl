# SPDX-License-Identifier: Apache-2.0
"""CLI entry point for gitnl.

gitnl is a drop-in replacement for git.  The command line is matched against
the declarative description in ``supported.toml``; matching commands are
handled by gitnl, everything else is passed through to git unchanged.
"""

# this file has been modified with the assistance of IBM Bob

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from gitnl import git, supported
from gitnl.config import ConfigError, load_config
from gitnl.git import GitError

_INIT_TEMPLATE = """\
# gitnl repository configuration
# [nl]
# prompts/**
#
# [code]
# docs/generated/*.md
#
# [llm]
# endpoint = https://api.openai.com/v1
# model = gpt-4o
"""


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------


def cmd_init(args: argparse.Namespace) -> None:
    """Create the .gitnl/ directory structure with a starter config."""
    gitnl_dir = Path(".gitnl")
    merges_dir = gitnl_dir / "merges"
    config_file = gitnl_dir / "config"

    gitnl_dir.mkdir(exist_ok=True)
    merges_dir.mkdir(exist_ok=True)

    if not config_file.exists():
        config_file.write_text(_INIT_TEMPLATE, encoding="utf-8")

    print("gitnl initialized in .gitnl/")


def cmd_diff(args: argparse.Namespace) -> None:
    """Run gitnl diff."""
    from gitnl import diff as diff_mod

    config = load_config()
    diff_mod.run_diff(args.refs, config)


def cmd_merge(args: argparse.Namespace) -> None:
    """Run gitnl merge."""
    from gitnl import merge as merge_mod

    config = load_config()
    if merge_mod.run_merge(args.branch, config) != 0:
        sys.exit(1)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def _build_namespace(handler: str, args: list[str]) -> argparse.Namespace:
    """Build the argparse-style namespace expected by a sub-command handler."""
    if handler == "diff":
        return argparse.Namespace(command="diff", refs=args)
    if handler == "merge":
        return argparse.Namespace(command="merge", branch=args[0])
    return argparse.Namespace(command=handler)


def main() -> None:
    # Load .env from the current working directory (or any parent) into
    # os.environ so GITNL_API_KEY can be set there without polluting the
    # shell environment.  find_dotenv() walks up from cwd, which means it
    # works correctly whether gitnl is run as a uv tool, pip install, or
    # directly.  load_dotenv() never overwrites a variable already set in
    # the shell environment — shell always wins over .env.
    load_dotenv(find_dotenv(usecwd=True))

    argv = sys.argv[1:]
    handlers = {"init": cmd_init, "diff": cmd_diff, "merge": cmd_merge}

    try:
        matched = supported.match(argv, supported.load_rules(), git.is_ref, git.is_ref_or_range)
        if matched is None:
            sys.exit(git.passthrough(argv))
        handlers[matched.rule.handler](
            _build_namespace(matched.rule.handler, matched.args)
        )
    except (ConfigError, GitError) as exc:
        print(f"[gitnl] Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        if os.environ.get("GITNL_DEBUG"):
            raise
        print(f"[gitnl] Unexpected error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

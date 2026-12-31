# SPDX-License-Identifier: Apache-2.0
"""Merge command implementation for gitnl.

Implements ``gitnl merge <branch>`` which:

1. Runs standard ``git merge <branch>`` to handle all code files.
2. For NL files changed only on the other branch: accepts their version.
3. For NL files changed on both branches: runs the full semantic merge
   workflow (Steps 0–5 from the spec).

The LLM is used exclusively as a merge assistant — it may not introduce
new behavioral requirements, constraints, or objectives.
"""

# this file has been modified with the assistance of IBM Bob

from __future__ import annotations

import sys
from pathlib import Path

from gitnl import artifacts, classify, git, llm
from gitnl.config import get_classification_rules, get_llm_config


def run_merge(branch: str, config) -> int:
    """Execute ``gitnl merge <branch>``.

    Args:
        branch: Name of the branch to merge into the current branch.
        config: Merged ConfigParser from :func:`gitnl.config.load_config`.

    Returns:
        0 if the merge left no unmerged paths, 1 otherwise.

    Raises:
        git.GitError: if ``git merge`` refuses to run (for example because of
            local changes). No files are touched in that case.
    """
    # Step 0 — find the common ancestor. Pin our side to a SHA, because a
    # clean ``git merge`` moves HEAD to the new merge commit.
    our_ref = git.run_git("rev-parse", "HEAD")
    merge_base = git.get_merge_base(our_ref, branch)

    # Determine which files changed on each side relative to the merge base
    our_changed = set(git.get_changed_files(merge_base, our_ref))
    their_changed = set(git.get_changed_files(merge_base, branch))

    all_changed = our_changed | their_changed
    rules = get_classification_rules(config)
    classified = classify.classify_files(list(all_changed), rules)
    nl_files = set(classified["nl"])

    both_changed = (our_changed & their_changed) & nl_files
    if both_changed:
        # Fail on config problems before git merge touches the tree.
        get_llm_config(config)

    # Run git merge — handles all code files via standard Git. For NL files
    # that need semantic merging, conflict markers may be present after this
    # step; semantic merge replaces them.
    returncode, out, err = git.merge(branch)
    if out:
        print(out, end="" if out.endswith("\n") else "\n", flush=True)
    if err:
        print(err, end="" if err.endswith("\n") else "\n", file=sys.stderr, flush=True)

    # Exit code 1 with MERGE_HEAD present means the merge stopped with
    # conflicts, which we go on to resolve. Anything else non-zero means git
    # refused to merge (local changes, unrelated histories, a merge already
    # in progress, ...): stop without touching any files.
    conflicted = returncode == 1 and git.is_merge_in_progress()
    if returncode != 0 and not conflicted:
        raise git.GitError("git merge did not run; no files were changed.")

    # NL files changed only on their branch — accept their version
    only_theirs = (their_changed - our_changed) & nl_files
    for path in sorted(only_theirs):
        git.run_git("checkout", branch, "--", path)

    # NL files changed on both branches — semantic merge
    merged_count = 0
    failed: set[str] = set()
    for path in sorted(both_changed):
        if _semantic_merge_file(path, merge_base, our_ref, branch, config):
            merged_count += 1
        else:
            failed.add(path)

    unmerged = sorted(set(git.get_unmerged_files()) | failed)
    if unmerged:
        print("[gitnl] The following paths are still unmerged:", file=sys.stderr)
        for path in unmerged:
            print(f"  {path}", file=sys.stderr)
        print("[gitnl] Resolve them, stage them with 'git add', then run 'git commit'.", file=sys.stderr)
        print("[gitnl] To abandon this merge instead, run 'git merge --abort'.", file=sys.stderr)
        return 1

    if merged_count > 0 or conflicted:
        print("[gitnl] All merges resolved and staged. Run 'git commit' to complete the merge.")
    return 0


def _semantic_merge_file(
    path: str,
    merge_base: str,
    our_ref: str,
    their_ref: str,
    config,
) -> bool:
    """Run the full semantic merge workflow for a single NL file.

    Steps 1–5 from the spec:
    1. Generate intent(Base → Ours).
    2. Generate intent(Base → Theirs).
    3. Check compatibility; handle incompatible intents interactively.
    4. Generate merge output (merged intent + patch).
    5. Persist merged intent.
    """
    print(f"[gitnl] Merging NL file: {path}", file=sys.stderr, flush=True)

    llm_cfg = get_llm_config(config)
    client = llm.make_client(llm_cfg)
    model = llm_cfg["model"]

    # Retrieve file contents at each revision
    base_content = git.get_file_at_ref(merge_base, path) or ""
    our_content = git.get_file_at_ref(our_ref, path) or ""
    their_content = git.get_file_at_ref(their_ref, path) or ""

    # Diffs relative to the merge base
    diff_ours = git.get_diff(merge_base, our_ref, path)
    diff_theirs = git.get_diff(merge_base, their_ref, path)

    # Steps 1 & 2 — intent extraction
    print("[gitnl]   Analyzing intent for current branch (ours)...", file=sys.stderr, flush=True)
    our_intent = llm.generate_intent(client, model, base_content, our_content, diff_ours)
    print("[gitnl]   Analyzing intent for incoming branch (theirs)...", file=sys.stderr, flush=True)
    their_intent = llm.generate_intent(client, model, base_content, their_content, diff_theirs)

    # Step 3 — compatibility check
    print("[gitnl]   Checking intent compatibility...", file=sys.stderr, flush=True)
    compat = llm.check_intent_compatibility(client, model, our_intent, their_intent)

    guidance: str | None = None

    if compat.get("compatible") is not True:
        print("[gitnl]   Summarizing conflict...", file=sys.stderr, flush=True)
        conflict_summary = llm.summarize_conflict(client, model, our_intent, their_intent)
        print(f"\nConflict detected in: {path}\n")
        print(f"Our intent:\n{our_intent}\n")
        print(f"Their intent:\n{their_intent}\n")
        print(f"Conflict:\n{conflict_summary}\n")

        while True:
            try:
                answer = input(
                    "Accept [O]urs / accept [T]heirs / provide [G]uidance: "
                ).strip().lower()
            except EOFError:
                print(
                    "[gitnl] Conflict in "
                    f"{path} needs a choice, but stdin is not interactive. "
                    "The merge is left in progress; rerun in a terminal, "
                    "resolve manually and run 'git commit', or abort with "
                    "'git merge --abort'.",
                    file=sys.stderr,
                )
                return False
            if answer.startswith("o"):
                result = {"merged_content": our_content, "merged_intent": our_intent}
                return _apply_and_persist(result, path, config)
            if answer.startswith("t"):
                result = {"merged_content": their_content, "merged_intent": their_intent}
                return _apply_and_persist(result, path, config)
            if answer.startswith("g"):
                break
            print("Please enter O, T, or G.")

        try:
            guidance = input("Enter guidance: ").strip() or None
        except EOFError:
            print(
                "[gitnl] Guidance needs interactive input, but stdin is "
                "not a terminal. The merge is left in progress; resolve "
                "manually and run 'git commit', or abort with "
                "'git merge --abort'.",
                file=sys.stderr,
            )
            return False
        print("[gitnl]   Applying guidance and synthesizing merged content...", file=sys.stderr, flush=True)
    else:
        print("[gitnl]   Synthesizing merged content...", file=sys.stderr, flush=True)

    # Step 4 — generate merge output (possibly with guidance)
    result = llm.generate_merged_intent(
        client, model, base_content, our_content, their_content,
        our_intent, their_intent, guidance=guidance
    )

    return _apply_and_persist(result, path, config)


def _apply_and_persist(result: dict, path: str, config) -> bool:
    """Write the merged file content to disk and persist the merged intent.

    The LLM returns the complete merged file content in ``merged_content``.
    We write it directly to the working-tree path (overwriting any conflict
    markers left by ``git merge``) and then stage the file.
    """
    merged_content = result.get("merged_content", "")
    if not merged_content:
        print(f"[gitnl] Error: LLM returned empty merged_content for {path}", file=sys.stderr)
        return False

    try:
        Path(path).write_text(merged_content, encoding="utf-8")
        git.run_git("add", path)
    except Exception as exc:
        print(f"[gitnl] Error writing merged file for {path}: {exc}", file=sys.stderr)
        return False

    artifacts.save_merged_intent(path, result["merged_intent"])
    print(f"[gitnl] Merged: {path}")
    return True

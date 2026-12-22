# SPDX-License-Identifier: Apache-2.0
"""Git subprocess wrappers for gitnl.

Provides thin, testable wrappers around Git CLI invocations used by the
diff and merge workflows:

- Retrieving file contents at specific revisions.
- Computing the merge base between two branches.
- Applying patches via git apply.
- Running plain git diff for code files.
"""

# this file has been modified with the assistance of IBM Bob

import subprocess
import tempfile
import os


class GitError(Exception):
    """Raised when a git command exits with a non-zero status."""


def run_git(*args: str, cwd: str | None = None) -> str:
    """Run ``git <args>`` and return stripped stdout.

    Args:
        *args: Arguments passed to git.
        cwd:   Working directory for the subprocess.

    Returns:
        Stripped stdout string.

    Raises:
        GitError: if the command exits with a non-zero code.
    """
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        stderr_text = (result.stderr or "").strip()
        stdout_text = (result.stdout or "").strip()
        raise GitError(stderr_text or stdout_text)
    return (result.stdout or "").strip()


def get_path_to_root(cwd: str | None = None) -> str:
    """Return the path from *cwd* up to the repository root, e.g. ``../``.

    Empty when *cwd* is already the root, or when there is no working tree
    (bare repository).

    Raises:
        GitError: if *cwd* is not inside a git repository.
    """
    return run_git("rev-parse", "--show-cdup", cwd=cwd)


def get_merge_base(branch_a: str, branch_b: str, cwd: str | None = None) -> str:
    """Return the SHA of the common ancestor of *branch_a* and *branch_b*."""
    return run_git("merge-base", branch_a, branch_b, cwd=cwd)


def get_file_at_ref(ref: str, path: str, cwd: str | None = None) -> str | None:
    """Return file content at *ref*, or None if the file does not exist there.

    A git exit code of 128 (path not found at that ref) is treated as a
    non-existent file rather than an error.
    """
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode == 128:
        return None
    if result.returncode != 0:
        raise GitError((result.stderr or "").strip())
    return result.stdout


def get_changed_files(
    ref_a: str, ref_b: str | None = None, cwd: str | None = None
) -> list[str]:
    """Return the list of files changed between *ref_a* and *ref_b*.

    When *ref_b* is None the comparison is against the working tree.
    """
    if ref_b is None:
        raw = run_git("diff", "--name-only", ref_a, cwd=cwd)
    else:
        raw = run_git("diff", "--name-only", ref_a, ref_b, cwd=cwd)
    return [line for line in raw.splitlines() if line]


def get_diff(
    ref_a: str,
    ref_b: str | None = None,
    path: str | None = None,
    cwd: str | None = None,
) -> str:
    """Return the unified diff between *ref_a* and *ref_b* for *path*.

    When *ref_b* is None the diff is against the working tree.
    When *path* is None the diff covers all changed files.
    """
    args = ["diff", ref_a]
    if ref_b is not None:
        args.append(ref_b)
    if path is not None:
        args += ["--", path]
    return run_git(*args, cwd=cwd)


def apply_patch(patch: str, cwd: str | None = None) -> None:
    """Apply *patch* to the working tree using ``git apply``.

    Runs ``git apply --check`` first — if that fails the working tree is
    left untouched and a :class:`GitError` is raised.  Only if the check
    passes does the actual apply run.

    Args:
        patch: Patch text in ``git format-patch`` / unified-diff format.
        cwd:   Working directory for the subprocess.

    Raises:
        GitError: on check failure or apply failure.
    """
    # Write patch to a temporary file so git apply can read it
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".patch", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(patch)
        tmp_path = tmp.name

    try:
        # Dry-run check — raises GitError without touching the working tree
        check_result = subprocess.run(
            ["git", "apply", "--check", tmp_path],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if check_result.returncode != 0:
            raise GitError((check_result.stderr or "").strip())

        # Actual apply
        apply_result = subprocess.run(
            ["git", "apply", tmp_path],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if apply_result.returncode != 0:
            raise GitError((apply_result.stderr or "").strip())
    finally:
        os.unlink(tmp_path)


def is_ref(name: str, cwd: str | None = None) -> bool:
    """Return True if *name* resolves to a commit in the current repository."""
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}"],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode == 0


def is_ref_or_range(name: str, cwd: str | None = None) -> bool:
    """Return True if *name* is a valid commit ref or a ref1..ref2 revision range."""
    if ".." in name:
        parts = name.split("..", 1)
        if len(parts) == 2 and parts[0] and parts[1]:
            return is_ref(parts[0], cwd=cwd) and is_ref(parts[1], cwd=cwd)
        return False
    return is_ref(name, cwd=cwd)


def get_working_tree_file(path: str, cwd: str | None = None) -> str | None:
    """Return content of file at *path* in the working tree, or None if missing."""
    file_path = os.path.join(cwd, path) if cwd else path
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def passthrough(args: list[str]) -> int:
    """Run ``git <args>`` with inherited stdio and return its exit code."""
    return subprocess.run(["git", *args]).returncode


def current_branch(cwd: str | None = None) -> str:
    """Return the name of the currently checked-out branch."""
    return run_git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd)


def merge(branch: str, cwd: str | None = None) -> tuple[int, str, str]:
    """Run ``git merge <branch>`` and return ``(returncode, stdout, stderr)``.

    Output is captured (so git does not open an editor for the merge commit
    message) and returned so the caller can show it to the user.
    """
    result = subprocess.run(
        ["git", "merge", branch],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode, result.stdout or "", result.stderr or ""


def is_merge_in_progress(cwd: str | None = None) -> bool:
    """Return True if ``MERGE_HEAD`` exists, i.e. a merge stopped with conflicts."""
    result = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode == 0


def get_unmerged_files(cwd: str | None = None) -> list[str]:
    """Return the paths that are still unmerged in the index."""
    raw = run_git("diff", "--name-only", "--diff-filter=U", cwd=cwd)
    return [line for line in raw.splitlines() if line]

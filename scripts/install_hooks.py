"""Install repository hooks when running inside a Git worktree."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    worktree = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if worktree.returncode != 0 or worktree.stdout.strip() != "true":
        return 0
    hooks_path = subprocess.run(
        ["git", "config", "--get", "core.hooksPath"],
        cwd=root,
        stdout=subprocess.DEVNULL,
        check=False,
    )
    if hooks_path.returncode == 0:
        print("Skipping Lefthook because Git core.hooksPath is configured.", file=sys.stderr)
        return 0
    if hooks_path.returncode != 1:  # Git returns 1 for an unset key.
        return hooks_path.returncode
    return subprocess.run(["lefthook", "install"], cwd=root, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())

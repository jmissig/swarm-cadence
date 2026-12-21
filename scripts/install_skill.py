"""Install portable instructions without rewriting or discarding private context."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = "context.local.md"
MARKER = ".openclaw-skill-install.json"


def seed_context(raw):
    """Compatibility with make install-skill ACCOUNTS=..."""
    if raw is None:
        return None
    labels = list(dict.fromkeys(raw.split()))
    if labels == ["single-account"]:
        return b"Use the sole configured account only when its owner is clear.\n"
    if not labels or "single-account" in labels or not all(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", label) for label in labels
    ):
        raise ValueError("Specify account labels or single-account alone.")
    return ("Local labels (not a default or permission): "
            + ", ".join(f"`{label}`" for label in labels) + ".\n").encode()


def check_file(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Expected a regular file: {path}")


def install(source, dest):
    if dest.is_symlink() or dest.resolve() == source.resolve():
        raise ValueError("Refusing linked or in-place installation.")
    for folder in [source / "docs", dest / "docs"]:
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise ValueError(f"Expected a directory: {folder}")

    local = source / CONTEXT
    installed = dest / CONTEXT
    check_file(local)
    check_file(installed)
    context = seed_context(os.environ.get("ACCOUNTS"))
    if local.exists():
        if context is not None:
            raise ValueError(f"Use {CONTEXT} or ACCOUNTS, not both.")
        context = local.read_bytes()
        if not context.strip():
            raise ValueError(f"Empty {local}")
    if installed.exists() and context is not None and installed.read_bytes() != context:
        raise ValueError(f"Reconcile differing {CONTEXT} files before reinstalling.")

    # Read and validate the complete package before changing the destination.
    files = {}
    for name in ("docs/readonly-sqlite-exploration.md", "docs/updates.md", "SKILL.md"):
        check_file(source / name)
        files[name] = (source / name).read_bytes()
    if context is not None and not installed.exists():
        files[CONTEXT] = context

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    state = {
        "schema": "swarm-cadence.skill-install.v2",
        "skill": source.name,
        "sourceRepo": str(ROOT),
        "sourceCommit": git("rev-parse", "HEAD"),
        "sourceDirtyAtInstall": bool(git("status", "--porcelain")),
        "repoVersion": (ROOT / "VERSION").read_text().strip(),
    }
    if not state["repoVersion"]:
        raise ValueError("Empty VERSION")
    files[MARKER] = (json.dumps(state, indent=2, sort_keys=True) + "\n").encode()
    for name in files:
        check_file(dest / name)
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    (dest / "docs").mkdir(mode=0o700, exist_ok=True)
    for name, content in files.items():
        path = dest / name
        with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp.write(content)
        Path(temp.name).replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--dest", required=True, type=Path)
    args = parser.parse_args()
    try:
        install(args.source, args.dest)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None

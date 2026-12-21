#!/usr/bin/env python3
"""Install-time customization for the swarm-cadence agent skill."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ACCOUNT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")

ACCOUNT_MARKER = "<!-- account-context -->"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--dest", required=True, type=Path)
    parser.add_argument("--version-file", required=True, type=Path)
    parser.add_argument("--skill-name", required=True)
    parser.add_argument(
        "--accounts",
        required=True,
        help='Either exactly "single-account" or a whitespace-separated list of configured account labels.',
    )
    return parser.parse_args()


def normalize_accounts(raw: list[str]) -> tuple[str, list[str]]:
    if raw == ["single-account"]:
        return "single-account", []
    if "single-account" in raw:
        raise SystemExit('Use either "single-account" or account labels, not both.')

    seen: set[str] = set()
    accounts: list[str] = []
    for account in raw:
        if not ACCOUNT_RE.fullmatch(account):
            raise SystemExit(
                f"Invalid account label {account!r}. Use letters, numbers, _, ., or -, "
                "starting with a letter or number."
            )
        if account not in seen:
            seen.add(account)
            accounts.append(account)

    if not accounts:
        raise SystemExit('Missing account mode. Use "single-account" or account labels.')
    return "named-accounts", accounts


def bind_account_context(text: str, mode: str, accounts: list[str]) -> str:
    if text.count(ACCOUNT_MARKER) != 1:
        raise SystemExit("Expected exactly one account-context marker in SKILL.md")
    if mode == "single-account":
        context = ("Installed for a single configured account. Omit `--account` by default. "
                   "If configuration now has multiple accounts, resolve the intended label first.")
    else:
        labels = ", ".join(f"`{label}`" for label in accounts)
        context = (f"Installed for named accounts: {labels}. "
                   "Pass `--account LABEL` explicitly on every scoped command, even for a single label. "
                   "Never choose by list order.")
    return text.replace(ACCOUNT_MARKER, context)


def add_install_state(dest: Path, source_root: Path, skill_name: str, version: str, mode: str, accounts: list[str]) -> None:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source_root, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=source_root, text=True).strip())
    state = {
        "schema": "swarm-cadence.skill-install.v1",
        "skill": skill_name,
        "sourceRepo": str(source_root),
        "sourceCommit": commit,
        "sourceDirtyAtInstall": dirty,
        "repoVersion": version,
        "accountMode": mode,
        "accounts": accounts,
    }
    (dest / ".openclaw-skill-install.json").write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--validate-accounts":
        normalize_accounts(sys.argv[2].split())
        return 0

    args = parse_args()
    mode, accounts = normalize_accounts(args.accounts.split())

    version = args.version_file.read_text().strip()
    if not version:
        raise SystemExit(f"Empty version file: {args.version_file}")

    skill = args.dest / "SKILL.md"
    text = bind_account_context(skill.read_text(), mode, accounts)
    text = text.rstrip() + f"\n\n<!-- repo-version: {version} -->\n"
    skill.write_text(text)

    add_install_state(args.dest, args.source_root, args.skill_name, version, mode, accounts)
    return 0


if __name__ == "__main__":
    sys.exit(main())

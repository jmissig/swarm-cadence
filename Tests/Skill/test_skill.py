"""Offline package and CLI checks. Run via make test-skill."""
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "skills/swarm-cadence"


class SkillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / 'home'
        self.home.mkdir()
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.home),
                    "SWARM_CADENCE_APP_SUPPORT_DIR": str(self.home)}

        self.source = Path(tmp.name) / "source/swarm-cadence"
        shutil.copytree(SOURCE, self.source, ignore=shutil.ignore_patterns("context.local.md"))

    def install(self, target="openclaw", accounts=None, dry=False):
        return subprocess.run(
            ["make", *(["-n"] if dry else []), "install-skill",
             f"SKILL_DIR={self.source}", f"SKILL_TARGET={target}",
             *([] if accounts is None else [f"ACCOUNTS={accounts}"])],
            cwd=ROOT, env=self.env, capture_output=True, text=True)

    def test_install(self):
        for target, folder in [("openclaw", ".openclaw"), ("claude", ".claude"),
                               ("codex", ".codex")]:
            with self.subTest(target=target):
                dest = self.home / folder / "skills/swarm-cadence"
                preview = self.install(target, dry=True)
                self.assertIn(str(dest), preview.stdout)
                result = self.install(target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse((dest / "context.local.md").exists())
                state = json.loads((dest / ".openclaw-skill-install.json").read_text())
                self.assertNotIn("accounts", state)
                self.assertEqual(state["repoVersion"], (ROOT / "VERSION").read_text().strip())
                text = (dest / "SKILL.md").read_text()
                self.assertEqual(text, (SOURCE / "SKILL.md").read_text())
                self.assertIn("context.local.md", text)
                for link in re.findall(r'\]\((docs/[^)]+)\)', text):
                    path, _, anchor = link.partition("#")
                    content = (dest / path).read_text()
                    self.assertEqual(content, (SOURCE / path).read_text())
                    if anchor:
                        self.assertIn("## " + anchor.replace("-", " "), content.lower())

    def test_context_is_private_and_conflicts_block_updates(self):
        local = self.source / "context.local.md"
        dest = self.home / ".openclaw/skills/swarm-cadence"
        installed = dest / local.name
        local.write_text("Test speaker maps to blue.\n")
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(installed.read_bytes(), local.read_bytes())
        self.assertEqual(installed.stat().st_mode & 0o077, 0)
        self.assertEqual(self.install().returncode, 0)
        installed.write_text("Keep my edit.")
        (self.source / "SKILL.md").write_text("Next revision")
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual((dest / "SKILL.md").read_bytes(), (SOURCE / "SKILL.md").read_bytes())
        self.assertEqual(installed.read_text(), "Keep my edit.")
        local.rename(self.home / "saved-context")
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(installed.read_text(), "Keep my edit.")
        self.assertEqual((dest / "SKILL.md").read_text(), "Next revision")

    def test_legacy_options_only_seed_context(self):
        for accounts, folder, target, expected in [
            ("single-account", ".claude", "claude", "sole configured"),
            ("red blue red", ".codex", "codex", "`red`, `blue`"),
            ("blue", ".openclaw", "openclaw", "`blue`"),
        ]:
            result = self.install(target, accounts)
            self.assertEqual(result.returncode, 0, result.stderr)
            dest = self.home / folder / "skills/swarm-cadence"
            self.assertIn(expected, (dest / "context.local.md").read_text())
            self.assertEqual((dest / "SKILL.md").read_bytes(), (SOURCE / "SKILL.md").read_bytes())

    def test_linked_context_is_not_followed(self):
        dest = self.home / ".openclaw/skills/swarm-cadence"
        dest.mkdir(parents=True)
        (dest / "context.local.md").symlink_to(self.home / "missing")
        self.assertNotEqual(self.install().returncode, 0)
        self.assertFalse((dest / "SKILL.md").exists())

    def test_invalid_inputs_do_not_install(self):
        for args in [("unsupported", "blue"), ("openclaw", "single-account red"),
                     ("codex", "../bad"), ("claude", "")]:
            self.assertNotEqual(self.install(*args).returncode, 0)
        self.assertFalse(list(self.home.rglob("SKILL.md")))

    def test_history_and_note(self):
        def cli(*args):
            return json.loads(subprocess.check_output(
                [str(BINARY), *args, "--format", "json"], env=self.env, cwd=self.home))

        config = self.home / "config.json"
        config.write_text('{"accounts":{"blue":{}}}')
        fixture = ROOT / "Tests/Fixtures/FoursquareExport"
        # The export reader recognizes checkinsN.json, not the dated fixture name.
        shutil.copyfile(fixture / "2026-04-29-checkins1.json", self.home / "checkins1.json")
        imported = cli("db", "import-files", "--account", "blue", "--path", str(self.home))
        self.assertEqual(imported["checkins_inserted"], 2)
        stats = cli("db", "stats")
        self.assertEqual(stats["account"], "blue")
        self.assertEqual(stats["sync"]["history_coverage"], "unknown")
        db = Path(stats["db_path"])
        self.assertIn(self.home.resolve(), db.resolve().parents)
        guide = (SOURCE / "docs/readonly-sqlite-exploration.md").read_text()
        sql = guide.split("## Find a venue by name")[1].split("```sql")[1].split("```")[0]
        conn = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
        try:
            conn.execute("PRAGMA query_only = ON")
            def lookup(account, fragment):
                return conn.execute(sql, {"account": account, "fragment": fragment}).fetchall()
            self.assertEqual(lookup("red", "Cafe"), [])
            self.assertEqual(lookup("blue", "' OR 1=1 --"), [])
            row, = lookup("blue", "eXPoRt CaFe")
            venue = row[0]
            self.assertEqual(venue, "synthetic-export-venue")
        finally:
            conn.close()
        config.write_text('{"accounts":{"red":{},"blue":{}}}')
        scope = ["--account", "blue"]
        visits = cli("query", "visits", *scope, "--venue-id", venue)
        self.assertEqual(visits["total_matching_visits"], 1)
        cadence = cli("query", "cadence", *scope, "--venue-id", venue)
        self.assertEqual(cadence["source_coverage"]["sync"], stats["sync"])
        self.assertGreater(cadence["venues"][0]["days_since_last_visit"], 0)
        target = [*scope, "--target-kind", "venue", "--target-id", venue]
        body = "Old branch, not the new one."
        saved = cli("annotations", "add", *target, "--body", body, "--source", "human")
        note, = cli("annotations", "list", *target)["annotations"]
        self.assertEqual(note, saved["annotation"])
        self.assertEqual((note["account"], note["target_id"], note["body"]), ("blue", venue, body))


if __name__ == "__main__":
    BINARY = Path(sys.argv.pop(1)).resolve()
    unittest.main()

#!/usr/bin/env python3
"""Focused AGY configuration and OMP/AGY installer regression checks."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("agy_hooks", ROOT / "scripts/agy-hooks.py")
hooks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hooks)


class AgyHooksTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="choirboy agy ")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path = self.root / ".gemini/config/hooks.json"

    def configure(self, mode, start="start --format agy", stop="stop"):
        return hooks.configure(self.path, mode, start, stop)

    def test_foreign_hooks_idempotency_updates_and_uninstall(self):
        foreign = {"foreign": {"SessionStart": [{"command": "keep-me"}]}}
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(foreign), encoding="utf-8-sig")
        self.assertEqual(self.configure("status"), "absent")
        self.assertEqual(self.configure("install"), "changed")
        before = self.path.stat().st_mtime_ns
        self.assertEqual(self.configure("install"), "unchanged")
        self.assertEqual(self.path.stat().st_mtime_ns, before)
        self.assertEqual(self.configure("status"), "current")
        self.assertEqual(self.configure("status", "new checkout"), "stale")
        self.configure("install", "new checkout")
        self.assertEqual(json.loads(self.path.read_text())[hooks.NAME]["SessionStart"][0]["command"], "new checkout")
        self.assertEqual(self.configure("uninstall"), "changed")
        self.assertEqual(json.loads(self.path.read_text()), foreign)
        self.assertEqual(self.configure("uninstall"), "unchanged")

    def test_invalid_configuration_is_preserved(self):
        self.path.parent.mkdir(parents=True)
        for text in ["{broken", "[]", '"text"', "null"]:
            self.path.write_text(text)
            with self.assertRaises(ValueError):
                self.configure("install")
            self.assertEqual(self.path.read_text(), text)

    def test_missing_uninstall_does_not_create_files(self):
        self.assertEqual(self.configure("uninstall"), "unchanged")
        self.assertFalse(self.path.exists())

    def test_compact_map_uses_checkout_topics_without_preparing_artifacts(self):
        (self.root / "research").mkdir()
        for name in ("01-orchard", "02-market", "03-unrelated"):
            (self.root / "research" / (name + ".md")).write_text("research body")
        lore = self.root / "lore.md"
        lore.write_text("### Café\nPrivate decision. (`research/01`–`02`)\n", encoding="utf-8")
        output = subprocess.check_output([
            sys.executable, str(ROOT / "scripts/artifact-generator.py"), "compact-context",
            "--source-root", str(self.root), "--root", str(self.root / "artifacts"),
        ], encoding="utf-8")
        self.assertIn("Café: 01-orchard, 02-market", output)
        self.assertIn(str(self.root.resolve()), output)
        for excluded in ("Private decision", "research body", "03-unrelated", "<choirboy-context>"):
            self.assertNotIn(excluded, output)
        self.assertFalse((self.root / "artifacts").exists())

    @unittest.skipIf(os.name == "nt", "Native Windows adapters are covered by test-powershell.ps1")
    def test_compact_install_delivery_switch_and_uninstall(self):
        # Exercise the actual registered command, including shell quoting.
        checkout = self.root / "team's checkout"
        for name in ("install.sh", "scripts/artifact-generator.py", "scripts/agy-hooks.py",
                     ".claude-plugin/plugin.json", "hooks/session-start.sh", "skills/load-context/SKILL.md",
                     "prompt.md", "user.md", "security-posture.md", "context/research-index.md"):
            (checkout / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, checkout / name)
        (checkout / "research").mkdir()
        lore = checkout / "lore.md"
        lore.write_text("### Orchard\nDecision details\n")
        agent = self.root / ".omp/agent/AGENTS.md"
        agent.parent.mkdir(parents=True)
        agent.write_text("User rules\n")
        link = agent.parent / "skills/load-context"
        (self.root / ".gemini/antigravity-cli").mkdir(parents=True)
        env = dict(os.environ, HOME=str(self.root), CHOIRBOY_ARTIFACTS_DIR=str(self.root / "artifacts"),
                   CHOIRBOY_BUNDLE_DIR=str(self.root / "no-bundle"))

        def install(*args):
            return subprocess.check_output(["bash", str(checkout / "install.sh"), "--target",
                                            "omp,agy", *args], env=env, text=True)

        def delivered():
            entry = json.loads(self.path.read_text())[hooks.NAME]
            output = subprocess.check_output(entry["SessionStart"][0]["command"], shell=True,
                                             env=env, input="{}", text=True)
            return json.loads(output)["injectSteps"][0]["systemMessage"]["systemMessage"]

        compact = ("--context-profile", "compact")
        install()
        self.assertTrue(link.is_symlink())
        self.assertIn("<choirboy-context>", delivered())
        install(*compact)
        context = delivered()
        self.assertIn("Orchard", context)
        self.assertIn("context/research-index.md", context)
        for excluded in ("Decision details", "session-context", "<choirboy-context>", "choirboy-delivery"):
            self.assertNotIn(excluded, context)
        self.assertFalse(link.is_symlink())
        before = agent.read_text()
        self.assertIn(context, before)
        self.assertTrue(before.startswith("User rules\n"))
        install(*compact)
        self.assertEqual(agent.read_text(), before)
        listing = install("--list")
        for target in ("omp", "agy"):
            self.assertRegex(listing, rf"(?m)^{target}\s+installed\b")

        lore.write_text("### Vineyard\nNew details\n")
        self.assertIn("Vineyard", delivered())
        self.assertRegex(install("--list"), r"(?m)^omp\s+stale\b")
        install(*compact)
        self.assertIn(delivered(), agent.read_text())
        install("--context-profile", "full")
        self.assertTrue(link.is_symlink())
        self.assertIn("session-context", agent.read_text())
        self.assertIn("<choirboy-context>", delivered())
        install(*compact)
        link.mkdir()
        (link / "mine").write_text("keep")
        install(*compact)
        install("--uninstall")
        self.assertEqual((link / "mine").read_text(), "keep")
        self.assertEqual(agent.read_text().strip(), "User rules")
        self.assertNotIn(hooks.NAME, json.loads(self.path.read_text()))

    @unittest.skipIf(os.name == "nt", "Native Windows adapters are covered by test-powershell.ps1")
    def test_invalid_profiles_do_not_install_any_targets(self):
        env = dict(os.environ, HOME=str(self.root), CHOIRBOY_ARTIFACTS_DIR=str(self.root / "artifacts"))
        for args in (["--context-profile", "compact"], ["--target", "agy", "--context-profile", "bad"],
                     ["--target", "omp,gemini", "--context-profile", "compact"]):
            result = subprocess.run(["bash", str(ROOT / "install.sh"), *args], env=env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(list(self.root.iterdir()), [])

    @unittest.skipIf(os.name == "nt", "Native Windows adapters are covered by test-powershell.ps1")
    def test_bash_installer_and_adapter(self):
        # Model an installed CLI without depending on agy being in the host PATH.
        (self.root / ".gemini/antigravity-cli").mkdir(parents=True)
        env = os.environ.copy()
        env.update(HOME=str(self.root), CHOIRBOY_ARTIFACTS_DIR=str(self.root / "artifacts"), CHOIRBOY_BUNDLE_DIR=str(self.root / "no-bundle"))
        def install(*arguments):
            return subprocess.run(["bash", str(ROOT / "install.sh"), "--target", "agy", *arguments], env=env, check=True, capture_output=True, text=True)
        install()
        entry = json.loads(self.path.read_text())[hooks.NAME]
        self.assertEqual(len(entry["SessionStart"]), 1)
        self.assertEqual(len(entry["Stop"]), 1)
        install()
        self.assertEqual(json.loads(self.path.read_text())[hooks.NAME], entry)
        self.assertIn("agy      installed", install("--list").stdout)
        output = subprocess.run(entry["SessionStart"][0]["command"], shell=True, input='{"conversationId":"probe"}', env=env, check=True, capture_output=True, text=True)
        response = json.loads(output.stdout)
        context = response["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("<choirboy-context>", context)
        self.assertIn("<choirboy-delivery ", context)
        self.assertIn("context_sha256=", context)
        self.assertNotIn("hookSpecificOutput", response)
        stop = subprocess.run(entry["Stop"][0]["command"], shell=True, input='{"terminationReason":"NO_TOOL_CALL"}', env=env, check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(stop.stdout), {})
        install("--uninstall")
        self.assertNotIn(hooks.NAME, json.loads(self.path.read_text()))


if __name__ == "__main__":
    unittest.main()

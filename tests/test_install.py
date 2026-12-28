"""Run with python3 tests/test_install.py. All writes go to a temporary checkout and home."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell.exe")
TARGETS = {
    "codex": ".codex/AGENTS.md",
    "antigravity": ".gemini/GEMINI.md",
    "claude": ".claude/CLAUDE.md",
    "opencode": ".config/opencode/AGENTS.md",
    "workbuddy": ".workbuddy/rules/AGENTS.md",
}


class InstallerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "test home"
        self.home.mkdir()
        self.repo = Path(temp.name) / "test repo"
        shutil.copytree(ROOT / "agents", self.repo / "agents", ignore=shutil.ignore_patterns("generated"))
        for script in ("install.sh", "install.ps1"):
            shutil.copy(ROOT / script, self.repo)
        self.env = dict(os.environ, HOME=str(self.home))
        self.env.pop("XDG_CONFIG_HOME", None)

    def check_install(self, windows):
        def run(*command):
            if windows:
                args = [POWERSHELL, "-NoProfile", "-File", self.repo / "install.ps1",
                        *command, "-HomeDirectory", self.home]
            else:
                args = ["bash", self.repo / "install.sh", *command, "--agents-only"]
            return subprocess.check_output(args, env=self.env, text=True)

        opencode = self.home / TARGETS["opencode"]
        workbuddy = self.home / TARGETS["workbuddy"]
        opencode.parent.mkdir(parents=True)
        opencode.write_text("existing rules")
        shell = self.home / ".bashrc"
        shell.write_text("untouched")
        run("status")
        self.assertFalse(workbuddy.exists())
        run()
        self.assertEqual(run("status").count("[OK]"), len(TARGETS))
        run("link")
        self.assertEqual(run("status").count("[OK]"), len(TARGETS))
        self.assertEqual([p.read_text() for p in opencode.parent.glob("AGENTS.md.bak-*")], ["existing rules"])
        self.assertEqual(shell.read_text(), "untouched")
        self.assertFalse((self.home / ".ssh").exists())
        shared = self.repo / "agents/AGENTS.md"
        for name, target in TARGETS.items():
            path = self.home / target
            self.assertEqual(path.is_symlink(), not windows)
            text = path.read_text(encoding="utf-8")
            specific = (self.repo / f"agents/{name}.md").read_text(encoding="utf-8")
            self.assertTrue(text.endswith(shared.read_text(encoding="utf-8") + "\n" + specific))
            self.assertEqual(text.startswith("---\nalwaysApply: true\n---\n"), name == "workbuddy")

        with shared.open("a", encoding="utf-8") as source:
            source.write("\nUpdated rules ✓\n")
        run("link")
        self.assertIn("Updated rules ✓", workbuddy.read_text(encoding="utf-8"))
        self.assertFalse(list(workbuddy.parent.glob("*.bak-*")))
        workbuddy.unlink()
        workbuddy.write_text("personal rules")
        run("unlink")
        self.assertEqual(workbuddy.read_text(), "personal rules")
        self.assertFalse(os.path.lexists(opencode))

        self.env["XDG_CONFIG_HOME"] = str(self.home / "custom config")
        other = self.home / ".workbuddy-ai/rules/AGENTS.md"
        other.parent.mkdir(parents=True)
        run("link")
        self.assertTrue((self.home / "custom config/opencode/AGENTS.md").is_file())
        self.assertFalse(os.path.lexists(opencode))
        self.assertEqual(other.read_bytes(), workbuddy.read_bytes())
        run("unlink")
        self.assertFalse(os.path.lexists(other))

    @unittest.skipIf(os.name == "nt", "Unix symlinks")
    def test_bash_without_arguments(self):
        shutil.copytree(ROOT / "shell", self.repo / "shell")
        subprocess.check_output([self.repo / "install.sh"], env=self.env)
        self.assertTrue((self.home / ".all_sh_aliases").is_file())
        for target in TARGETS.values():
            self.assertTrue((self.home / target).is_file())

    @unittest.skipIf(os.name == "nt", "Unix symlinks")
    def test_bash(self):
        self.check_install(windows=False)

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_powershell(self):
        self.check_install(windows=True)


if __name__ == "__main__":
    unittest.main()

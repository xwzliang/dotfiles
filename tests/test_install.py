"""Run with python3 tests/test_install.py. All writes go to a temporary checkout and home."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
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
        shutil.copytree(ROOT / "git", self.repo / "git", ignore=shutil.ignore_patterns("generated"))
        for script in ("install.sh", "install.cmd"):
            shutil.copy(ROOT / script, self.repo)
        self.env = dict(os.environ, HOME=str(self.home))
        self.env.pop("XDG_CONFIG_HOME", None)

    def check_install(self, windows):
        def run(*command):
            if windows:
                args = [self.repo / "install.cmd", *command, "-HomeDirectory", self.home, "-AgentsOnly"]
                if "status" not in command:
                    args.append("-NoElevate")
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
    def test_bash_git_only(self):
        gitconfig = self.home / ".gitconfig"
        gitconfig.write_text("[user]\n\tname = Old User\n")
        subprocess.check_output(["bash", self.repo / "install.sh", "status", "--git-only"], env=self.env)
        subprocess.check_output(["bash", self.repo / "install.sh", "--git-only"], env=self.env)
        self.assertTrue(gitconfig.is_symlink())
        self.assertEqual(gitconfig.resolve(), (self.repo / "git/gitconfig").resolve())
        self.assertEqual([p.read_text() for p in self.home.glob(".gitconfig.bak-*")], ["[user]\n\tname = Old User\n"])
        status = subprocess.check_output(["bash", self.repo / "install.sh", "status", "--git-only"], env=self.env, text=True)
        self.assertEqual(status.count("[OK]"), 1)
        self.assertFalse((self.home / TARGETS["codex"]).exists())
        subprocess.check_output(["bash", self.repo / "install.sh", "unlink", "--git-only"], env=self.env)
        self.assertFalse(os.path.lexists(gitconfig))

    @unittest.skipIf(os.name == "nt", "Unix symlinks")
    def test_bash_without_arguments(self):
        shutil.copytree(ROOT / "shell", self.repo / "shell")
        subprocess.check_output([self.repo / "install.sh"], env=self.env)
        self.assertTrue((self.home / ".all_sh_aliases").is_file())
        self.assertTrue((self.home / ".gitconfig").is_symlink())
        for target in TARGETS.values():
            self.assertTrue((self.home / target).is_file())

    @unittest.skipIf(os.name == "nt", "Unix symlinks")
    def test_bash(self):
        self.check_install(windows=False)

    @unittest.skipUnless(os.name == "nt", "Windows batch installer")
    def test_windows(self):
        self.check_install(windows=True)

    @unittest.skipUnless(os.name == "nt", "Windows batch installer")
    def test_windows_git_only(self):
        gitconfig = self.home / ".gitconfig"
        gitconfig.write_text("[user]\n\tname = Old User\n")
        subprocess.check_output([self.repo / "install.cmd", "-GitOnly", "-NoElevate",
                                 "-HomeDirectory", self.home], env=self.env)
        self.assertFalse(gitconfig.is_symlink())
        self.assertEqual(gitconfig.read_text(encoding="utf-8"),
                         (self.repo / "git/gitconfig").read_text(encoding="utf-8").replace("\r\n", "\n"))
        self.assertEqual([p.read_text() for p in self.home.glob(".gitconfig.bak-*")], ["[user]\n\tname = Old User\n"])
        status = subprocess.check_output([self.repo / "install.cmd", "status", "-GitOnly",
                                          "-HomeDirectory", self.home], env=self.env, text=True)
        self.assertEqual(status.count("[OK]"), 1)
        self.assertFalse((self.home / TARGETS["codex"]).exists())
        subprocess.check_output([self.repo / "install.cmd", "unlink", "-GitOnly", "-NoElevate",
                                 "-HomeDirectory", self.home], env=self.env)
        self.assertFalse(os.path.lexists(gitconfig))

    @unittest.skipUnless(os.name == "nt", "Windows batch installer")
    def test_windows_prompt(self):
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            self.skipTest("Already elevated")

        # Intercept only UAC in the temporary checkout. Run the actual child
        # command in the current session, without administrator privileges.
        installer = self.repo / "install.cmd"
        mock = r"""
function Start-Process($FilePath, $Verb, $ArgumentList, [switch]$Wait, [switch]$PassThru) {
    if ($Verb -ne 'RunAs' -or !$Wait -or !$PassThru) { throw 'Unexpected launch' }
    if ($ArgumentList -notmatch ' -NoElevate ') { throw 'Recursive elevation' }
    Write-Host 'Requested elevation'
    $env:XDG_CONFIG_HOME = $null
    Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath -ArgumentList $ArgumentList -NoNewWindow -Wait -PassThru
}
"""
        source = installer.read_text()
        self.assertIn("\n# PowerShell\n", source)
        installer.write_text(source.replace("\n# PowerShell\n", "\n# PowerShell\n" + mock))
        config = self.home / "custom config"
        self.env["XDG_CONFIG_HOME"] = str(config)
        target = config / "opencode/AGENTS.md"
        for command, prompts in [([], 1), (["status"], 0), (["help"], 0), (["unlink"], 1)]:
            output = subprocess.check_output(
                [installer, *command, "-HomeDirectory", self.home.name],
                cwd=self.home.parent, env=self.env, text=True,
            )
            self.assertEqual(output.count("Requested elevation"), prompts)
            self.assertEqual(target.is_file(), command != ["unlink"])

        # A failed child must also fail the original command.
        self.env.pop("XDG_CONFIG_HOME")
        (self.home / TARGETS["codex"]).mkdir()
        failed = subprocess.run(
            [installer, "-HomeDirectory", self.home], env=self.env, capture_output=True, text=True,
        )
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Refusing to overwrite", failed.stderr)
        self.assertIn("Elevated installer failed", failed.stderr)


if __name__ == "__main__":
    unittest.main()

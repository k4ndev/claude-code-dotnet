from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_regressions import ROOT, find_bash

AGENT_DIR = ".agents/skills"
# Sourced through BASH_ENV: a shell function shadows `ln` regardless of PATH order (Git Bash prepends
# /usr/bin), and fails for one skill so an execution-time error follows a successful preflight.
FAILING_LN = """ln() {
  local arg
  for arg in "$@"; do
    case "$arg" in */dotnet-code-review) echo "simulated ln failure" >&2; return 1;; esac
  done
  command ln "$@"
}
"""


class LinkPreflightTests(unittest.TestCase):
    """Runs scripts/link-skills.sh against temporary copies only; HOME and real agent folders are never touched."""

    def setUp(self) -> None:
        self.bash = find_bash()
        if not self.bash:
            self.skipTest("Bash is unavailable")
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-link-preflight-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repo = self.base / "repo"
        shutil.copytree(ROOT / "scripts", self.repo / "scripts")
        shutil.copytree(ROOT / "skills", self.repo / "skills")
        self.project = self.base / "project"
        self.destination = self.project / ".agents" / "skills"

    def link(self, *args: str, bash_env: Path | None = None) -> subprocess.CompletedProcess[str]:
        environment = dict(os.environ)
        environment.pop("BASH_ENV", None)
        if bash_env is not None:
            environment["BASH_ENV"] = bash_env.as_posix()
        return subprocess.run(
            [self.bash, str(self.repo / "scripts" / "link-skills.sh"), str(self.project), AGENT_DIR, *args],
            text=True, capture_output=True, check=False, env=environment, timeout=120,
        )

    def installed(self) -> list[str]:
        return sorted(path.name for path in self.destination.iterdir()) if self.destination.exists() else []

    def symlinks_supported(self) -> bool:
        probe = self.base / "symlink-probe"
        completed = subprocess.run(
            [self.bash, "-c", 'mkdir -p "$1/src" && ln -s "$1/src" "$1/link" && [[ -L "$1/link" ]]', "_", probe.as_posix()],
            text=True, capture_output=True, check=False,
        )
        shutil.rmtree(probe, ignore_errors=True)
        return completed.returncode == 0

    def test_unknown_name_after_valid_name_installs_nothing(self) -> None:
        result = self.link("efcore-patterns,not-a-real-skill,dotnet-code-review")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("Unknown skill: not-a-real-skill", result.stderr)
        self.assertIn("nothing was installed", result.stderr)
        self.assertEqual([], self.installed())
        self.assertFalse(self.project.exists(), "preflight failure must not create the destination")

    def test_existing_regular_file_or_directory_is_a_conflict_and_never_replaced(self) -> None:
        self.destination.mkdir(parents=True)
        (self.destination / "efcore-patterns").write_text("user file", encoding="utf-8")
        user_dir = self.destination / "dotnet-code-review"
        user_dir.mkdir()
        (user_dir / "notes.md").write_text("user notes", encoding="utf-8")
        for args in (("efcore-patterns,dotnet-code-review",), ("efcore-patterns,dotnet-code-review", "--force")):
            with self.subTest(args=args):
                result = self.link(*args)
                self.assertEqual(1, result.returncode, result.stdout + result.stderr)
                self.assertIn("Conflict:", result.stderr)
                self.assertEqual("user file", (self.destination / "efcore-patterns").read_text(encoding="utf-8"))
                self.assertEqual(["notes.md"], sorted(path.name for path in user_dir.iterdir()))
                self.assertEqual(["dotnet-code-review", "efcore-patterns"], self.installed())

    def test_conflict_blocks_every_other_selected_skill(self) -> None:
        self.destination.mkdir(parents=True)
        (self.destination / "security-audit").write_text("user file", encoding="utf-8")
        result = self.link("all")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertEqual(["security-audit"], self.installed())

    def test_repeated_installation_is_idempotent(self) -> None:
        first = self.link("efcore-patterns,dotnet-code-review")
        self.assertEqual(0, first.returncode, first.stdout + first.stderr)
        second = self.link("efcore-patterns,dotnet-code-review,efcore-patterns")
        self.assertEqual(0, second.returncode, second.stdout + second.stderr)
        self.assertIn("Already installed efcore-patterns", second.stdout)
        self.assertEqual(["dotnet-code-review", "efcore-patterns"], self.installed())
        self.assertTrue((self.destination / "efcore-patterns" / "SKILL.md").is_file())

    def test_link_to_another_source_requires_force(self) -> None:
        if not self.symlinks_supported():
            self.skipTest("Bash cannot create symbolic links here (for example Git Bash without symlink privileges)")
        other = self.base / "other-source" / "efcore-patterns"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_text("other source", encoding="utf-8")
        self.destination.mkdir(parents=True)
        subprocess.run([self.bash, "-c", 'ln -s "$1" "$2"', "_", other.as_posix(), (self.destination / "efcore-patterns").as_posix()], check=True)
        refused = self.link("efcore-patterns")
        self.assertEqual(1, refused.returncode, refused.stdout + refused.stderr)
        self.assertIn("--force", refused.stderr)
        self.assertEqual("other source", (self.destination / "efcore-patterns" / "SKILL.md").read_text(encoding="utf-8"))
        forced = self.link("efcore-patterns", "--force")
        self.assertEqual(0, forced.returncode, forced.stdout + forced.stderr)
        self.assertIn("Replaced link efcore-patterns", forced.stdout)
        self.assertTrue((self.destination / "efcore-patterns").is_symlink())
        self.assertEqual(
            (self.repo / "skills" / "efcore-patterns" / "SKILL.md").read_text(encoding="utf-8"),
            (self.destination / "efcore-patterns" / "SKILL.md").read_text(encoding="utf-8"),
        )
        self.assertTrue((other / "SKILL.md").is_file(), "the previous link target must not be deleted")

    def test_execution_failure_is_reported_separately_and_rolls_back_this_run(self) -> None:
        self.destination.mkdir(parents=True)
        keep = self.destination / "unrelated-user-folder"
        keep.mkdir()
        failing_ln = self.base / "failing-ln.sh"
        failing_ln.write_text(FAILING_LN, encoding="utf-8", newline="\n")
        result = self.link("efcore-patterns,dotnet-code-review", bash_env=failing_ln)
        self.assertEqual(3, result.returncode, result.stdout + result.stderr)
        self.assertIn("Installation failed while linking dotnet-code-review", result.stderr)
        self.assertIn("removed 1 skill(s) installed by this run", result.stderr)
        self.assertEqual(["unrelated-user-folder"], self.installed())

    def test_unknown_option_is_a_usage_error(self) -> None:
        result = self.link("efcore-patterns", "--bogus")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertFalse(self.project.exists())


if __name__ == "__main__":
    unittest.main()

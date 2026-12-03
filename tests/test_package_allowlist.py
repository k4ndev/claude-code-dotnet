from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_release

# Synthetic stand-ins only: no real secret material is created.
NOT_RELEASED = (
    "RELEASE-LOCAL-REPORT.md",
    "notes/private.txt",
    "config/server.pem",
    "config/signing.pfx",
    "keys/id_rsa",
    "keys/id_ed25519.pub",
    "tools/local.settings.json",
    ".vscode/settings.json",
    ".vs/solution.suo",
    "skills/sample/secrets.key",
    "previous-release.zip",
    "docs/archive.7z",
    "evals/reports/model/run.json",
    "debug.log",
)


def git_files(root: Path) -> list[str] | None:
    git = shutil.which("git")
    if not git:
        return None
    completed = subprocess.run([git, "-C", str(root), "ls-files", "-z"], capture_output=True, check=False)
    if completed.returncode != 0:
        return None
    return sorted(name for name in completed.stdout.decode("utf-8").split("\0") if name)


class PackageAllowlistTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-allowlist-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        tracked = git_files(ROOT)
        if tracked is None:
            self.skipTest("git is unavailable; the real repository file list cannot be determined")
        self.tracked = tracked
        self.root = self.base / "claude-code-dotnet"
        for relative in tracked:
            source = ROOT / relative
            if source.is_file():
                target = self.root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        self.destination = self.base / "out" / "release.zip"

    def run_packager(self, *args: str) -> subprocess.CompletedProcess[str]:
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        return subprocess.run(
            [sys.executable, str(self.root / "tools" / "package_release.py"), *args, str(self.destination)],
            cwd=self.base, env=environment, capture_output=True, text=True, timeout=180,
        )

    def names(self) -> list[str]:
        with zipfile.ZipFile(self.destination) as archive:
            return [name.removeprefix(f"{self.root.name}/") for name in archive.namelist()]

    def test_only_allowlisted_release_files_are_packaged(self) -> None:
        for relative in NOT_RELEASED:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic placeholder, not a real secret\n", encoding="utf-8")
        completed = self.run_packager()
        self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
        names = self.names()
        for relative in NOT_RELEASED:
            with self.subTest(relative=relative):
                self.assertNotIn(relative, names)
        self.assertEqual(self.tracked, sorted(names), "every tracked deliverable is released, nothing else")

    def test_allowlist_covers_every_tracked_file_of_this_repository(self) -> None:
        unlisted = [relative for relative in self.tracked if not package_release.is_allowed(Path(relative))]
        self.assertEqual([], unlisted)

    def test_failed_validation_produces_no_archive(self) -> None:
        skill = self.root / "skills" / "efcore-patterns" / "SKILL.md"
        skill.write_text("no frontmatter\n", encoding="utf-8")
        completed = self.run_packager()
        self.assertEqual(1, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("validation failed", completed.stderr)
        self.assertFalse(self.destination.exists())
        self.assertFalse(self.destination.parent.exists() and any(self.destination.parent.iterdir()))

    def test_failed_validation_with_force_keeps_previous_archive(self) -> None:
        self.destination.parent.mkdir(parents=True)
        self.destination.write_bytes(b"previous release")
        (self.root / "evals" / "routes.json").write_text("{not json", encoding="utf-8")
        completed = self.run_packager("--force")
        self.assertEqual(1, completed.returncode, completed.stdout + completed.stderr)
        self.assertEqual(b"previous release", self.destination.read_bytes())
        self.assertEqual([self.destination.name], [path.name for path in self.destination.parent.iterdir()])

    def _symlink_or_skip(self, link: Path, target: Path, *, directory: bool) -> None:
        try:
            os.symlink(target, link, target_is_directory=directory)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"symbolic links cannot be created here: {error}")

    def test_symlinked_file_is_refused(self) -> None:
        outside = self.base / "outside-secret.md"
        outside.write_text("outside the repository\n", encoding="utf-8")
        self._symlink_or_skip(self.root / "docs" / "linked.md", outside, directory=False)
        completed = self.run_packager()
        self.assertEqual(1, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("symbolic link", completed.stderr)
        self.assertFalse(self.destination.exists())

    def test_symlinked_directory_is_refused(self) -> None:
        outside = self.base / "outside-dir"
        outside.mkdir()
        (outside / "SKILL.md").write_text("outside the repository\n", encoding="utf-8")
        self._symlink_or_skip(self.root / "skills" / "linked-skill", outside, directory=True)
        completed = self.run_packager()
        self.assertEqual(1, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("symbolic link", completed.stderr)
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()

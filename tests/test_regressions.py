from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_bash() -> str | None:
    """Return a usable Bash, skipping the Windows WSL launcher that may have no distribution."""
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "")):
            for relative in (("Git", "bin", "bash.exe"), ("Programs", "Git", "bin", "bash.exe")):
                candidate = Path(base, *relative)
                if base and candidate.is_file():
                    return str(candidate)
    found = shutil.which("bash")
    if found and os.name == "nt" and Path(found).parent.name.lower() == "system32":
        return None
    return found


class RegressionTests(unittest.TestCase):
    def test_review_reference_filename_mapping_is_documented(self) -> None:
        skill = (ROOT / "skills" / "dotnet-code-review" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("guidline.en.md", skill)
        self.assertIn("SKILLS 1.md", skill)
        skills = list((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(21, len(skills))

    def test_setup_invokes_linker_through_bash(self) -> None:
        script = (ROOT / "scripts" / "setup-project.sh").read_text(encoding="utf-8")
        self.assertIn('bash "$ROOT/scripts/link-skills.sh"', script)

    def _run_linker(self, selection: str) -> tuple[subprocess.CompletedProcess[str], Path]:
        bash = find_bash()
        if not bash:
            self.skipTest("Bash is unavailable")
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-link-regression-")
        self.addCleanup(temporary.cleanup)
        repo = Path(temporary.name) / "repo"
        shutil.copytree(ROOT / "scripts", repo / "scripts")
        shutil.copytree(ROOT / "skills", repo / "skills")
        # A non-skill directory sorting last used to make `all` return a failing status.
        non_skill = repo / "skills" / "zz-not-a-skill"
        non_skill.mkdir()
        (non_skill / "README.md").write_text("not an installable skill", encoding="utf-8")
        project = Path(temporary.name) / "project"
        result = subprocess.run(
            [bash, str(repo / "scripts" / "link-skills.sh"), str(project), ".agents/skills", selection],
            text=True, capture_output=True, check=False,
        )
        return result, project / ".agents" / "skills"

    def _run_setup(self, *args: str, root: Path = ROOT) -> tuple[subprocess.CompletedProcess[str], Path]:
        bash = find_bash()
        if not bash:
            self.skipTest("Bash is unavailable")
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-setup-regression-")
        self.addCleanup(temporary.cleanup)
        cwd = Path(temporary.name) / "cwd"
        cwd.mkdir()
        result = subprocess.run(
            [bash, str(root / "scripts" / "setup-project.sh"), *args],
            cwd=cwd, text=True, capture_output=True, check=False,
        )
        return result, cwd

    def test_setup_help_prints_usage_without_side_effects(self) -> None:
        # Regression: `--help` became the project path (`mkdir -p --help`), and `--help --x` failed with exit 2.
        for args in (["--help"], ["-h"], ["--help", "--not-a-real-option"], ["project", "--agent", "codex", "--help"]):
            with self.subTest(args=args):
                result, cwd = self._run_setup(*args)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn("Usage: setup-project.sh <project>", result.stdout)
                self.assertIn("--skills", result.stdout)
                self.assertEqual("", result.stderr)
                self.assertEqual([], list(cwd.iterdir()))

    def test_setup_without_arguments_fails_with_usage(self) -> None:
        result, cwd = self._run_setup()
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("Usage: setup-project.sh <project>", result.stderr)
        self.assertEqual([], list(cwd.iterdir()))

    def test_setup_rejects_option_as_project_path(self) -> None:
        for args in (["--bogus"], ["--all"], ["--bogus", "project"], ["-x"]):
            with self.subTest(args=args):
                result, cwd = self._run_setup(*args)
                self.assertEqual(2, result.returncode, result.stdout + result.stderr)
                self.assertIn(f"Unknown option {args[0]}", result.stderr)
                self.assertEqual([], list(cwd.iterdir()))

    def test_setup_unknown_trailing_option_still_fails(self) -> None:
        result, cwd = self._run_setup("project", "--not-a-real-option")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("Unknown option --not-a-real-option", result.stderr)
        self.assertEqual([], list(cwd.iterdir()))

    def test_setup_installs_selected_skill_and_template(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-setup-repo-")
        self.addCleanup(temporary.cleanup)
        repo = Path(temporary.name) / "repo"
        for folder in ("scripts", "skills", "templates"):
            shutil.copytree(ROOT / folder, repo / folder)
        result, cwd = self._run_setup("project", "--agent", "claude", "--skills", "dotnet-code-review", root=repo)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("Setup complete", result.stdout)
        self.assertTrue((cwd / "project" / ".claude" / "skills" / "dotnet-code-review" / "SKILL.md").is_file())
        self.assertTrue((cwd / "project" / "CLAUDE.md").is_file())

    def test_link_all_succeeds_and_skips_non_skill_directories(self) -> None:
        # Regression: `local n="$1" s=".../$n"` expanded $n before assignment and failed under `set -u`.
        result, destination = self._run_linker("all")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        installed = sorted(path.name for path in destination.iterdir())
        self.assertEqual(21, len(installed), installed)
        self.assertNotIn("zz-not-a-skill", installed)
        self.assertTrue((destination / "dotnet-diagnostics" / "SKILL.md").is_file())
        self.assertTrue((destination / "resilience-idempotency" / "SKILL.md").is_file())

    def test_link_selection_tolerates_trailing_comma(self) -> None:
        result, destination = self._run_linker("efcore-patterns,dotnet-code-review,")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual(["dotnet-code-review", "efcore-patterns"], sorted(path.name for path in destination.iterdir()))

    def test_link_unknown_skill_fails_with_message(self) -> None:
        result, _ = self._run_linker("not-a-real-skill")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Unknown skill: not-a-real-skill", result.stderr)

    def test_routing_report_can_be_written_outside_repository(self) -> None:
        # Regression: printing the report path used Path.relative_to(ROOT) and crashed for CI artifact paths.
        with tempfile.TemporaryDirectory(prefix="ccdn-report-") as temporary:
            report = Path(temporary) / "artifacts" / "routing.md"
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "evals" / "run_routing_eval.py"), "--backend", "reference", "--report", str(report)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertTrue(report.is_file())
            self.assertIn("Backend: deterministic reference router", report.read_text(encoding="utf-8"))

    def test_unavailable_model_backend_reports_not_executed(self) -> None:
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "evals" / "run_routing_eval.py"), "--backend", "anthropic"],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(2, result.returncode)
        self.assertIn("not executed", result.stdout)
        self.assertNotIn("passed", result.stdout)


if __name__ == "__main__":
    unittest.main()

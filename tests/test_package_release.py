from __future__ import annotations

import contextlib
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_release

PACKAGER = ROOT / "tools" / "package_release.py"
INCLUDED = (
    ".github/workflows/validate.yml",
    "README.md",
    "VERSION",
    "docs/environment.md",
    "skills/sample/SKILL.md",
    "tools/helper.py",
    "tools/package_release.py",
    "tools/validate.py",
)
# Packaging runs tools/validate.py first; fake roots carry a validator that always passes.
PASSING_VALIDATOR = "print('Validation passed.')\n"
EXCLUDED_ARTIFACTS = (
    ".env",
    ".env.local",
    "skills/sample/.env.production",
    ".git/config",
    ".idea/workspace.xml",
    ".junie/guidelines.md",
    ".pytest_cache/v/cache/nodeids",
    "tools/__pycache__/helper.cpython-312.pyc",
    "tools/stray.pyc",
    "tools/snippet-check/bin/Debug/snippet-check.dll",
    "tools/snippet-check/obj/project.assets.json",
    "notes.tmp",
    "README.md~",
    ".DS_Store",
    "docs/Thumbs.db",
)
# Upper/mixed-case variants live in their own fake root: on case-insensitive filesystems they would collide
# with the lower-case names above.
CASE_INCLUDED = (
    "README.md",
    "docs/binary-notes.md",
    "docs/env.md",
    "skills/objective/SKILL.md",
    "tools/validate.py",
)
CASE_EXCLUDED = (
    ".envrc",
    ".GIT/config",
    ".IDEA/workspace.xml",
    ".Junie/guidelines.md",
    "__PYCACHE__/cache.txt",
    ".Pytest_Cache/README.md",
    "BIN/app.dll",
    "Obj/project.assets.json",
    "skills/objective/BIN/Release/tool.dll",
    "docs/OBJ/generated.txt",
    ".ENV",
    "config/.ENV.LOCAL",
    "config/.Env.Production",
    "tools/STRAY.PYC",
    "NOTES.TMP",
    "docs/THUMBS.DB",
    ".ds_store",
)
# Second process used by the publish race test: it waits for "go", then exclusively creates the destination.
RACER = (
    "import sys\n"
    "from pathlib import Path\n"
    "print('ready', flush=True)\n"
    "if sys.stdin.readline().strip() != 'go':\n"
    "    raise SystemExit(3)\n"
    "with Path(sys.argv[1]).open('xb') as stream:\n"
    "    stream.write(sys.argv[2].encode('ascii'))\n"
    "print('created', flush=True)\n"
)


def make_repository(root: Path, files: tuple[str, ...] = INCLUDED + EXCLUDED_ARTIFACTS) -> Path:
    for relative in files:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if relative == "tools/package_release.py":
            shutil.copyfile(PACKAGER, path)
        elif relative == "tools/validate.py":
            path.write_text(PASSING_VALIDATOR, encoding="utf-8")
        else:
            path.write_text(f"content of {relative}\n", encoding="utf-8")
    return root


def expected_members(root: Path) -> list[str]:
    return sorted(f"{root.name}/{relative}" for relative in INCLUDED)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive_names(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise AssertionError(f"{path} has a corrupt member")
        return archive.namelist()


@contextlib.contextmanager
def failing_write(fail_on_call: int = 3):
    original = zipfile.ZipFile.write
    calls = []

    def write(self, *args, **kwargs):
        calls.append(args)
        if len(calls) >= fail_on_call:
            raise OSError("simulated write failure")
        return original(self, *args, **kwargs)

    with mock.patch.object(zipfile.ZipFile, "write", write):
        yield calls


class PackageReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-package-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = make_repository(self.base / "source dir" / "my repo")
        self.output = self.base / "out dir"
        self.output.mkdir()
        self.destination = self.output / "release v1.zip"

    def _main(self, *args: str, root: Path | None = None) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = package_release.main(list(args), root=root or self.root)
        return code, stdout.getvalue(), stderr.getvalue()

    def _cli(self, *args: str, root: Path | None = None) -> subprocess.CompletedProcess[str]:
        script = (root or self.root) / "tools" / "package_release.py"
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        return subprocess.run([sys.executable, str(script), *args], cwd=self.base, env=environment, capture_output=True, text=True, timeout=60)

    def assertNoTempFiles(self, directory: Path) -> None:
        self.assertEqual([], sorted(path.name for path in directory.iterdir() if path.name.endswith(".tmp")))

    def test_absent_destination_creates_validated_archive(self) -> None:
        code, stdout, stderr = self._main(str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertEqual(expected_members(self.root), archive_names(self.destination))
        self.assertIn(f"{self.destination.stat().st_size} bytes, {len(INCLUDED)} files, sha256 {sha256(self.destination)}", stdout)
        self.assertNoTempFiles(self.output)

    def test_existing_destination_is_refused_with_force_hint(self) -> None:
        self.destination.write_bytes(b"previous release")
        completed = self._cli(str(self.destination))
        self.assertEqual(1, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("error: destination already exists", completed.stderr)
        self.assertIn("--force", completed.stderr)
        code, stdout, stderr = self._main(str(self.destination))
        self.assertEqual(1, code)
        self.assertEqual("", stdout)
        self.assertIn("--force", stderr)

    def test_refused_destination_stays_byte_identical(self) -> None:
        with zipfile.ZipFile(self.destination, "w") as archive:
            archive.writestr("previous/release.txt", "v0.2.1")
        before = sha256(self.destination)
        completed = self._cli(str(self.destination))
        self.assertEqual(1, completed.returncode, completed.stdout + completed.stderr)
        self.assertEqual(before, sha256(self.destination))
        with self.assertRaises(package_release.ReleaseError):
            package_release.build_release(self.root, self.destination)
        self.assertEqual(before, sha256(self.destination))
        self.assertNoTempFiles(self.output)

    def test_force_replaces_existing_destination(self) -> None:
        self.destination.write_bytes(b"stale release")
        before = sha256(self.destination)
        code, _, stderr = self._main("--force", str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertNotEqual(before, sha256(self.destination))
        self.assertEqual(expected_members(self.root), archive_names(self.destination))
        self.assertNoTempFiles(self.output)

    def test_write_failure_without_existing_destination_leaves_nothing(self) -> None:
        with failing_write() as calls:
            code, stdout, stderr = self._main(str(self.destination))
        self.assertEqual(3, len(calls))
        self.assertEqual(1, code)
        self.assertEqual("", stdout)
        self.assertIn("error: simulated write failure", stderr)
        self.assertFalse(self.destination.exists())
        self.assertEqual([], list(self.output.iterdir()))

    def test_write_failure_with_force_keeps_existing_destination(self) -> None:
        self.destination.write_bytes(b"previous release")
        before = sha256(self.destination)
        with failing_write():
            code, _, stderr = self._main("--force", str(self.destination))
        self.assertEqual(1, code)
        self.assertIn("error: simulated write failure", stderr)
        self.assertEqual(before, sha256(self.destination))
        self.assertEqual([self.destination.name], [path.name for path in self.output.iterdir()])

    def test_publish_failure_keeps_existing_destination(self) -> None:
        self.destination.write_bytes(b"previous release")
        before = sha256(self.destination)
        with mock.patch.object(package_release.os, "replace", side_effect=PermissionError("simulated lock")):
            code, _, stderr = self._main("--force", str(self.destination))
        self.assertEqual(1, code)
        self.assertIn("error: simulated lock", stderr)
        self.assertEqual(before, sha256(self.destination))
        self.assertEqual([self.destination.name], [path.name for path in self.output.iterdir()])

    def test_corrupt_build_is_never_published(self) -> None:
        with mock.patch.object(zipfile.ZipFile, "testzip", return_value=f"{self.root.name}/README.md"):
            code, _, stderr = self._main(str(self.destination))
        self.assertEqual(1, code)
        self.assertIn("failed its CRC check", stderr)
        self.assertEqual([], list(self.output.iterdir()))

    def test_destination_created_during_build_is_not_overwritten(self) -> None:
        def concurrent_writer(*_: object) -> None:
            self.destination.write_bytes(b"concurrent release")

        with mock.patch.object(package_release, "validate_archive", side_effect=concurrent_writer):
            code, _, stderr = self._main(str(self.destination))
        self.assertEqual(1, code)
        self.assertIn("destination appeared while packaging", stderr)
        self.assertEqual(b"concurrent release", self.destination.read_bytes())
        self.assertNoTempFiles(self.output)

    def test_second_process_creating_destination_at_publish_boundary_is_never_replaced(self) -> None:
        payload = "written by the second process"
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        racer = subprocess.Popen(
            [sys.executable, "-c", RACER, str(self.destination), payload],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=environment,
        )
        self.addCleanup(lambda: racer.poll() is None and racer.kill())
        self.addCleanup(lambda: [stream.close() for stream in (racer.stdin, racer.stdout)])
        self.assertEqual("ready", racer.stdout.readline().strip())

        real_lexists = os.path.lexists
        checks: list[bool] = []
        boundary: list[str] = []

        def recording_lexists(path: object) -> bool:
            result = real_lexists(path)
            if Path(path).name == self.destination.name:
                checks.append(result)
            return result

        def at_publish_boundary(original):
            def publish(source: object, target: object, *args: object, **kwargs: object) -> None:
                boundary.append(original.__name__)
                # Every existence check, including the last one, has already run and found no destination.
                self.assertTrue(checks)
                self.assertNotIn(True, checks)
                self.assertFalse(real_lexists(self.destination))
                racer.stdin.write("go\n")
                racer.stdin.flush()
                self.assertEqual("created", racer.stdout.readline().strip())
                self.assertEqual(0, racer.wait(timeout=60))
                return original(source, target, *args, **kwargs)
            return publish

        with mock.patch.object(package_release.os.path, "lexists", recording_lexists), \
                mock.patch.object(package_release.os, "link", at_publish_boundary(os.link)), \
                mock.patch.object(package_release.os, "replace", at_publish_boundary(os.replace)):
            code, stdout, stderr = self._main(str(self.destination))
        self.assertEqual(payload.encode("ascii"), self.destination.read_bytes())
        self.assertEqual([self.destination.name], [path.name for path in self.output.iterdir()])
        self.assertEqual(["link"], boundary)
        self.assertEqual(1, code, stdout)
        self.assertEqual("", stdout)
        self.assertIn("was left unchanged", stderr)

    def test_without_force_publishes_by_hard_link_and_never_replaces(self) -> None:
        with mock.patch.object(package_release.os, "link", wraps=os.link) as link, \
                mock.patch.object(package_release.os, "replace", wraps=os.replace) as replace:
            code, _, stderr = self._main(str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertEqual(1, link.call_count)
        replace.assert_not_called()
        self.assertEqual(expected_members(self.root), archive_names(self.destination))
        self.assertEqual(1, os.stat(self.destination).st_nlink)
        self.assertNoTempFiles(self.output)

    def test_force_publishes_by_replace_and_never_links(self) -> None:
        self.destination.write_bytes(b"stale release")
        with mock.patch.object(package_release.os, "link", wraps=os.link) as link, \
                mock.patch.object(package_release.os, "replace", wraps=os.replace) as replace:
            code, _, stderr = self._main("--force", str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertEqual(1, replace.call_count)
        link.assert_not_called()
        self.assertEqual(expected_members(self.root), archive_names(self.destination))
        self.assertNoTempFiles(self.output)

    def test_unsupported_hard_links_fail_closed(self) -> None:
        for name, patch in (
            ("link raises", mock.patch.object(package_release.os, "link", side_effect=OSError("simulated: hard links not supported"))),
            ("link missing", mock.patch.object(package_release.os, "link", None)),
        ):
            with self.subTest(name), patch, mock.patch.object(package_release.os, "replace", wraps=os.replace) as replace:
                code, stdout, stderr = self._main(str(self.destination))
                self.assertEqual(1, code)
                self.assertEqual("", stdout)
                self.assertIn("atomic no-replace publish", stderr)
                self.assertIn("--force", stderr)
                replace.assert_not_called()
                self.assertEqual([], list(self.output.iterdir()))

    def test_excluded_names_match_case_insensitively(self) -> None:
        root = make_repository(self.base / "case root" / "repo", CASE_INCLUDED + CASE_EXCLUDED)
        result = package_release.build_release(root, self.destination)
        self.assertEqual(sorted(f"{root.name}/{relative}" for relative in CASE_INCLUDED), archive_names(self.destination))
        self.assertEqual(len(CASE_INCLUDED), result.files)
        for relative in CASE_EXCLUDED:
            with self.subTest(relative=relative):
                self.assertTrue(package_release.is_excluded(Path(relative)))
        for relative in CASE_INCLUDED:
            with self.subTest(relative=relative):
                self.assertFalse(package_release.is_excluded(Path(relative)))

    def test_no_temp_files_remain_after_success_or_failure(self) -> None:
        self.assertEqual(0, self._main(str(self.destination))[0])
        self.assertEqual(1, self._main(str(self.destination))[0])
        with failing_write(fail_on_call=1):
            self.assertEqual(1, self._main("--force", str(self.destination))[0])
        self.assertEqual(0, self._main("--force", str(self.destination))[0])
        self.assertEqual([self.destination.name], [path.name for path in self.output.iterdir()])

    def test_root_below_folder_named_bin_is_packaged(self) -> None:
        root = make_repository(self.base / "bin" / "obj parent" / "repo")
        completed = self._cli(str(self.destination), root=root)
        self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
        self.assertEqual(expected_members(root), archive_names(self.destination))

    def test_build_artifacts_and_secrets_are_excluded(self) -> None:
        result = package_release.build_release(self.root, self.destination)
        names = archive_names(self.destination)
        self.assertEqual(len(INCLUDED), result.files)
        for relative in EXCLUDED_ARTIFACTS:
            self.assertNotIn(f"{self.root.name}/{relative}", names)
        self.assertIn(f"{self.root.name}/docs/environment.md", names)
        self.assertFalse([name for name in names if name.endswith((".pyc", ".tmp")) or {"bin", "obj", "__pycache__", ".env"} & set(name.split("/"))])

    def test_destination_inside_root_is_rejected(self) -> None:
        inside = self.root / "dist" / "release.zip"
        with contextlib.redirect_stderr(io.StringIO()) as stderr, self.assertRaises(SystemExit) as raised:
            package_release.main([str(inside)], root=self.root)
        self.assertEqual(2, raised.exception.code)
        self.assertIn("destination must be outside the project root", stderr.getvalue())
        with self.assertRaises(package_release.ReleaseError):
            package_release.build_release(self.root, inside)
        self.assertFalse((self.root / "dist").exists())

    def test_directory_destination_is_rejected(self) -> None:
        directory = self.output / "folder.zip"
        directory.mkdir()
        for args in ([str(directory)], ["--force", str(directory)]):
            with self.subTest(args=args):
                code, _, stderr = self._main(*args)
                self.assertEqual(1, code)
                self.assertIn("error: destination is a directory", stderr)
                self.assertEqual([], list(directory.iterdir()))
        self.assertNoTempFiles(self.output)

    def test_paths_with_spaces_work_from_the_command_line(self) -> None:
        destination = self.output / "nested dir" / "claude code v9.zip"
        completed = self._cli(str(destination))
        self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn(f"Created {destination.resolve()} (", completed.stdout)
        self.assertEqual(expected_members(self.root), archive_names(destination))
        self.assertNoTempFiles(destination.parent)

    def test_unsafe_or_unplanned_members_are_rejected(self) -> None:
        cases = {
            "/repo/a.md": "absolute",
            "C:/repo/a.md": "drive",
            "repo/../a.md": "'..'",
            "repo//a.md": "empty",
            "repo\\a.md": "backslash",
            "other/a.md": "is not under repo/",
        }
        for name, message in cases.items():
            with self.subTest(name=name):
                path = self.output / "unsafe.zip"
                info = zipfile.ZipInfo("placeholder")
                info.filename = name  # bypass ZipInfo's own separator normalisation
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(info, "x")
                with self.assertRaises(package_release.ReleaseError) as raised:
                    package_release.validate_archive(path, [name], "repo")
                self.assertIn(message, str(raised.exception))
        path = self.output / "duplicate.zip"
        with warnings.catch_warnings(), zipfile.ZipFile(path, "w") as archive:
            warnings.simplefilter("ignore")
            archive.writestr("repo/a.md", "x")
            archive.writestr("repo/a.md", "y")
        with self.assertRaisesRegex(package_release.ReleaseError, "duplicate members"):
            package_release.validate_archive(path, ["repo/a.md", "repo/a.md"], "repo")
        with self.assertRaisesRegex(package_release.ReleaseError, "missing \\['repo/b.md'\\]"):
            package_release.validate_archive(self.output / "unsafe.zip", ["repo/b.md"], "other")

    def test_current_repository_packages_its_deliverables(self) -> None:
        result = package_release.build_release(ROOT, self.destination)
        names = archive_names(self.destination)
        self.assertEqual(result.files, len(names))
        self.assertTrue(all(name.startswith(f"{ROOT.name}/") for name in names))
        for relative in ("VERSION", "tools/package_release.py", "tests/test_package_release.py", "scripts/test-all.ps1"):
            self.assertIn(f"{ROOT.name}/{relative}", names)
        self.assertFalse([name for name in names if package_release.is_excluded(Path(name))])


if __name__ == "__main__":
    unittest.main()

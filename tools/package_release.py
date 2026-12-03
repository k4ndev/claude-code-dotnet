from __future__ import annotations

import argparse
import collections
import contextlib
import fnmatch
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Only paths matching this allowlist are released (case-sensitive, "/"-separated, "*" stays within one
# segment, "**/" spans zero or more directories). Git tracking is not treated as a safety guarantee.
RELEASE_ALLOWLIST = (
    ".gitattributes", ".gitignore", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE", "README.md", "SECURITY.md", "VERSION",
    ".github/pull_request_template.md", ".github/workflows/*.yml",
    "docs/**/*.md",
    "evals/README.md", "evals/*.py", "evals/routes.json", "evals/routing-cases.jsonl", "evals/reports/routing-latest.md",
    "evals/review-fixtures/*.md", "evals/review-fixtures/*.json", "evals/review-fixtures/*.patch",
    "evals/model/*.jsonl", "evals/model/*.md",
    "scripts/*.sh", "scripts/*.ps1",
    "skills/README.md", "skills/*/SKILL.md", "skills/*/examples.md", "skills/*/references/*.md",
    "templates/*.template",
    "tests/*.py", "tests/csharp-examples/*.csproj", "tests/csharp-examples/**/*.cs",
    "tools/*.py", "tools/ccdn/*.py", "tools/snippet-check/*.cs", "tools/snippet-check/*.csproj",
)
# Deny rules win over the allowlist and match case-insensitively.
EXCLUDED = {".git", ".idea", ".junie", ".vs", ".vscode", "__pycache__", ".pytest_cache", "bin", "obj", "node_modules"}
EXCLUDED_FILES = (
    ".env", ".env.*", ".envrc", "*.pyc", "*.tmp", "*~", ".DS_Store", "Thumbs.db",
    "*.pem", "*.pfx", "*.p12", "*.key", "*.snk", "*.kdbx", "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*",
    "secrets.json", "local.settings.json", "*.user", "*.suo", "*.log",
    "*.zip", "*.7z", "*.rar", "*.tar", "*.gz", "*.tgz",
)
VALIDATION_TIMEOUT_SECONDS = 300


class ReleaseError(Exception):
    pass


@dataclass(frozen=True)
class ReleaseResult:
    destination: Path
    size: int
    files: int
    sha256: str


def _is_excluded_directory(name: str) -> bool:
    return name.lower() in EXCLUDED


def is_excluded(relative: Path) -> bool:
    if any(_is_excluded_directory(part) for part in relative.parts):
        return True
    name = relative.name.lower()
    return any(fnmatch.fnmatchcase(name, pattern.lower()) for pattern in EXCLUDED_FILES)


def _pattern_regex(pattern: str) -> re.Pattern[str]:
    parts = []
    for segment in re.split(r"(\*\*/|\*)", pattern):
        if segment == "**/":
            parts.append(r"(?:[^/]+/)*")
        elif segment == "*":
            parts.append(r"[^/]*")
        else:
            parts.append(re.escape(segment))
    return re.compile("".join(parts) + r"\Z")


_ALLOWLIST_PATTERNS = tuple(_pattern_regex(pattern) for pattern in RELEASE_ALLOWLIST)


def is_allowed(relative: Path) -> bool:
    """A file is released only if the allowlist names it and no deny rule matches it."""
    if is_excluded(relative):
        return False
    posix = relative.as_posix()
    return any(pattern.match(posix) for pattern in _ALLOWLIST_PATTERNS)


def _is_link(path: Path) -> bool:
    isjunction = getattr(os.path, "isjunction", None)
    return os.path.islink(path) or bool(isjunction and isjunction(path))


def plan_members(root: Path) -> list[tuple[Path, str]]:
    members: list[tuple[Path, str]] = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if not _is_excluded_directory(name))
        for name in subdirectories:
            path = Path(directory, name)
            if _is_link(path):
                raise ReleaseError(f"refusing to package a symbolic link or junction: {path.relative_to(root).as_posix()}")
        for name in files:
            path = Path(directory, name)
            relative = path.relative_to(root)
            if not is_allowed(relative):
                continue
            if _is_link(path) or not _is_within(path.resolve(), root):
                raise ReleaseError(f"refusing to package a symbolic link or a path outside the project root: {relative.as_posix()}")
            if not path.is_file():
                continue
            members.append((path, f"{root.name}/{relative.as_posix()}"))
    return sorted(members, key=lambda member: member[1])


def run_validation(root: Path) -> None:
    """Run the project's own validator; packaging proceeds only if it exits 0."""
    validator = root / "tools" / "validate.py"
    if not validator.is_file():
        raise ReleaseError(f"validation failed: {validator} is missing; refusing to package an unvalidated tree")
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
    try:
        completed = subprocess.run(
            [sys.executable, str(validator)], cwd=root, env=environment, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=VALIDATION_TIMEOUT_SECONDS, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ReleaseError(f"validation failed: timed out after {VALIDATION_TIMEOUT_SECONDS} s; no archive was created") from error
    if completed.returncode != 0:
        detail = (completed.stdout + completed.stderr).strip()[-2000:]
        raise ReleaseError(f"validation failed (exit {completed.returncode}); no archive was created:\n{detail}")


def _is_within(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _member_problem(name: str, prefix: str) -> str | None:
    if "\\" in name:
        return "contains a backslash"
    if name.startswith("/") or ":" in name:
        return "is absolute or contains a drive/stream separator"
    if any(part in ("", ".", "..") for part in name.split("/")):
        return "contains an empty, '.' or '..' segment"
    if not name.startswith(prefix):
        return f"is not under {prefix}"
    return None


def validate_archive(path: Path, expected: list[str], root_name: str) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            corrupt = archive.testzip()
            # orig_filename is the name as stored; on Windows zipfile rewrites "\" to "/" in filename.
            names = [info.orig_filename for info in archive.infolist()]
    except zipfile.BadZipFile as error:
        raise ReleaseError(f"built archive is not a readable ZIP: {error}") from error
    if corrupt is not None:
        raise ReleaseError(f"built archive member failed its CRC check: {corrupt}")
    duplicates = sorted(name for name, count in collections.Counter(names).items() if count > 1)
    if duplicates:
        raise ReleaseError(f"built archive has duplicate members: {duplicates}")
    for name in names:
        problem = _member_problem(name, f"{root_name}/")
        if problem:
            raise ReleaseError(f"built archive member {name!r} {problem}")
    if names != expected:
        missing = sorted(set(expected) - set(names))
        unexpected = sorted(set(names) - set(expected))
        raise ReleaseError(f"built archive members differ from the planned file list (missing {missing}, unexpected {unexpected})")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _default_file_mode() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


def _publish(temporary: Path, destination: Path, *, force: bool) -> None:
    if force:
        os.replace(temporary, destination)
        return
    # Atomic create-if-absent: a hard link fails with FileExistsError if the name exists, so an existing
    # destination (including one created concurrently after the last check) is never replaced.
    link = getattr(os, "link", None)
    if link is None:
        raise ReleaseError("atomic no-replace publish needs os.link, which this platform lacks; use --force to accept replace semantics")
    try:
        link(temporary, destination)
    except FileExistsError as error:
        raise ReleaseError(f"destination was created by someone else before publishing and was left unchanged: {destination} (use --force to replace it)") from error
    except OSError as error:
        raise ReleaseError(
            f"atomic no-replace publish failed: cannot create a hard link in {destination.parent} ({error}); "
            "use a destination on a filesystem with hard links (e.g. NTFS, ext4, APFS) or --force to accept replace semantics"
        ) from error


def build_release(root: Path, destination: Path, *, force: bool = False) -> ReleaseResult:
    root = Path(root).resolve()
    destination = Path(destination).resolve()
    if not root.is_dir() or not root.name:
        raise ReleaseError(f"project root is not a named directory: {root}")
    if _is_within(destination, root):
        raise ReleaseError("destination must be outside the project root")
    if destination.is_dir():
        raise ReleaseError(f"destination is a directory: {destination}")
    if not force and os.path.lexists(destination):
        raise ReleaseError(f"destination already exists: {destination} (use --force to replace it)")
    members = plan_members(root)
    if not members:
        raise ReleaseError(f"no files to package under {root}")
    run_validation(root)
    expected = [arcname for _, arcname in members]
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp")
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            for path, arcname in members:
                archive.write(path, arcname)
        validate_archive(temporary, expected, root.name)
        size = temporary.stat().st_size
        digest = _sha256(temporary)
        os.chmod(temporary, _default_file_mode())
        # Fast-fail re-check; correctness without --force comes from the atomic hard link in _publish.
        if not force and os.path.lexists(destination):
            raise ReleaseError(f"destination appeared while packaging: {destination} (use --force to replace it)")
        _publish(temporary, destination, force=force)
    finally:
        with contextlib.suppress(OSError):
            temporary.unlink()
    return ReleaseResult(destination, size, len(members), digest)


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description="Package the validated repository as a ZIP")
    parser.add_argument("destination", type=Path, help="ZIP file to create; must be outside the project root")
    parser.add_argument("--force", action="store_true", help="replace the destination if it already exists")
    args = parser.parse_args(argv)
    root = Path(root).resolve()
    destination = args.destination.resolve()
    if _is_within(destination, root):
        parser.error("destination must be outside the project root")
    try:
        result = build_release(root, destination, force=args.force)
    except (ReleaseError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"Created {result.destination} ({result.size} bytes, {result.files} files, sha256 {result.sha256})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

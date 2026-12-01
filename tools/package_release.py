from __future__ import annotations

import argparse
import collections
import contextlib
import fnmatch
import hashlib
import os
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".idea", ".junie", "__pycache__", ".pytest_cache", "bin", "obj"}
EXCLUDED_FILES = (".env", ".env.*", "*.pyc", "*.tmp", "*~", ".DS_Store", "Thumbs.db")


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


def plan_members(root: Path) -> list[tuple[Path, str]]:
    members: list[tuple[Path, str]] = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if not _is_excluded_directory(name))
        for name in files:
            path = Path(directory, name)
            relative = path.relative_to(root)
            if is_excluded(relative) or not path.is_file():
                continue
            members.append((path, f"{root.name}/{relative.as_posix()}"))
    return sorted(members, key=lambda member: member[1])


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

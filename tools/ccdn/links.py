"""Local Markdown link checks with URL-decoded paths and heading anchors."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


LINK = re.compile(r"!?\[[^]]*\]\(<?([^\s)>]+)(?:\s+[^)]*)?>?\)")
FENCE = re.compile(r"(?ms)^(```|~~~).*?^\1\s*$")


def _slug(heading: str) -> str:
    heading = re.sub(r"`([^`]*)`", r"\1", heading)
    heading = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", heading)
    heading = re.sub(r"[^\w -]", "", heading.lower(), flags=re.UNICODE)
    return re.sub(r"\s+", "-", heading.strip())


def _anchors(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8-sig")
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for heading in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.MULTILINE):
        slug = _slug(heading)
        occurrence = counts.get(slug, 0)
        counts[slug] = occurrence + 1
        anchors.add(slug if occurrence == 0 else f"{slug}-{occurrence}")
    return anchors


def validate_links(root: Path) -> list[str]:
    errors: list[str] = []
    for markdown in sorted(root.rglob("*.md")):
        if any(part in {".git", ".idea", "__pycache__"} for part in markdown.parts):
            continue
        text = markdown.read_text(encoding="utf-8-sig")
        text = FENCE.sub("", text)
        for href in LINK.findall(text):
            parts = urlsplit(href)
            if parts.scheme or href.startswith("//"):
                continue
            if not parts.path:
                target = markdown
            else:
                target = (markdown.parent / unquote(parts.path)).resolve()
            if not target.exists() and markdown.name in {"SKILLS 1.md", "guidline.en.md"}:
                # The supplied references intentionally retain legacy names;
                # dotnet-code-review maps these names to the checked-in pair.
                aliases = {"guidline.md": "guidline.en.md", "SKILLS.md": "SKILLS 1.md"}
                replacement = aliases.get(Path(unquote(parts.path)).name)
                if replacement:
                    target = markdown.parent / replacement
            if not target.exists():
                errors.append(f"{markdown.relative_to(root)}: broken local link '{href}'")
                continue
            if parts.fragment and target.is_file() and target.suffix.lower() == ".md":
                if unquote(parts.fragment).lower() not in _anchors(target):
                    errors.append(f"{markdown.relative_to(root)}: missing anchor '{parts.fragment}' in '{parts.path or markdown.name}'")
    return errors
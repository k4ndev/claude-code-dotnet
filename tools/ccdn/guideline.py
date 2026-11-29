"""Parse authoritative review rule IDs, levels, severities and applicability from the supplied rulebook."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

RULE = re.compile(r"^\s*-\s+\*\*([A-Z]+-\d{2})\*\*", re.MULTILINE)
RULE_HEAD = re.compile(r"^\s*-\s+\*\*([A-Z]+-\d{2})\*\*(?:\s*·\s*(MUST|SHOULD|MAY))?(?:\s*·\s*(Critical|High|Medium|Low)\b)?")
PROFILE_LINE = re.compile(r"^\s+Profile:\s*(.*)$")
FLAG_ROW = re.compile(r"^\|\s*`([A-Za-z]+)`\s*\|.*\|\s*(.*?)\s*\|\s*$")
MATRIX_ROW = re.compile(r"^\|\s*([A-Z]+(?:\s+[A-Z]+)*)\s*\|\s*(.*?)\|", re.MULTILINE)
SEVERITY_ORDER = ("Info", "Low", "Medium", "High", "Critical")


@dataclass(frozen=True)
class ProfileOverride:
    level: str | None
    severity: str | None
    finding: bool = True


@dataclass(frozen=True)
class Rule:
    id: str
    level: str | None
    severity: str | None
    deprecated: bool = False
    addition: bool = False
    profile_line: str | None = None
    overrides: dict[str, ProfileOverride] = field(default_factory=dict)

    def effective(self, profile: str) -> ProfileOverride:
        """Level/severity for a base profile after `Profile:` overrides (ASY-03, ASY-06, ...)."""
        override = self.overrides.get(profile)
        if override is None:
            return ProfileOverride(self.level, self.severity)
        return ProfileOverride(override.level or self.level, override.severity or self.severity, override.finding)


@dataclass(frozen=True)
class Guideline:
    ids: frozenset[str]
    deprecated: frozenset[str]
    additions: frozenset[str]
    family_matrix: dict[str, str]
    rules: dict[str, Rule] = field(default_factory=dict)
    applicability: dict[str, dict[str, str]] = field(default_factory=dict)
    flags: dict[str, frozenset[str]] = field(default_factory=dict)

    @property
    def profile_overrides(self) -> frozenset[str]:
        return frozenset(rule_id for rule_id, rule in self.rules.items() if rule.overrides)


def _parse_overrides(profile_line: str) -> dict[str, ProfileOverride]:
    overrides: dict[str, ProfileOverride] = {}
    for segment in profile_line.split(";"):
        if "→" not in segment:
            continue
        target, outcome = segment.split("→", 1)
        level = re.search(r"\b(MUST|SHOULD|MAY)\b", outcome)
        severity = re.search(r"\b(Critical|High|Medium|Low)\b", outcome)
        finding = "not a finding" not in outcome
        if not level and not severity and finding:
            continue
        for profile in re.findall(r"`([A-Za-z]+)`", target):
            overrides[profile] = ProfileOverride(level and level.group(1), severity and severity.group(1), finding)
    return overrides


def parse_guideline(text: str) -> Guideline:
    ids = set(RULE.findall(text))
    deprecated = set()
    additions = set()
    heads: dict[str, tuple[str | None, str | None, bool, bool]] = {}
    profile_lines: dict[str, str] = {}
    current: str | None = None
    for line in text.splitlines():
        found = RULE_HEAD.match(line)
        if found:
            current = found.group(1)
            heads[current] = (found.group(2), found.group(3), "†" in line, "⁺" in line)
            if "†" in line:
                deprecated.add(current)
            if "⁺" in line:
                additions.add(current)
            continue
        profile = PROFILE_LINE.match(line)
        if profile and current and current not in profile_lines:
            profile_lines[current] = profile.group(1).strip()
        elif not line[:1].isspace():
            current = None
    rules = {
        rule_id: Rule(
            rule_id, level, severity, is_deprecated, is_addition,
            profile_lines.get(rule_id), _parse_overrides(profile_lines.get(rule_id, "")),
        )
        for rule_id, (level, severity, is_deprecated, is_addition) in heads.items()
    }
    matrix: dict[str, str] = {}
    applicability: dict[str, dict[str, str]] = {}
    section = text.split("**Applicability matrix (family level)**", 1)
    if len(section) == 2:
        profiles: list[str] = []
        for line in section[1].splitlines():
            if not line.startswith("|") or re.match(r"^\|\s*[-:| ]+\s*$", line):
                if profiles and line.strip() and not line.startswith("|"):
                    break
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 2:
                continue
            if cells[0] == "Family":
                profiles = cells[1:]
                continue
            for family in cells[0].split():
                matrix[family] = " | ".join(cells[1:])
                applicability[family] = dict(zip(profiles, cells[1:]))
    flags: dict[str, frozenset[str]] = {}
    section = text.split("| Flag | Detection signal | Rules it activates |", 1)
    if len(section) == 2:
        for line in section[1].splitlines()[1:]:
            if not line.startswith("|"):
                break
            row = FLAG_ROW.match(line)
            if row:
                flags[row.group(1)] = frozenset(re.findall(r"`([A-Z]+)` family", row.group(2)))
    return Guideline(frozenset(ids), frozenset(deprecated), frozenset(additions), matrix, rules, applicability, flags)


def load_guideline(root: Path) -> Guideline:
    path = root / "skills" / "dotnet-code-review" / "references" / "guidline.en.md"
    return parse_guideline(path.read_text(encoding="utf-8-sig"))

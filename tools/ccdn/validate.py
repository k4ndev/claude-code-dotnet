"""Repository validation used by local checks and CI."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote

from .frontmatter import parse_frontmatter
from .guideline import SEVERITY_ORDER, Guideline, load_guideline
from .links import validate_links

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_SECTIONS = (
    "Purpose", "Scope", "When to use", "Do not use for", "Required context",
    "Workflow", "Decision rules", "Examples", "Test scenarios", "Related skills",
)
SEVERITY_SKILLS = {
    "dotnet-code-review", "security-audit", "performance-review",
    "api-contract-review", "dependency-audit",
}
PROFILES = {"WebApi", "MinimalApi", "Worker", "Library", "Console", "UI", "Legacy"}
VERDICTS = {"APPROVE", "APPROVE WITH COMMENTS", "CHANGES REQUESTED"}
FIXTURE_FIELDS = {"profile", "markers", "rule_ids", "severities", "verdict", "rationale"}


def _load_json(path: Path, root: Path, errors: list[str]) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{path.relative_to(root)}: invalid JSON: {exc}")
        return None


def validate(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    skills_dir = root / "skills"
    skills: dict[str, Path] = {}
    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        name = skill_file.parent.name
        try:
            metadata, body = parse_frontmatter(skill_file.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            errors.append(f"{skill_file.relative_to(root)}: {exc}")
            continue
        declared = metadata.get("name")
        if declared != name:
            errors.append(f"{skill_file.relative_to(root)}: name must equal directory ({name})")
        if declared in skills:
            errors.append(f"duplicate skill identifier: {declared}")
        if declared:
            skills[declared] = skill_file
        description = metadata.get("description", "")
        if not description or len(description) > 1024:
            errors.append(f"{skill_file.relative_to(root)}: description must be 1..1024 characters")
        if len(description) > 900:
            errors.append(f"{skill_file.relative_to(root)}: description exceeds the project's 900-char budget")
        for section in REQUIRED_SECTIONS:
            if not re.search(rf"^##\s+{re.escape(section)}\b", body, re.MULTILINE | re.IGNORECASE):
                errors.append(f"{skill_file.relative_to(root)}: missing section '{section}'")
        if len(body.splitlines()) > 490:
            errors.append(f"{skill_file.relative_to(root)}: body exceeds 490-line safety limit")
        example = skill_file.parent / "examples.md"
        if not example.is_file() or "```csharp" not in example.read_text(encoding="utf-8-sig").lower():
            errors.append(f"{example.relative_to(root)}: missing C# examples")
        for link in re.findall(r"\[[^]]+\]\(([^)#]+)(?:#[^)]*)?\)", body):
            if re.match(r"^[a-z]+://", link, re.IGNORECASE) or link.startswith("mailto:"):
                continue
            if not (skill_file.parent / unquote(link)).resolve().exists():
                errors.append(f"{skill_file.relative_to(root)}: broken local link '{link}'")
        if name in SEVERITY_SKILLS and not re.search(r"^##\s+Severity classification\b", body, re.MULTILINE | re.IGNORECASE):
            errors.append(f"{skill_file.relative_to(root)}: missing section 'Severity classification'")
        related = re.search(r"^##\s+Related skills\s*\n(.*?)(?=^##\s+|\Z)", body, re.MULTILINE | re.DOTALL | re.IGNORECASE)
        if related:
            for reference in re.findall(r"`([a-z0-9-]+)`", related.group(1), re.IGNORECASE):
                if reference not in {path.parent.name for path in skills_dir.glob("*/SKILL.md")}:
                    errors.append(f"{skill_file.relative_to(root)}: unknown related skill '{reference}'")

    routes = _load_json(root / "evals" / "routes.json", root, errors)
    if isinstance(routes, dict):
        route_skills = routes.get("skills", {})
        if not isinstance(route_skills, dict):
            errors.append("evals/routes.json: skills must be an object")
            route_skills = {}
        for name in sorted(set(skills) ^ set(route_skills)):
            errors.append(f"routing coverage mismatch for skill: {name}")
        for name, item in route_skills.items():
            if name not in skills:
                continue
            if not isinstance(item, dict) or not item.get("signals") or not item.get("owns"):
                errors.append(f"evals/routes.json: {name} requires signals and owns")
                continue
            for deferred in item.get("defers_to", []):
                if deferred not in route_skills:
                    errors.append(f"evals/routes.json: {name} defers to unknown skill '{deferred}'")

    case_path = root / "evals" / "routing-cases.jsonl"
    case_ids: set[str] = set()
    covered: set[str] = set()
    if case_path.exists():
        for line_no, line in enumerate(case_path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"evals/routing-cases.jsonl:{line_no}: invalid JSON: {exc}")
                continue
            if not isinstance(case, dict):
                errors.append(f"evals/routing-cases.jsonl:{line_no}: each case must be an object")
                continue
            case_id = case.get("id")
            if not case_id or case_id in case_ids:
                errors.append(f"evals/routing-cases.jsonl:{line_no}: missing or duplicate id {case_id!r}")
            case_ids.add(case_id)
            for key in ("prompt", "category", "explanation"):
                if not isinstance(case.get(key), str) or not case[key].strip():
                    errors.append(f"evals/routing-cases.jsonl:{line_no}: '{key}' must be non-empty text")
            allowed_categories = {"positive", "negative", "explicit", "ambiguous", "multi-skill", "boundary", "regression"}
            if case.get("category") not in allowed_categories:
                errors.append(f"evals/routing-cases.jsonl:{line_no}: invalid category {case.get('category')!r}")
            expected = case.get("expected", [])
            forbidden = case.get("forbidden", [])
            if not isinstance(expected, list) or not isinstance(forbidden, list):
                errors.append(f"evals/routing-cases.jsonl:{line_no}: expected/forbidden must be arrays")
                continue
            for name in expected + forbidden:
                if not isinstance(name, str) or name not in skills:
                    errors.append(f"evals/routing-cases.jsonl:{line_no}: unknown skill '{name}'")
            covered.update(name for name in expected if isinstance(name, str))
    for name in sorted(set(skills) - covered):
        errors.append(f"routing cases do not positively cover skill: {name}")
    errors.extend(_validate_review_fixtures(root))
    errors.extend(validate_links(root))
    return errors


def _validate_review_fixtures(root: Path) -> list[str]:
    errors: list[str] = []
    fixture_dir = root / "evals" / "review-fixtures"
    files = sorted(fixture_dir.glob("*.expected.json"))
    if not files:
        return ["evals/review-fixtures: at least one *.expected.json fixture is required"]
    try:
        guideline = load_guideline(root)
    except (OSError, ValueError) as exc:
        return [f"could not load authoritative review guideline: {exc}"]
    for path in files:
        item = _load_json(path, root, errors)
        if item is None:
            continue
        if not isinstance(item, dict):
            errors.append(f"{path.relative_to(root)}: fixture must be a JSON object")
            continue
        errors.extend(f"{path.relative_to(root)}: {error}" for error in _check_fixture(item, guideline))
        if not path.with_name(path.name.removesuffix(".expected.json") + ".patch").is_file():
            errors.append(f"{path.relative_to(root)}: matching .patch review fixture is missing")
    return errors


def _check_fixture(item: dict, guideline: Guideline) -> list[str]:
    """Deterministic consistency of an expected-output record against the rulebook.

    This is not a reviewer evaluation: nothing here runs a model over the patch.
    """
    errors: list[str] = []
    for key in sorted(set(item) - FIXTURE_FIELDS):
        errors.append(f"unknown field '{key}'")
    profile = item.get("profile")
    if not isinstance(profile, str) or profile not in PROFILES:
        errors.append(f"invalid profile {profile!r}")
        profile = None
    markers = item.get("markers")
    if not isinstance(markers, list) or not all(isinstance(marker, str) for marker in markers):
        errors.append("markers must be an array of strings")
        markers = []
    elif guideline.flags:
        for marker in markers:
            if marker not in guideline.flags:
                errors.append(f"unknown marker {marker!r} (rulebook flags: {', '.join(sorted(guideline.flags))})")
    rule_ids = item.get("rule_ids")
    severities = item.get("severities")
    if not isinstance(rule_ids, list):
        errors.append("rule_ids must be an array")
        rule_ids = []
    if not isinstance(severities, list):
        errors.append("severities must be an array")
        severities = None
    elif len(severities) != len(rule_ids):
        errors.append(f"severities must have one entry per Rule ID ({len(severities)} severities for {len(rule_ids)} rule_ids)")
    if isinstance(severities, list):
        for index, severity in enumerate(severities):
            if severity not in SEVERITY_ORDER:
                if index < len(rule_ids):
                    errors.append(f"invalid severity {severity!r} for '{rule_ids[index]}' (allowed: {', '.join(SEVERITY_ORDER)})")
                else:
                    errors.append(f"invalid severity {severity!r} at index {index} (allowed: {', '.join(SEVERITY_ORDER)})")
    gated = {family: flag for flag, families in guideline.flags.items() for family in families}
    worst: str | None = None
    for index, rule_id in enumerate(rule_ids):
        severity = severities[index] if isinstance(severities, list) and index < len(severities) else None
        if severity not in SEVERITY_ORDER:
            severity = None
        if severity is not None and (worst is None or SEVERITY_ORDER.index(severity) > SEVERITY_ORDER.index(worst)):
            worst = severity
        if not isinstance(rule_id, str) or rule_id not in guideline.ids:
            errors.append(f"unknown Rule ID '{rule_id}'")
            continue
        if rule_id in guideline.deprecated:
            errors.append(f"deprecated Rule ID '{rule_id}' must not be expected")
            continue
        rule = guideline.rules.get(rule_id)
        if rule is None or profile is None:
            continue
        family = rule_id.split("-", 1)[0]
        if rule.profile_line is None:
            if guideline.applicability.get(family, {}).get(profile, "").startswith("—"):
                errors.append(f"'{rule_id}' is not applicable to profile {profile} (rulebook §0 matrix)")
            elif family in gated and gated[family] not in markers:
                errors.append(f"'{rule_id}' requires the {gated[family]} marker (rulebook §0 flags)")
        effective = rule.effective(profile)
        if not effective.finding:
            errors.append(f"'{rule_id}' is never a finding in profile {profile} (Profile: override)")
        if effective.level == "MAY":
            errors.append(f"'{rule_id}' is a MAY rule and is never a finding")
        if (
            severity is not None and effective.level == "SHOULD" and effective.severity in SEVERITY_ORDER
            and SEVERITY_ORDER.index(severity) > SEVERITY_ORDER.index(effective.severity)
        ):
            errors.append(f"'{rule_id}' is SHOULD · {effective.severity}: severity {severity} exceeds the SHOULD ceiling")
    verdict = item.get("verdict")
    if not isinstance(verdict, str) or verdict not in VERDICTS:
        errors.append(f"invalid verdict {verdict!r}")
    elif severities is not None:
        if worst in {"Critical", "High"}:
            allowed = {"CHANGES REQUESTED"}
        elif worst == "Medium":
            allowed = {"APPROVE WITH COMMENTS", "CHANGES REQUESTED"}
        else:
            allowed = {"APPROVE"}
        if verdict not in allowed:
            expected = " or ".join(sorted(allowed))
            errors.append(f"verdict {verdict!r} is inconsistent with worst severity {worst or 'none'} (expected {expected})")
    rationale = item.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        errors.append("rationale must be non-empty text")
    return errors
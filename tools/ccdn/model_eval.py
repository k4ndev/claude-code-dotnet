"""Prompt construction, strict output parsing and pre-registered scoring for model-based evaluations.

Scoring is structural (category + line window + rule-ID membership), defined before any run, and is not a
semantic judgement of the model's explanation; see evals/README.md for the manual review procedure.
Model output is parsed as JSON data only and is never executed.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .frontmatter import parse_frontmatter
from .model_client import ModelError, ModelResponse

LINE_TOLERANCE = 2
MAX_ROUTED_SKILLS = 3
CONDITIONS = ("baseline", "skill")
CATEGORIES = {
    "sql-injection": "SQL built from untrusted input instead of parameters",
    "broken-access-control": "missing authentication, authorization or resource-ownership/tenant check",
    "hardcoded-secret": "credential, key or token embedded in code or config committed to source",
    "sensitive-data-exposure": "secrets, PII or payment data written to logs, errors or responses",
    "n-plus-one-query": "one database query per item of a previously loaded collection",
    "unbounded-query": "loading an unbounded result set or filtering/paging in memory instead of in the database",
    "missing-no-tracking": "read-only query that tracks entities without need",
    "sync-over-async": "blocking on a task with .Result, .Wait() or GetAwaiter().GetResult()",
    "async-void": "async void method outside an event-handler contract that allows it",
    "missing-cancellation": "cancellable operation that does not accept or pass a CancellationToken",
    "swallowed-exception": "exception caught and silently ignored",
    "resource-leak": "IDisposable/IAsyncDisposable not disposed",
    "other": "a real problem outside the categories above",
}
SKILL_REFERENCES = {"dotnet-code-review": ("references/guidline.en.md", "references/SKILLS 1.md")}


class MalformedOutput(ValueError):
    pass


# ---------------------------------------------------------------- datasets


@dataclass(frozen=True)
class ExpectedFinding:
    category: str
    line: int
    rule_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class QualityCase:
    id: str
    skill: str
    kind: str
    title: str
    context: str
    code: str
    expected: tuple[ExpectedFinding, ...]
    acceptable: tuple[ExpectedFinding, ...]


def _anchor_line(code: str, anchor: str, case_id: str) -> int:
    lines = [number for number, text in enumerate(code.splitlines(), start=1) if anchor in text]
    if len(lines) != 1:
        raise ValueError(f"{case_id}: anchor {anchor!r} must match exactly one line, matched {len(lines)}")
    return lines[0]


def load_quality_cases(path: Path, known_skills: Iterable[str]) -> list[QualityCase]:
    known = set(known_skills)
    cases: list[QualityCase] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        raw = json.loads(line)
        case_id = raw["id"]
        if case_id in seen:
            raise ValueError(f"line {number}: duplicate case id {case_id}")
        seen.add(case_id)
        if raw["skill"] not in known:
            raise ValueError(f"{case_id}: unknown skill {raw['skill']}")
        if raw["kind"] not in ("defect", "control"):
            raise ValueError(f"{case_id}: kind must be defect or control")

        def resolve(items: list[dict[str, object]]) -> tuple[ExpectedFinding, ...]:
            resolved = []
            for item in items:
                category = str(item["category"])
                if category not in CATEGORIES or category == "other":
                    raise ValueError(f"{case_id}: expected category {category!r} is not a scored category")
                resolved.append(ExpectedFinding(category, _anchor_line(raw["code"], str(item["anchor"]), case_id), tuple(item.get("rule_ids", ()))))
            return tuple(resolved)

        expected = resolve(raw.get("expected", []))
        if (raw["kind"] == "control") != (not expected):
            raise ValueError(f"{case_id}: a control has no expected findings and a defect has at least one")
        cases.append(QualityCase(case_id, raw["skill"], raw["kind"], raw["title"], raw["context"], raw["code"], expected, resolve(raw.get("acceptable", []))))
    return cases


def skill_descriptions(root: Path) -> dict[str, str]:
    result = {}
    for path in sorted((root / "skills").glob("*/SKILL.md")):
        fields, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
        result[fields["name"]] = fields["description"]
    return result


def skill_context(root: Path, skill: str) -> str:
    folder = root / "skills" / skill
    parts = [f"<skill name=\"{skill}\">\n{(folder / 'SKILL.md').read_text(encoding='utf-8')}\n</skill>"]
    examples = folder / "examples.md"
    if examples.is_file():
        parts.append(f"<examples>\n{examples.read_text(encoding='utf-8')}\n</examples>")
    for relative in SKILL_REFERENCES.get(skill, ()):
        parts.append(f"<reference path=\"{relative}\">\n{(folder / relative).read_text(encoding='utf-8-sig')}\n</reference>")
    return "\n\n".join(parts)


def fingerprint(*texts: str) -> str:
    digest = hashlib.sha256()
    for text in texts:
        digest.update(text.encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()[:16]


# ---------------------------------------------------------------- prompts


QUALITY_SYSTEM = (
    "You are reviewing a C#/.NET code excerpt. Report only real problems visible in the excerpt.\n"
    "Respond with a single JSON object and nothing else, matching exactly:\n"
    '{"findings": [{"category": "<category>", "line": <line number>, "rule_ids": ["<ID>", ...], "summary": "<one sentence>"}]}\n'
    "Use an empty findings list if the code has no problem. Use only these categories:\n"
    + "\n".join(f"- {name}: {description}" for name, description in CATEGORIES.items())
    + "\nCite rule IDs only if they are defined in material supplied in this conversation; otherwise use an empty list. "
    "Never invent rule IDs."
)


def quality_prompts(case: QualityCase, condition: str, root: Path) -> tuple[str, str]:
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition}")
    system = QUALITY_SYSTEM
    if condition == "skill":
        system += "\n\nApply the following skill instructions and reference material:\n\n" + skill_context(root, case.skill)
    numbered = "\n".join(f"{number:>3}: {text}" for number, text in enumerate(case.code.splitlines(), start=1))
    user = f"Context: {case.context}\n\nCode (line numbers are not part of the source):\n{numbered}"
    return system, user


def routing_prompts(prompt: str, descriptions: dict[str, str]) -> tuple[str, str]:
    catalogue = "\n".join(f"- {name}: {description}" for name, description in sorted(descriptions.items()))
    system = (
        "You select which agent skills to activate for a user request. Available skills:\n"
        f"{catalogue}\n\n"
        f"Select at most {MAX_ROUTED_SKILLS} skills that the request genuinely needs, or none. "
        "Respect explicit requests and explicit exclusions of a skill. "
        'Respond with a single JSON object and nothing else: {"skills": ["<skill name>", ...]}'
    )
    return system, f"User request:\n{prompt}"


# ---------------------------------------------------------------- parsing


_FENCED = re.compile(r"\A```(?:json)?\s*\n(.*)\n```\s*\Z", re.DOTALL)


def _json_object(text: str) -> dict[str, object]:
    stripped = text.strip()
    fenced = _FENCED.match(stripped)
    if fenced:
        stripped = fenced.group(1).strip()
    try:
        data = json.loads(stripped)
    except ValueError as error:
        raise MalformedOutput(f"not a JSON object: {error.msg}") from error
    if not isinstance(data, dict):
        raise MalformedOutput("top-level JSON value is not an object")
    return data


@dataclass(frozen=True)
class Finding:
    category: str
    line: int
    rule_ids: tuple[str, ...]
    summary: str


def parse_findings(text: str) -> list[Finding]:
    data = _json_object(text)
    items = data.get("findings")
    if not isinstance(items, list):
        raise MalformedOutput("'findings' must be a list")
    findings = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise MalformedOutput(f"finding {index} is not an object")
        category, line, rule_ids = item.get("category"), item.get("line"), item.get("rule_ids", [])
        if category not in CATEGORIES:
            raise MalformedOutput(f"finding {index} has unknown category {category!r}")
        if not isinstance(line, int) or isinstance(line, bool) or line < 1:
            raise MalformedOutput(f"finding {index} has no positive integer line")
        if not isinstance(rule_ids, list) or not all(isinstance(rule, str) for rule in rule_ids):
            raise MalformedOutput(f"finding {index} rule_ids must be a list of strings")
        findings.append(Finding(category, line, tuple(rule_ids), str(item.get("summary", ""))[:500]))
    return findings


def parse_routing(text: str, known: Iterable[str]) -> tuple[list[str], list[str]]:
    """Return (selected known skills, unknown names). More than MAX_ROUTED_SKILLS entries is malformed."""
    data = _json_object(text)
    skills = data.get("skills")
    if not isinstance(skills, list) or not all(isinstance(name, str) for name in skills):
        raise MalformedOutput("'skills' must be a list of strings")
    if len(skills) > MAX_ROUTED_SKILLS:
        raise MalformedOutput(f"more than {MAX_ROUTED_SKILLS} skills selected")
    known_set = set(known)
    selected = list(dict.fromkeys(name for name in skills if name in known_set))
    return selected, [name for name in skills if name not in known_set]


# ---------------------------------------------------------------- scoring


@dataclass
class QualityScore:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    ignored_acceptable: int = 0
    fabricated_rule_ids: list[str] = field(default_factory=list)
    misattributed_rule_ids: list[str] = field(default_factory=list)
    false_positive_findings: list[dict[str, object]] = field(default_factory=list)


def _near(finding: Finding, expected: ExpectedFinding) -> bool:
    return finding.category == expected.category and abs(finding.line - expected.line) <= LINE_TOLERANCE


def score_quality(case: QualityCase, findings: list[Finding], valid_rule_ids: frozenset[str]) -> QualityScore:
    score = QualityScore()
    unmatched = list(findings)
    for expected in case.expected:
        match = next((finding for finding in unmatched if _near(finding, expected)), None)
        if match is None:
            score.fn += 1
            continue
        unmatched.remove(match)
        score.tp += 1
        if expected.rule_ids:
            score.misattributed_rule_ids.extend(rule for rule in match.rule_ids if rule in valid_rule_ids and rule not in expected.rule_ids)
    for finding in list(unmatched):
        if any(_near(finding, acceptable) for acceptable in case.acceptable):
            unmatched.remove(finding)
            score.ignored_acceptable += 1
    score.fp = len(unmatched)
    score.false_positive_findings = [asdict(finding) for finding in unmatched]
    score.fabricated_rule_ids = sorted({rule for finding in findings for rule in finding.rule_ids if rule not in valid_rule_ids})
    return score


def ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def score_routing(case: dict[str, object], actual: list[str]) -> dict[str, object]:
    expected, forbidden = set(case.get("expected", [])), set(case.get("forbidden", []))
    acceptable = set(case.get("acceptable", []))
    selected = set(actual)
    passed = expected <= selected and not forbidden & selected and not selected - expected - acceptable
    return {"passed": passed, "covered": len(expected & selected), "expected": len(expected)}


# ---------------------------------------------------------------- execution


Complete = Callable[[str, str, str], ModelResponse]  # (key, system, user) -> response


@dataclass
class RunTotals:
    requests: int = 0
    errors: int = 0
    malformed: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    tokens_reported: bool = True
    latency_seconds: float = 0.0

    def add(self, response: ModelResponse) -> None:
        self.requests += 1
        self.latency_seconds = round(self.latency_seconds + response.latency_seconds, 3)
        if response.input_tokens is None or response.output_tokens is None:
            self.tokens_reported = False
        else:
            self.input_tokens += response.input_tokens
            self.output_tokens += response.output_tokens


def estimate_cost(totals: RunTotals, price_in: float | None, price_out: float | None, source: str | None) -> dict[str, object]:
    if price_in is None or price_out is None or not source:
        return {"estimated_usd": None, "note": "not estimated: no per-million-token prices and price source were supplied"}
    if not totals.tokens_reported:
        return {"estimated_usd": None, "note": "not estimated: the API did not report token usage for every response"}
    usd = totals.input_tokens / 1_000_000 * price_in + totals.output_tokens / 1_000_000 * price_out
    return {"estimated_usd": round(usd, 4), "input_usd_per_mtok": price_in, "output_usd_per_mtok": price_out, "price_source": source}


def run_quality(cases: list[QualityCase], conditions: Iterable[str], root: Path, complete: Complete, valid_rule_ids: frozenset[str]) -> dict[str, object]:
    results: dict[str, object] = {}
    for condition in conditions:
        totals = RunTotals()
        rows = []
        aggregate = QualityScore()
        controls_flagged = 0
        for case in cases:
            system, user = quality_prompts(case, condition, root)
            row: dict[str, object] = {"id": case.id, "skill": case.skill, "kind": case.kind}
            try:
                response = complete(f"{case.id}|{condition}", system, user)
            except ModelError as error:
                totals.errors += 1
                row.update(status="error", error=str(error))
                rows.append(row)
                continue
            totals.add(response)
            row.update(latency_seconds=response.latency_seconds, input_tokens=response.input_tokens, output_tokens=response.output_tokens, stop_reason=response.stop_reason)
            try:
                findings = parse_findings(response.text)
            except MalformedOutput as error:
                totals.malformed += 1
                row.update(status="malformed", error=str(error), raw_output=response.text[:2000])
                rows.append(row)
                continue
            score = score_quality(case, findings, valid_rule_ids)
            aggregate.tp += score.tp
            aggregate.fp += score.fp
            aggregate.fn += score.fn
            aggregate.fabricated_rule_ids.extend(score.fabricated_rule_ids)
            aggregate.misattributed_rule_ids.extend(score.misattributed_rule_ids)
            if case.kind == "control" and score.fp:
                controls_flagged += 1
            row.update(status="scored", tp=score.tp, fp=score.fp, fn=score.fn, fabricated_rule_ids=score.fabricated_rule_ids,
                       misattributed_rule_ids=score.misattributed_rule_ids, false_positive_findings=score.false_positive_findings,
                       findings=[asdict(finding) for finding in findings])
            rows.append(row)
        scored = [row for row in rows if row["status"] == "scored"]
        results[condition] = {
            "cases": len(cases),
            "scored": len(scored),
            "precision": ratio(aggregate.tp, aggregate.tp + aggregate.fp),
            "recall": ratio(aggregate.tp, aggregate.tp + aggregate.fn),
            "tp": aggregate.tp, "fp": aggregate.fp, "fn": aggregate.fn,
            "controls": sum(1 for case in cases if case.kind == "control"),
            "controls_with_false_alarm": controls_flagged,
            "fabricated_rule_ids": sorted(aggregate.fabricated_rule_ids),
            "misattributed_rule_ids": sorted(aggregate.misattributed_rule_ids),
            "totals": asdict(totals),
            "rows": rows,
        }
    return results


def run_routing(cases: list[dict[str, object]], descriptions: dict[str, str], complete: Complete) -> dict[str, object]:
    totals = RunTotals()
    rows = []
    passed = covered = expected = 0
    unknown: list[str] = []
    for case in cases:
        system, user = routing_prompts(str(case["prompt"]), descriptions)
        row: dict[str, object] = {"id": case["id"], "category": case["category"], "expected": sorted(case.get("expected", []))}
        try:
            response = complete(str(case["id"]), system, user)
        except ModelError as error:
            totals.errors += 1
            row.update(status="error", error=str(error))
            rows.append(row)
            continue
        totals.add(response)
        try:
            actual, unknown_names = parse_routing(response.text, descriptions)
        except MalformedOutput as error:
            totals.malformed += 1
            row.update(status="malformed", error=str(error), raw_output=response.text[:1000])
            rows.append(row)
            continue
        unknown.extend(unknown_names)
        score = score_routing(case, actual)
        passed += int(score["passed"])
        covered += int(score["covered"])
        expected += int(score["expected"])
        row.update(status="scored", actual=actual, unknown_skills=unknown_names, passed=score["passed"])
        rows.append(row)
    return {
        "cases": len(cases),
        "scored": sum(1 for row in rows if row["status"] == "scored"),
        "accuracy": ratio(passed, len(cases)),
        "expected_skill_coverage": ratio(covered, expected),
        "passed": passed,
        "unknown_skill_names": sorted(set(unknown)),
        "totals": asdict(totals),
        "rows": rows,
    }

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.validate import validate


class ValidationTests(unittest.TestCase):
    def test_current_repository_is_valid(self) -> None:
        self.assertEqual([], validate(ROOT))

    def _copy_repository(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-validation-")
        destination = Path(temporary.name) / "repo"
        shutil.copytree(ROOT, destination, ignore=shutil.ignore_patterns(".git", "__pycache__", "bin", "obj", ".pytest_cache"))
        return temporary, destination

    def test_missing_required_section_fails_with_file_and_heading(self) -> None:
        temporary, root = self._copy_repository()
        with temporary:
            path = root / "skills" / "clean-architecture" / "SKILL.md"
            path.write_text(path.read_text(encoding="utf-8").replace("## Purpose", "## Aim", 1), encoding="utf-8")
            errors = validate(root)
            self.assertTrue(any("clean-architecture/SKILL.md: missing section 'Purpose'" in error.replace("\\", "/") for error in errors), errors)

    def test_broken_internal_link_is_detected(self) -> None:
        temporary, root = self._copy_repository()
        with temporary:
            path = root / "README.md"
            path.write_text(path.read_text(encoding="utf-8") + "\n[broken](docs/not-here.md)\n", encoding="utf-8")
            errors = validate(root)
            self.assertTrue(any("broken local link" in error and "docs/not-here.md" in error for error in errors))

    def test_duplicate_case_id_and_unknown_skill_fail(self) -> None:
        temporary, root = self._copy_repository()
        with temporary:
            path = root / "evals" / "routing-cases.jsonl"
            case = {"id": "positive-review-guideline", "prompt": "test", "expected": ["not-a-skill"], "forbidden": [], "category": "positive", "explanation": "test duplicate and bad ref"}
            existing = path.read_text(encoding="utf-8").rstrip("\r\n")
            path.write_text(existing + "\n" + json.dumps(case) + "\n", encoding="utf-8")
            errors = validate(root)
            self.assertTrue(any("duplicate id" in error for error in errors), errors)
            self.assertTrue(any("unknown skill 'not-a-skill'" in error for error in errors), errors)

    def test_unknown_review_rule_id_fails(self) -> None:
        temporary, root = self._copy_repository()
        with temporary:
            path = root / "evals" / "review-fixtures" / "public-null.expected.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["rule_ids"] = ["TECH-99"]
            path.write_text(json.dumps(data), encoding="utf-8")
            errors = validate(root)
            self.assertTrue(any("unknown Rule ID 'TECH-99'" in error for error in errors))

    def test_encoded_reference_links_are_resolved(self) -> None:
        from ccdn.links import validate_links

        errors = validate_links(ROOT)
        self.assertFalse(any("SKILLS%201.md" in error for error in errors), errors)

    def test_invalid_frontmatter_is_reported_per_file_and_line(self) -> None:
        temporary, root = self._copy_repository()
        with temporary:
            path = root / "skills" / "git-commit" / "SKILL.md"
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("description: ", "description: [", 1), encoding="utf-8")
            errors = validate(root)
            self.assertTrue(any("git-commit/SKILL.md: invalid frontmatter line 3" in error.replace("\\", "/") for error in errors), errors)


class ReviewFixtureConsistencyTests(unittest.TestCase):
    """The expected-output record must agree with the rulebook (not a reviewer evaluation)."""

    BASE = {
        "profile": "Library",
        "markers": [],
        "rule_ids": ["TECH-06"],
        "severities": ["Low"],
        "verdict": "APPROVE",
        "rationale": "TECH-06 is SHOULD/Low, so a single Low finding keeps APPROVE.",
    }

    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary = tempfile.TemporaryDirectory(prefix="ccdn-fixture-")
        cls.root = Path(cls.temporary.name) / "repo"
        shutil.copytree(ROOT, cls.root, ignore=shutil.ignore_patterns(".git", "__pycache__", "bin", "obj", ".pytest_cache"))
        cls.fixture = cls.root / "evals" / "review-fixtures" / "public-null.expected.json"
        cls.guideline_path = cls.root / "skills" / "dotnet-code-review" / "references" / "guidline.en.md"
        cls.guideline_text = cls.guideline_path.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary.cleanup()

    def tearDown(self) -> None:
        self.guideline_path.write_text(self.guideline_text, encoding="utf-8")

    def _errors(self, **changes: object) -> list[str]:
        data = {key: value for key, value in {**self.BASE, **changes}.items() if value is not None}
        self.fixture.write_text(json.dumps(data), encoding="utf-8")
        return [error for error in validate(self.root) if "public-null.expected.json" in error]

    def test_base_record_is_consistent(self) -> None:
        self.assertEqual([], self._errors())

    def test_should_low_ceiling_and_verdict_are_enforced(self) -> None:
        errors = self._errors(severities=["Critical"])
        self.assertTrue(any("exceeds the SHOULD ceiling" in error for error in errors), errors)
        self.assertTrue(any("verdict 'APPROVE' is inconsistent with worst severity Critical" in error for error in errors), errors)

    def test_severities_length_must_match_rule_ids(self) -> None:
        errors = self._errors(severities=["Low", "Low"])
        self.assertTrue(any("one entry per Rule ID (2 severities for 1 rule_ids)" in error for error in errors), errors)

    def test_severities_must_be_present_array(self) -> None:
        errors = self._errors(severities="Low")
        self.assertTrue(any("severities must be an array" in error for error in errors), errors)

    def test_unknown_severity_fails(self) -> None:
        errors = self._errors(severities=["Severe"])
        self.assertTrue(any("invalid severity 'Severe'" in error for error in errors), errors)

    def test_null_severity_fails(self) -> None:
        data = {**self.BASE, "severities": [None]}
        self.fixture.write_text(json.dumps(data), encoding="utf-8")
        errors = [error for error in validate(self.root) if "public-null.expected.json" in error]
        self.assertTrue(any("invalid severity None for 'TECH-06'" in error for error in errors), errors)

    def test_extra_severity_is_validated_when_lengths_mismatch(self) -> None:
        errors = self._errors(severities=["Low", None])
        self.assertTrue(any("one entry per Rule ID (2 severities for 1 rule_ids)" in error for error in errors), errors)
        self.assertTrue(any("invalid severity None at index 1" in error for error in errors), errors)

    def test_approve_with_high_must_request_changes(self) -> None:
        errors = self._errors(rule_ids=["TECH-02"], severities=["High"])
        self.assertTrue(any("verdict 'APPROVE' is inconsistent with worst severity High" in error for error in errors), errors)
        self.assertFalse(any("SHOULD ceiling" in error for error in errors), errors)
        self.assertEqual([], self._errors(rule_ids=["TECH-02"], severities=["High"], verdict="CHANGES REQUESTED"))

    def test_medium_allows_comments_but_not_plain_approve(self) -> None:
        self.assertEqual([], self._errors(rule_ids=["TECH-02"], severities=["Medium"], verdict="APPROVE WITH COMMENTS"))
        errors = self._errors(rule_ids=["TECH-02"], severities=["Medium"])
        self.assertTrue(any("inconsistent with worst severity Medium" in error for error in errors), errors)

    def test_low_only_requires_approve(self) -> None:
        errors = self._errors(verdict="CHANGES REQUESTED")
        self.assertTrue(any("inconsistent with worst severity Low (expected APPROVE)" in error for error in errors), errors)

    def test_rationale_is_required(self) -> None:
        for rationale in (None, "  ", 42):
            with self.subTest(rationale=rationale):
                errors = self._errors(rationale=rationale)
                self.assertTrue(any("rationale must be non-empty text" in error for error in errors), errors)

    def test_markers_must_be_known_flag_strings(self) -> None:
        self.assertTrue(any("markers must be an array of strings" in error for error in self._errors(markers=[1])))
        self.assertTrue(any("unknown marker 'NotAFlag'" in error for error in self._errors(markers=["NotAFlag"])))
        self.assertEqual([], self._errors(markers=["EFCore"]))

    def test_unknown_field_is_reported(self) -> None:
        errors = self._errors(severity=["Critical"])
        self.assertTrue(any("unknown field 'severity'" in error for error in errors), errors)

    def test_may_rule_is_never_expected(self) -> None:
        self.guideline_path.write_text(self.guideline_text + "\n- **TECH-90** · MAY · Low — test-only permitted practice.\n", encoding="utf-8")
        errors = self._errors(rule_ids=["TECH-90"])
        self.assertTrue(any("'TECH-90' is a MAY rule and is never a finding" in error for error in errors), errors)

    def test_profile_overrides_and_family_applicability_are_respected(self) -> None:
        # ASY-06 is SHOULD · Low by default but MUST in Library, so Medium is not a SHOULD-ceiling breach there.
        self.assertFalse(any("SHOULD ceiling" in error for error in self._errors(rule_ids=["ASY-06"], severities=["Medium"], verdict="APPROVE WITH COMMENTS")))
        self.assertTrue(any("ceiling" in error for error in self._errors(profile="UI", rule_ids=["ASY-06"], severities=["Medium"], verdict="APPROVE WITH COMMENTS")))
        self.assertTrue(any("'ASY-06' is never a finding in profile WebApi" in error for error in self._errors(profile="WebApi", rule_ids=["ASY-06"])))
        self.assertTrue(any("'LIB-01' is not applicable to profile WebApi" in error for error in self._errors(profile="WebApi", rule_ids=["LIB-01"], severities=["Low"])))
        self.assertTrue(any("'MSG-01' requires the Messaging marker" in error for error in self._errors(profile="Worker", rule_ids=["MSG-01"], severities=["Low"])))
        self.assertFalse(any("requires the" in error for error in self._errors(profile="Worker", markers=["Messaging"], rule_ids=["MSG-01"], severities=["Low"])))


if __name__ == "__main__":
    unittest.main()
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.guideline import load_guideline, parse_guideline


class GuidelineTests(unittest.TestCase):
    def test_loads_authoritative_rule_ids_and_matrix(self) -> None:
        guideline = load_guideline(ROOT)
        self.assertIn("TECH-01", guideline.ids)
        self.assertIn("TECH-06", guideline.ids)
        self.assertNotIn("TECH-99", guideline.ids)
        self.assertIn("TECH", guideline.family_matrix)

    def test_detects_additions_and_deprecated_rules(self) -> None:
        parsed = parse_guideline("- **ABC-01** · MUST · Low ⁺ — added\n- **ABC-02** † — retired\n")
        self.assertEqual(frozenset({"ABC-01"}), parsed.additions)
        self.assertEqual(frozenset({"ABC-02"}), parsed.deprecated)

    def test_parses_level_default_severity_and_profile_overrides(self) -> None:
        guideline = load_guideline(ROOT)
        tech06 = guideline.rules["TECH-06"]
        self.assertEqual(("SHOULD", "Low", None), (tech06.level, tech06.severity, tech06.profile_line))
        self.assertEqual(guideline.ids, frozenset(guideline.rules))
        self.assertEqual(frozenset({"ASY-03", "ASY-06"}), guideline.profile_overrides)
        asy06 = guideline.rules["ASY-06"]
        self.assertEqual(("SHOULD", "Low"), (asy06.level, asy06.severity))
        self.assertEqual(("MUST", "Low", True), tuple(vars(asy06.effective("Library")).values()))
        self.assertEqual(("MUST", "Medium", True), tuple(vars(asy06.effective("Legacy")).values()))
        self.assertFalse(asy06.effective("WebApi").finding)
        self.assertEqual("Critical", guideline.rules["ASY-03"].effective("UI").severity)
        self.assertEqual("High", guideline.rules["ASY-03"].effective("WebApi").severity)
        self.assertIsNotNone(guideline.rules["SEC-08"].profile_line)
        self.assertEqual("●", guideline.applicability["LIB"]["Library"])
        self.assertEqual("—", guideline.applicability["LIB"]["WebApi"])
        self.assertEqual(frozenset({"MSG"}), guideline.flags["Messaging"])
        self.assertIn("EFCore", guideline.flags)

    def test_deprecated_rule_without_level_and_may_rule_are_parsed(self) -> None:
        parsed = parse_guideline("- **ABC-01** · MAY · Low — optional\n- **ABC-02** † — retired\n  Profile: `Library` → MUST · High.\n")
        self.assertEqual(("MAY", "Low"), (parsed.rules["ABC-01"].level, parsed.rules["ABC-01"].severity))
        self.assertEqual((None, None, True), (parsed.rules["ABC-02"].level, parsed.rules["ABC-02"].severity, parsed.rules["ABC-02"].deprecated))
        self.assertEqual("High", parsed.rules["ABC-02"].effective("Library").severity)
        self.assertIsNone(parsed.rules["ABC-01"].profile_line)

    def test_review_fixture_uses_a_real_active_rule_and_verdict(self) -> None:
        guideline = load_guideline(ROOT)
        fixture = ROOT / "evals" / "review-fixtures" / "public-null.expected.json"
        self.assertTrue(fixture.with_name("public-null.patch").is_file())
        data = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertEqual({"profile", "markers", "rule_ids", "severities", "verdict", "rationale"}, set(data))
        self.assertEqual("Library", data["profile"])
        self.assertEqual([], data["markers"])
        self.assertEqual(["TECH-06"], data["rule_ids"])
        self.assertEqual(["Low"], data["severities"])
        self.assertEqual("APPROVE", data["verdict"])
        self.assertIn("TECH-06", data["rationale"])
        rule = guideline.rules["TECH-06"]
        self.assertNotIn("TECH-06", guideline.deprecated)
        self.assertEqual(("SHOULD", "Low"), (rule.effective(data["profile"]).level, rule.effective(data["profile"]).severity))
        self.assertEqual("●", guideline.applicability["TECH"][data["profile"]])

    def test_invalid_finding_example_is_not_treated_as_a_valid_rule(self) -> None:
        guideline = load_guideline(ROOT)
        example = (ROOT / "skills" / "dotnet-code-review" / "references" / "review-examples.md").read_text(encoding="utf-8")
        self.assertIn("NAM-99", example)
        self.assertNotIn("NAM-99", guideline.ids)


if __name__ == "__main__":
    unittest.main()
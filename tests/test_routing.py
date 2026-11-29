from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.routing import route


class RoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.routes = json.loads((ROOT / "evals" / "routes.json").read_text(encoding="utf-8"))
        cls.cases = [json.loads(line) for line in (ROOT / "evals" / "routing-cases.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_reference_router_satisfies_all_contract_cases(self) -> None:
        failures = []
        for case in self.cases:
            actual = set(route(case["prompt"], self.routes))
            expected = set(case["expected"])
            acceptable = set(case.get("acceptable", []))
            forbidden = set(case["forbidden"])
            if not expected <= actual or forbidden & actual or actual - expected - acceptable:
                failures.append(f"{case['id']}: expected={sorted(expected)} actual={sorted(actual)} forbidden={sorted(forbidden)}")
        self.assertEqual([], failures)

    def test_explicit_skill_request_wins_over_incidental_domain_signal(self) -> None:
        actual = route("Use csharp-best-practices to explain this, although the text mentions an EF Core query.", self.routes)
        self.assertEqual(["csharp-best-practices"], actual)

    def test_negated_skill_is_not_explicitly_requested(self) -> None:
        actual = route("Do not use security-audit; use dotnet-code-review to review this .NET diff against the supplied guideline", self.routes)
        self.assertEqual(["dotnet-code-review"], actual)

    def test_negated_skill_is_excluded_from_scored_routing(self) -> None:
        for prompt in (
            "Do not use security-audit; review this .NET diff against the supplied guideline.",
            "Don\u2019t use the security-audit skill; review this .NET diff against the supplied guideline.",
            "Review this .NET diff against the supplied guideline without the security-audit skill.",
            "Review this .NET diff against the supplied guideline without security audit.",
            "Never activate security audit here; review this .NET diff against the supplied guideline.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(["dotnet-code-review"], route(prompt, self.routes))

    def test_positive_request_outside_negated_span_still_wins(self) -> None:
        actual = route("Don't use security-audit for the first pass; afterwards use security-audit to assess the authorization boundary.", self.routes)
        self.assertEqual(["security-audit"], actual)

    def test_unrelated_prompt_routes_to_no_skill(self) -> None:
        self.assertEqual([], route("What is the capital of Portugal?", self.routes))


if __name__ == "__main__":
    unittest.main()
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.routing import route


def routes(*entries: tuple[str, list[str]]) -> dict[str, object]:
    return {"skills": {name: {"signals": signals} for name, signals in entries}}


# Each phrase signal scores 2; a single-word signal scores 1 and is below the co-activation threshold.
FOUR_CANDIDATES = routes(
    ("alpha-skill", ["alpha phrase"]),
    ("beta-skill", ["beta phrase"]),
    ("gamma-skill", ["gamma phrase"]),
    ("zeta-skill", ["alpha phrase", "beta phrase", "gamma phrase", "delta phrase"]),
)
PROMPT = "alpha phrase, beta phrase, gamma phrase and delta phrase"


class RoutingSelectionTests(unittest.TestCase):
    def test_highest_score_is_selected_even_when_its_name_sorts_last(self) -> None:
        # Regression: candidates were sorted by name and truncated, so zeta-skill (score 8) was dropped.
        self.assertEqual(["zeta-skill", "alpha-skill", "beta-skill"], route(PROMPT, FOUR_CANDIDATES))

    def test_equal_scores_break_ties_by_name(self) -> None:
        tied = routes(
            ("delta-skill", ["delta phrase"]),
            ("charlie-skill", ["charlie phrase"]),
            ("bravo-skill", ["bravo phrase"]),
            ("alpha-skill", ["alpha phrase"]),
        )
        prompt = "delta phrase charlie phrase bravo phrase alpha phrase"
        self.assertEqual(["alpha-skill", "bravo-skill", "charlie-skill"], route(prompt, tied))

    def test_selection_is_stable_across_runs_and_route_order(self) -> None:
        reordered = {"skills": dict(reversed(list(FOUR_CANDIDATES["skills"].items())))}
        first = route(PROMPT, FOUR_CANDIDATES)
        for _ in range(5):
            self.assertEqual(first, route(PROMPT, FOUR_CANDIDATES))
            self.assertEqual(first, route(PROMPT, reordered))

    def test_limit_and_threshold_are_unchanged(self) -> None:
        self.assertEqual(3, len(route(PROMPT, FOUR_CANDIDATES)))
        self.assertEqual(["zeta-skill"], route(PROMPT, FOUR_CANDIDATES, max_skills=1))
        weak = routes(("word-skill", ["word"]), ("phrase-skill", ["exact phrase"]))
        # A single-word match (score 1) never co-activates.
        self.assertEqual(["phrase-skill"], route("word and exact phrase", weak))
        self.assertEqual([], route("only word here", weak))

    def test_no_matching_candidate_returns_empty_list(self) -> None:
        self.assertEqual([], route("nothing relevant", FOUR_CANDIDATES))


if __name__ == "__main__":
    unittest.main()

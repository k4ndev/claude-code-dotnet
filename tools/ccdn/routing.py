"""Deterministic, explainable reference router; not a model-behavior simulator."""

from __future__ import annotations

import re
from collections.abc import Mapping


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#.]+", text.lower()))


_NEGATION = r"\b(?:do\s+not|don['\u2019]t|never|avoid|without|not)\s+"
_VERB = r"(?:use|using|select|selecting|activate|activating|invoke|invoking|run|running)"


def route(prompt: str, routes: Mapping[str, object], max_skills: int = 3) -> list[str]:
    skills = routes["skills"]
    assert isinstance(skills, dict)
    # Negated mentions ("do not use X") never activate X: strip them before
    # explicit matching and scoring, and exclude negated skills from scores.
    negated = {name for name in skills if _negation_pattern(name).search(prompt)}
    positive = prompt
    for name in negated:
        positive = _negation_pattern(name).sub(" ", positive)
    explicit = [name for name in skills if _explicitly_requested(positive, name)]
    if explicit:
        return sorted(explicit[:max_skills])

    lower = positive.lower()
    original = prompt.lower()
    terms = _terms(positive)
    scores: list[tuple[int, str]] = []
    for name, metadata in skills.items():
        if not isinstance(metadata, dict):
            continue
        aliases = {name.replace("-", " ").lower(), name.lower()}
        aliases.update(str(x).lower() for x in metadata.get("signals", []))
        anti = [str(x).lower() for x in metadata.get("anti_signals", [])]
        if name in negated or any(signal and signal in original for signal in anti):
            continue
        score = 0
        for signal in aliases:
            if not signal:
                continue
            if " " in signal or any(c in signal for c in ".#+"):
                if signal in lower:
                    score += 3 if signal in {name.lower(), name.replace("-", " ")} else 2
            elif signal in terms:
                score += 1
        if score:
            scores.append((score, name))
    if not scores:
        return []

    # Every current route signal is a specific phrase. Co-activate only skills
    # with at least one such signal; never fill the limit with weaker matches.
    # Rank by descending score so truncation keeps the strongest matches; equal
    # scores keep a stable name order.
    ranked = sorted((item for item in scores if item[0] >= 2), key=lambda item: (-item[0], item[1]))
    return [name for _, name in ranked[:max_skills]]


def _name_pattern(name: str) -> str:
    return re.escape(name).replace(r"\-", r"[-\s]+")


def _negation_pattern(name: str) -> re.Pattern[str]:
    return re.compile(rf"{_NEGATION}(?:{_VERB}\s+)?(?:the\s+)?(?:skill\s+)?{_name_pattern(name)}\b", re.IGNORECASE)


def _explicitly_requested(prompt: str, name: str) -> bool:
    words = _name_pattern(name)
    return bool(re.search(rf"\b(?:use|select|activate|invoke|run)\s+(?:the\s+)?(?:skill\s+)?{words}\b", prompt, re.IGNORECASE))
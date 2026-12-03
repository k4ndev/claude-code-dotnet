"""Offline adapter and scoring tests: fake transports, a local HTTP server and recorded fixtures only.

None of these tests sends a request to a paid API, and none of them is evidence of model quality.
"""

from __future__ import annotations

import argparse
import datetime as dt
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.guideline import load_guideline
from ccdn.model_client import AnthropicClient, BudgetExceeded, ModelError, ModelResponse
from ccdn.model_eval import (
    CATEGORIES, ExpectedFinding, Finding, MalformedOutput, QualityCase, load_quality_cases, parse_findings, parse_routing,
    quality_prompts, run_quality, run_routing, score_quality, skill_descriptions,
)
from ccdn.model_runner import recording, write_report

FAKE_KEY = "sk-test-fake-key-0000"


def ok_body(text: str, input_tokens: int = 11, output_tokens: int = 7) -> bytes:
    return json.dumps({
        "type": "message", "model": "fake-model-1", "stop_reason": "end_turn",
        "content": [{"type": "text", "text": text}], "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
    }).encode("utf-8")


class ScriptedTransport:
    """Returns (or raises) scripted results in order and records every request."""

    def __init__(self, *results: object) -> None:
        self.results = list(results)
        self.calls: list[tuple[str, dict[str, str], dict[str, object], float]] = []

    def __call__(self, url: str, headers: dict[str, str], body: bytes, timeout: float) -> tuple[int, dict[str, str], bytes]:
        self.calls.append((url, headers, json.loads(body), timeout))
        result = self.results.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result  # type: ignore[return-value]


def client(transport: ScriptedTransport, **kwargs: object) -> tuple[AnthropicClient, list[float]]:
    sleeps: list[float] = []
    options = {"max_retries": 2, "max_requests": 10, **kwargs}
    return AnthropicClient(FAKE_KEY, "fake-model-1", transport=transport, sleep=sleeps.append, **options), sleeps  # type: ignore[arg-type]


class ReportNamingTests(unittest.TestCase):
    def test_dotted_model_keeps_full_id_and_timestamp(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            args = argparse.Namespace(report_dir=Path(directory), replay=None, model="model-4.5")
            times = [dt.datetime(2026, 12, 4, 1, 15, second, tzinfo=dt.timezone.utc) for second in (0, 1)]
            with patch("ccdn.model_runner.dt.datetime") as clock:
                clock.now.side_effect = times
                first = write_report(ROOT, args, "quality", {"run": 1}, ["first"])
                second = write_report(ROOT, args, "quality", {"run": 2}, ["second"])

            for path, stamp, run, text in [(first, "011500", 1, "first"), (second, "011501", 2, "second")]:
                self.assertEqual(f"quality-model-4.5-20261204T{stamp}Z.md", path.name)
                self.assertEqual(text + "\n", path.read_text(encoding="utf-8"))
                self.assertEqual({"run": run}, json.loads(path.with_suffix(".json").read_text(encoding="utf-8")))


class AnthropicClientTests(unittest.TestCase):
    def test_success_sends_identical_parameters_and_reads_usage(self) -> None:
        transport = ScriptedTransport((200, {}, ok_body('{"skills": []}')))
        model, _ = client(transport, timeout=12.5)
        response = model.complete(system="sys", user="usr", max_tokens=64, temperature=0.0)
        url, headers, body, timeout = transport.calls[0]
        self.assertTrue(url.endswith("/v1/messages"))
        self.assertEqual(FAKE_KEY, headers["x-api-key"])
        self.assertEqual({"model": "fake-model-1", "max_tokens": 64, "temperature": 0.0, "system": "sys",
                          "messages": [{"role": "user", "content": "usr"}]}, body)
        self.assertEqual(12.5, timeout)
        self.assertEqual(('{"skills": []}', 11, 7, 1), (response.text, response.input_tokens, response.output_tokens, response.attempts))

    def test_rate_limit_honours_retry_after_then_succeeds(self) -> None:
        transport = ScriptedTransport((429, {"retry-after": "3"}, b'{"type":"error","error":{"type":"rate_limit_error","message":"slow down"}}'),
                                      (200, {}, ok_body("{}")))
        model, sleeps = client(transport)
        self.assertEqual(2, model.complete(system="s", user="u", max_tokens=8).attempts)
        self.assertEqual([3.0], sleeps)

    def test_retry_after_is_capped(self) -> None:
        transport = ScriptedTransport((503, {"retry-after": "3600"}, b"{}"), (200, {}, ok_body("{}")))
        model, sleeps = client(transport, max_backoff=5.0)
        model.complete(system="s", user="u", max_tokens=8)
        self.assertEqual([5.0], sleeps)

    def test_transient_errors_stop_after_bounded_retries(self) -> None:
        transport = ScriptedTransport(*[(529, {}, b'{"type":"error","error":{"type":"overloaded_error","message":"busy"}}')] * 3)
        model, sleeps = client(transport, max_retries=2)
        with self.assertRaises(ModelError) as raised:
            model.complete(system="s", user="u", max_tokens=8)
        self.assertEqual(529, raised.exception.status)
        self.assertEqual(3, len(transport.calls))
        self.assertEqual(2, len(sleeps))

    def test_client_errors_are_not_retried_and_never_reveal_the_key(self) -> None:
        body = json.dumps({"type": "error", "error": {"type": "authentication_error", "message": f"invalid x-api-key {FAKE_KEY}"}}).encode()
        transport = ScriptedTransport((401, {}, body))
        model, sleeps = client(transport)
        with self.assertRaises(ModelError) as raised:
            model.complete(system="s", user="u", max_tokens=8)
        self.assertEqual(1, len(transport.calls))
        self.assertEqual([], sleeps)
        self.assertIn("authentication_error", str(raised.exception))
        self.assertNotIn(FAKE_KEY, str(raised.exception))
        self.assertIn("[REDACTED]", str(raised.exception))

    def test_network_timeout_is_retried_and_budget_is_a_hard_limit(self) -> None:
        transport = ScriptedTransport(TimeoutError("timed out"), TimeoutError("timed out"), TimeoutError("timed out"))
        model, _ = client(transport, max_retries=5, max_requests=2)
        with self.assertRaises(BudgetExceeded):
            model.complete(system="s", user="u", max_tokens=8)
        self.assertEqual(2, len(transport.calls), "no request may be sent beyond the budget")
        with self.assertRaises(BudgetExceeded):
            model.complete(system="s", user="u", max_tokens=8)
        self.assertEqual(2, len(transport.calls))

    def test_malformed_success_body_is_an_error(self) -> None:
        for body in (b"<html>gateway</html>", b'{"no_content": true}', b'{"content": 5}'):
            with self.subTest(body=body):
                model, _ = client(ScriptedTransport((200, {}, body)))
                with self.assertRaisesRegex(ModelError, "malformed API response"):
                    model.complete(system="s", user="u", max_tokens=8)

    def test_invalid_configuration_is_rejected(self) -> None:
        for kwargs in ({"timeout": 0}, {"max_retries": -1}, {"max_requests": 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                AnthropicClient(FAKE_KEY, "m", **kwargs)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            AnthropicClient("", "m")

    def test_recording_never_writes_the_key(self) -> None:
        transport = ScriptedTransport((200, {}, ok_body('{"findings": []}')))
        model, _ = client(transport)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "record.jsonl"
            complete = recording(lambda key, system, user: model.complete(system=system, user=user, max_tokens=8), path)
            complete("case|baseline", "s", "u")
            text = path.read_text(encoding="utf-8")
        self.assertIn('"key": "case|baseline"', text)
        self.assertNotIn(FAKE_KEY, text)


class _Handler(http.server.BaseHTTPRequestHandler):
    script: list[tuple[int, dict[str, str], bytes, float]] = []
    seen: list[dict[str, str]] = []

    def do_POST(self) -> None:  # noqa: N802 - http.server API
        self.rfile.read(int(self.headers.get("content-length", "0")))
        type(self).seen.append({key.lower(): value for key, value in self.headers.items()})
        status, headers, body, delay = type(self).script.pop(0)
        time.sleep(delay)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *_: object) -> None:
        pass


class LocalHttpServerTests(unittest.TestCase):
    """Exercises the real urllib transport against 127.0.0.1; no external network."""

    def setUp(self) -> None:
        _Handler.script, _Handler.seen = [], []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def test_http_error_then_success_over_real_sockets(self) -> None:
        _Handler.script = [(503, {"retry-after": "0"}, b'{"type":"error","error":{"type":"api_error","message":"x"}}', 0.0),
                           (200, {"content-type": "application/json"}, ok_body('{"skills": ["efcore-patterns"]}'), 0.0)]
        model = AnthropicClient(FAKE_KEY, "fake-model-1", base_url=self.base_url, timeout=5, sleep=lambda _: None)
        response = model.complete(system="s", user="u", max_tokens=8)
        self.assertEqual('{"skills": ["efcore-patterns"]}', response.text)
        self.assertEqual(2, response.attempts)
        self.assertEqual("2023-06-01", _Handler.seen[0]["anthropic-version"])

    def test_slow_server_hits_the_timeout(self) -> None:
        _Handler.script = [(200, {}, ok_body("{}"), 1.5)]
        model = AnthropicClient(FAKE_KEY, "fake-model-1", base_url=self.base_url, timeout=0.3, max_retries=0, sleep=lambda _: None)
        with self.assertRaisesRegex(ModelError, "network error"):
            model.complete(system="s", user="u", max_tokens=8)


class OutputParsingTests(unittest.TestCase):
    def test_findings_accept_plain_or_fenced_json(self) -> None:
        payload = '{"findings": [{"category": "sql-injection", "line": 5, "rule_ids": ["SEC-05"], "summary": "rm -rf / is just text"}]}'
        for text in (payload, f"```json\n{payload}\n```"):
            with self.subTest(text=text[:10]):
                self.assertEqual([Finding("sql-injection", 5, ("SEC-05",), "rm -rf / is just text")], parse_findings(text))

    def test_malformed_findings_are_rejected(self) -> None:
        for text in ("Here are my findings: none", "[]", '{"findings": {}}', '{"findings": [{"category": "made-up", "line": 1}]}',
                     '{"findings": [{"category": "other", "line": true}]}', '{"findings": [{"category": "other", "line": 0}]}',
                     '{"findings": [{"category": "other", "line": 2, "rule_ids": "SEC-05"}]}', '{"findings": []} trailing'):
            with self.subTest(text=text), self.assertRaises(MalformedOutput):
                parse_findings(text)

    def test_routing_output_limits_and_unknown_names(self) -> None:
        known = {"efcore-patterns", "security-audit"}
        self.assertEqual((["efcore-patterns"], ["made-up-skill"]), parse_routing('{"skills": ["efcore-patterns", "made-up-skill"]}', known))
        with self.assertRaises(MalformedOutput):
            parse_routing('{"skills": ["a", "b", "c", "d"]}', known)
        with self.assertRaises(MalformedOutput):
            parse_routing('{"skill": "efcore-patterns"}', known)


CASE = QualityCase("c1", "dotnet-code-review", "defect", "t", "ctx", "a\nb\nc\nd\ne\nf\ng\nh\ni\nj",
                   (ExpectedFinding("async-void", 3, ("ASY-02",)), ExpectedFinding("sync-over-async", 8, ("ASY-03",))),
                   (ExpectedFinding("missing-cancellation", 9),))
VALID = frozenset({"ASY-02", "ASY-03", "ERR-02"})


class ScoringTests(unittest.TestCase):
    def test_matching_uses_category_and_line_window(self) -> None:
        score = score_quality(CASE, [Finding("async-void", 5, ("ASY-02",), ""), Finding("sync-over-async", 1, (), "")], VALID)
        self.assertEqual((1, 1, 1), (score.tp, score.fp, score.fn))

    def test_acceptable_findings_are_neither_tp_nor_fp(self) -> None:
        score = score_quality(CASE, [Finding("missing-cancellation", 9, (), "")], VALID)
        self.assertEqual((0, 0, 2, 1), (score.tp, score.fp, score.fn, score.ignored_acceptable))

    def test_duplicate_reports_of_one_issue_count_once(self) -> None:
        score = score_quality(CASE, [Finding("async-void", 3, (), ""), Finding("async-void", 3, (), "")], VALID)
        self.assertEqual((1, 1), (score.tp, score.fp))

    def test_fabricated_and_misattributed_rule_ids(self) -> None:
        score = score_quality(CASE, [Finding("async-void", 3, ("ASY-99", "ERR-02"), ""), Finding("other", 10, ("XYZ-01",), "")], VALID)
        self.assertEqual(["ASY-99", "XYZ-01"], score.fabricated_rule_ids)
        self.assertEqual(["ERR-02"], score.misattributed_rule_ids)

    def test_real_case_file_is_valid_and_balanced(self) -> None:
        cases = load_quality_cases(ROOT / "evals" / "model" / "quality-cases.jsonl", skill_descriptions(ROOT))
        by_skill: dict[str, set[str]] = {}
        for case in cases:
            by_skill.setdefault(case.skill, set()).add(case.kind)
        self.assertEqual({"security-audit", "efcore-patterns", "dotnet-code-review"}, set(by_skill))
        self.assertTrue(all(kinds == {"defect", "control"} for kinds in by_skill.values()), by_skill)
        guideline = load_guideline(ROOT)
        for case in cases:
            for expected in case.expected:
                self.assertIn(expected.category, CATEGORIES)
                self.assertLessEqual(set(expected.rule_ids), set(guideline.ids - guideline.deprecated), case.id)

    def test_ambiguous_anchor_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "cases.jsonl"
            path.write_text(json.dumps({"id": "x", "skill": "efcore-patterns", "kind": "defect", "title": "t", "context": "c",
                                        "code": "var a = 1;\nvar a = 1;", "expected": [{"category": "unbounded-query", "anchor": "var a"}]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must match exactly one line"):
                load_quality_cases(path, {"efcore-patterns"})

    def test_conditions_differ_only_by_skill_context(self) -> None:
        case = load_quality_cases(ROOT / "evals" / "model" / "quality-cases.jsonl", skill_descriptions(ROOT))[0]
        base_system, base_user = quality_prompts(case, "baseline", ROOT)
        skill_system, skill_user = quality_prompts(case, "skill", ROOT)
        self.assertEqual(base_user, skill_user)
        self.assertTrue(skill_system.startswith(base_system))
        self.assertIn('<skill name="security-audit">', skill_system)
        self.assertNotIn("<skill", base_system)


def fake_complete(responses: dict[str, str]):
    def complete(key: str, system: str, user: str) -> ModelResponse:
        if key not in responses:
            raise ModelError(f"no recorded response for {key}")
        return ModelResponse(responses[key], "fixture", "end_turn", 10, 5, 0.01, 1)
    return complete


class FixtureRunTests(unittest.TestCase):
    """End-to-end scoring over fixture responses (adapter/scoring check, not a quality result)."""

    def setUp(self) -> None:
        self.cases = load_quality_cases(ROOT / "evals" / "model" / "quality-cases.jsonl", skill_descriptions(ROOT))
        guideline = load_guideline(ROOT)
        self.valid = frozenset(guideline.ids - guideline.deprecated)

    def test_metrics_errors_and_malformed_outputs_are_reported_separately(self) -> None:
        sqli = next(case for case in self.cases if case.id == "sec-sqli-idor")
        control = next(case for case in self.cases if case.id == "sec-control-tenant-query")
        payment = next(case for case in self.cases if case.id == "sec-secret-pii-log")
        responses = {
            "sec-sqli-idor|skill": json.dumps({"findings": [{"category": "sql-injection", "line": 5, "rule_ids": ["SEC-05"]}]}),
            "sec-control-tenant-query|skill": json.dumps({"findings": [{"category": "missing-cancellation", "line": 3, "rule_ids": ["SEC-99"]}]}),
            "sec-secret-pii-log|skill": "I found a hard-coded key.",
        }
        result = run_quality([sqli, control, payment], ["skill"], ROOT, fake_complete(responses), self.valid)["skill"]
        self.assertEqual((1, 1, 1), (result["tp"], result["fp"], result["fn"]))
        self.assertEqual(0.5, result["precision"])
        self.assertEqual(0.5, result["recall"])
        self.assertEqual(1, result["controls_with_false_alarm"])
        self.assertEqual(["SEC-99"], result["fabricated_rule_ids"])
        self.assertEqual(1, result["totals"]["malformed"])
        self.assertEqual(2, result["scored"])

    def test_missing_response_is_an_error_not_a_score(self) -> None:
        result = run_quality(self.cases[:1], ["baseline"], ROOT, fake_complete({}), self.valid)["baseline"]
        self.assertEqual((0, 1, None, None), (result["scored"], result["totals"]["errors"], result["precision"], result["recall"]))

    def test_routing_scores_like_the_contract(self) -> None:
        cases = [{"id": "a", "category": "positive", "prompt": "p", "expected": ["efcore-patterns"], "forbidden": ["security-audit"]},
                 {"id": "b", "category": "negative", "prompt": "q", "expected": [], "forbidden": []}]
        descriptions = {"efcore-patterns": "EF", "security-audit": "Sec"}
        result = run_routing(cases, descriptions, fake_complete({"a": '{"skills": ["efcore-patterns", "security-audit"]}', "b": '{"skills": []}'}))
        self.assertEqual((1, 0.5, 1.0), (result["passed"], result["accuracy"], result["expected_skill_coverage"]))


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        environment = {key: value for key, value in os.environ.items() if key != "ANTHROPIC_API_KEY"}
        environment.update(env or {})
        return subprocess.run([sys.executable, "-B", *args], cwd=ROOT, env=environment, capture_output=True, text=True, timeout=120, check=False)

    def test_paid_runs_require_key_model_confirmation_and_budget(self) -> None:
        for args, env in (
            ([], {}),
            (["--model", "m", "--confirm-paid", "--max-requests", "50"], {}),
            (["--model", "m", "--max-requests", "50"], {"ANTHROPIC_API_KEY": FAKE_KEY}),
            (["--model", "m", "--confirm-paid", "--max-requests", "3"], {"ANTHROPIC_API_KEY": FAKE_KEY}),
        ):
            with self.subTest(args=args, key=bool(env)):
                completed = self.run_cli("evals/run_quality_eval.py", *args, env=env)
                self.assertEqual(2, completed.returncode, completed.stdout + completed.stderr)
                self.assertIn("not executed", completed.stdout)
                self.assertNotIn(FAKE_KEY, completed.stdout + completed.stderr)

    def test_replay_writes_a_report_labelled_as_replay(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            replay = Path(temporary) / "replay.jsonl"
            replay.write_text(json.dumps({"key": "ef-client-side-paging|baseline", "text": json.dumps(
                {"findings": [{"category": "unbounded-query", "line": 3, "rule_ids": []}]}), "input_tokens": 100, "output_tokens": 20}) + "\n", encoding="utf-8")
            completed = self.run_cli("evals/run_quality_eval.py", "--replay", str(replay), "--conditions", "baseline", "--skills", "efcore-patterns",
                                     "--report-dir", temporary, "--input-price-per-mtok", "1", "--output-price-per-mtok", "2", "--price-source", "test fixture")
            self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
            self.assertIn("REPLAY", completed.stdout)
            report = next(Path(temporary).glob("quality-replay-*.md")).read_text(encoding="utf-8")
            self.assertIn("REPLAY of recorded or fixture responses", report)
            self.assertIn("| baseline | 1/3 |", report)
            self.assertIn("prices from test fixture", report)
            data = json.loads(next(Path(temporary).glob("quality-replay-*.json")).read_text(encoding="utf-8"))
            self.assertEqual(2, data["results"]["baseline"]["totals"]["errors"])

    def test_claude_cli_backend_is_explicitly_unsupported(self) -> None:
        completed = self.run_cli("evals/run_routing_eval.py", "--backend", "claude-cli")
        self.assertEqual(2, completed.returncode)
        self.assertIn("not supported", completed.stdout)


if __name__ == "__main__":
    unittest.main()

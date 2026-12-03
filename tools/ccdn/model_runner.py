"""Shared command-line plumbing for opt-in model evaluations: paid-call guard, replay, recording and reports."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
from collections.abc import Callable
from pathlib import Path

from .model_client import AnthropicClient, ModelError, ModelResponse
from .model_eval import Complete, RunTotals, estimate_cost

NOT_EXECUTED = 2
DEFAULT_REPORT_DIR = Path("evals") / "reports" / "model"


def add_model_arguments(parser: argparse.ArgumentParser) -> None:
    group = parser.add_argument_group("model backend (paid, opt-in)")
    group.add_argument("--model", help="exact Anthropic model identifier to call (required for real runs)")
    group.add_argument("--confirm-paid", action="store_true", help="confirm that real, billable API requests may be sent")
    group.add_argument("--max-requests", type=int, help="hard limit on API requests including retries (required for real runs)")
    group.add_argument("--temperature", type=float, default=0.0)
    group.add_argument("--max-tokens", type=int, default=1024)
    group.add_argument("--timeout", type=float, default=60.0, help="per-request timeout in seconds")
    group.add_argument("--max-retries", type=int, default=2, help="retries for transient failures (408/429/5xx/529, network)")
    group.add_argument("--limit", type=int, help="evaluate only the first N cases")
    group.add_argument("--dry-run", action="store_true", help="print the request plan and prompt sizes; send nothing")
    group.add_argument("--replay", type=Path, help="score recorded responses from a JSONL file instead of calling the API (offline)")
    group.add_argument("--record", type=Path, help="write raw responses to this JSONL file for manual review or replay")
    group.add_argument("--report-dir", type=Path, help="directory for JSON/Markdown reports (default evals/reports/model)")
    group.add_argument("--input-price-per-mtok", type=float, help="USD per million input tokens, for the cost estimate")
    group.add_argument("--output-price-per-mtok", type=float, help="USD per million output tokens, for the cost estimate")
    group.add_argument("--price-source", help="where the prices come from (URL and date); required for a cost estimate")


def guard(args: argparse.Namespace, planned_requests: int) -> str | None:
    """Return a 'not executed' reason, or None if a real run may proceed."""
    missing = []
    if not os.environ.get("ANTHROPIC_API_KEY"):
        missing.append("ANTHROPIC_API_KEY in the environment")
    if not args.model:
        missing.append("--model")
    if not args.confirm_paid:
        missing.append("--confirm-paid")
    if not args.max_requests:
        missing.append("--max-requests")
    if missing:
        return "requires " + ", ".join(missing)
    if planned_requests > args.max_requests:
        return f"the plan needs at least {planned_requests} requests, more than --max-requests {args.max_requests}"
    return None


def replay_complete(path: Path) -> Complete:
    recorded: dict[str, dict[str, object]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            recorded[str(item["key"])] = item

    def complete(key: str, system: str, user: str) -> ModelResponse:
        item = recorded.get(key)
        if item is None:
            raise ModelError(f"no recorded response for {key}")
        return ModelResponse(
            text=str(item.get("text", "")), model=str(item.get("model", "replay")), stop_reason=item.get("stop_reason"),  # type: ignore[arg-type]
            input_tokens=item.get("input_tokens"), output_tokens=item.get("output_tokens"),  # type: ignore[arg-type]
            latency_seconds=float(item.get("latency_seconds", 0.0)), attempts=0,
        )

    return complete


def client_complete(args: argparse.Namespace, *, client_factory: Callable[..., AnthropicClient] = AnthropicClient) -> tuple[Complete, AnthropicClient]:
    client = client_factory(
        os.environ["ANTHROPIC_API_KEY"], args.model, timeout=args.timeout, max_retries=args.max_retries, max_requests=args.max_requests,
    )

    def complete(key: str, system: str, user: str) -> ModelResponse:
        return client.complete(system=system, user=user, max_tokens=args.max_tokens, temperature=args.temperature)

    return complete, client


def recording(complete: Complete, path: Path | None) -> Complete:
    if path is None:
        return complete
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")

    def wrapped(key: str, system: str, user: str) -> ModelResponse:
        response = complete(key, system, user)
        with path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps({"key": key, "text": response.text, "model": response.model, "stop_reason": response.stop_reason,
                                     "input_tokens": response.input_tokens, "output_tokens": response.output_tokens,
                                     "latency_seconds": response.latency_seconds}) + "\n")
        return response

    return wrapped


def mode_label(args: argparse.Namespace) -> str:
    if args.replay:
        return "REPLAY of recorded or fixture responses: offline scoring check, not a new model-quality result"
    return "REAL MODEL RUN: responses from the live API"


def sum_totals(sections: list[dict[str, object]]) -> RunTotals:
    totals = RunTotals()
    for section in sections:
        data = section["totals"]
        assert isinstance(data, dict)
        totals.requests += int(data["requests"])
        totals.errors += int(data["errors"])
        totals.malformed += int(data["malformed"])
        totals.input_tokens += int(data["input_tokens"])
        totals.output_tokens += int(data["output_tokens"])
        totals.tokens_reported = totals.tokens_reported and bool(data["tokens_reported"])
        totals.latency_seconds = round(totals.latency_seconds + float(data["latency_seconds"]), 3)
    return totals


def write_report(root: Path, args: argparse.Namespace, name: str, report: dict[str, object], markdown: list[str]) -> Path:
    directory = (args.report_dir or root / DEFAULT_REPORT_DIR).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    label = "replay" if args.replay else re.sub(r"[^A-Za-z0-9.-]+", "-", args.model or "model")
    base = f"{name}-{label}-{stamp}"
    (directory / f"{base}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    markdown_path = directory / f"{base}.md"
    markdown_path.write_text("\n".join(markdown) + "\n", encoding="utf-8", newline="\n")
    return markdown_path


def header(args: argparse.Namespace, title: str, totals: RunTotals, fingerprints: dict[str, str], requested_model: str | None) -> tuple[dict[str, object], list[str]]:
    cost = estimate_cost(totals, args.input_price_per_mtok, args.output_price_per_mtok, args.price_source)
    meta = {
        "mode": mode_label(args),
        "requested_model": requested_model,
        "parameters": {"temperature": args.temperature, "max_tokens": args.max_tokens, "timeout_seconds": args.timeout, "max_retries": args.max_retries},
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "fingerprints": fingerprints,
        "totals": totals.__dict__,
        "cost": cost,
    }
    lines = [
        f"# {title}", "", f"Mode: {meta['mode']}", f"Requested model: {requested_model or 'n/a (replay)'}",
        f"Parameters: temperature={args.temperature}, max_tokens={args.max_tokens}, timeout={args.timeout}s, max_retries={args.max_retries}",
        f"Generated (UTC): {meta['generated_utc']}", f"Dataset/prompt fingerprints: {fingerprints}",
        f"Requests: {totals.requests}, errors: {totals.errors}, malformed outputs: {totals.malformed}, total latency: {totals.latency_seconds}s",
        f"Tokens: input {totals.input_tokens}, output {totals.output_tokens}" + ("" if totals.tokens_reported else " (incomplete: some responses reported no usage)"),
        f"Estimated cost: {cost['estimated_usd'] if cost['estimated_usd'] is not None else cost['note']}"
        + (f" (prices from {cost['price_source']})" if cost.get("price_source") else ""),
        "", "Scoring is structural (category, line window, rule-ID membership) and pre-registered; review false positives and misses manually before drawing conclusions.", "",
    ]
    return meta, lines

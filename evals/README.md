# Skill-routing evaluations

`routing-cases.jsonl` is the shared case dataset. It has 109 cases covering positive, negative, explicit requests (including negated skill mentions such as "do not use X"), ambiguous, multi-skill, boundary, and regression routing across all 21 skills. Each JSON object contains a stable `id`, natural-language `prompt`, `expected` skill list, skills that must not activate (`forbidden`), `category`, and `explanation`.

## Evaluation layers

1. **Deterministic routing contract** — `python evals/run_routing_eval.py --backend reference` exercises the explainable reference router from `tools/ccdn/routing.py`. It checks this dataset against a simple documented policy, not an LLM and not Claude Code's actual activation behavior.
2. **LLM-based evaluation (implemented, paid, opt-in)** — `--backend anthropic` sends the same prompts and skill descriptions to the Anthropic Messages API; `run_quality_eval.py` compares review quality with and without a skill. Results are labelled with model, parameters and dataset fingerprints and are never mixed with contract results.
3. **Real Claude Code integration** — requires Claude Code installed and a supported way to observe selected/loaded skills. Claude Code does not expose a repository-controlled deterministic priority engine or a stable skill-activation trace here; do not infer activation from answer text. `--backend claude-cli` exits 2 with "not supported"; nothing is claimed.

Run the reference evaluator from the project root. It writes `evals/reports/routing-latest.md` and exits nonzero when a case violates the contract. CI runs the same command. Reports are generated artifacts and should record the backend; model-based results must be reviewed before changing routing descriptions.

## Model-based evaluation

Only the Anthropic Messages API adapter (`tools/ccdn/model_client.py`, standard library only) is implemented. Other providers and the Claude Code CLI are not supported, and there is no hidden fallback: if a prerequisite is missing, the run prints `not executed: requires ...` and exits 2.

### Running

```bash
# Plan only: request count and approximate prompt size; no key needed, nothing sent.
python evals/run_quality_eval.py --dry-run
python evals/run_routing_eval.py --backend anthropic --dry-run

# Real, billable runs: key in the environment, exact model id, explicit confirmation and a hard request budget.
export ANTHROPIC_API_KEY=...            # never commit or log it
python evals/run_quality_eval.py --model <model-id> --confirm-paid --max-requests 30 \
  --record evals/reports/model/quality-responses.jsonl \
  --input-price-per-mtok <usd> --output-price-per-mtok <usd> --price-source "<pricing URL, date>"
python evals/run_routing_eval.py --backend anthropic --model <model-id> --confirm-paid --max-requests 130 --limit 109

# Offline re-scoring of recorded responses (labelled REPLAY, not a new quality result).
python evals/run_quality_eval.py --replay evals/reports/model/quality-responses.jsonl
```

- The budget `--max-requests` includes retries. A run whose minimum plan exceeds it is refused before any call. If the budget is exhausted mid-run, the remaining cases are reported as errors and no further request is sent.
- The skill condition of the quality evaluation is large: the `dotnet-code-review` cases include the supplied rulebook. Use `--dry-run` to see the prompt size before you approve the cost. `--skills`, `--conditions` and `--limit` reduce the run.
- Reports (JSON and Markdown) go to `evals/reports/model/`. That directory is ignored by Git and never packaged. Reports record the mode (real or replay), the requested model, temperature, `max_tokens`, timeout, retries, dataset and prompt fingerprints, request count, errors, malformed outputs, total latency and token usage.
- The cost is estimated only from the prices you pass together with `--price-source`; no prices are built in. If prices or usage are missing, the report says "not estimated".
- The manually started workflow `.github/workflows/model-eval.yml` runs the same commands with a repository secret and inputs for the model and request budget. It is never part of the standard CI.

### Adapter safety

- Each request has a finite timeout (`--timeout`).
- Retries (`--max-retries`, default 2) cover only network errors and HTTP 408, 429, 500, 502, 503, 504 and 529. They use jittered exponential backoff, and `Retry-After` is honoured up to a 30 s cap. Other 4xx responses fail immediately.
- Error messages are truncated, and the API key is redacted from them. Recorded responses never contain request headers.
- Model output is parsed only as JSON data and is never executed.
- A response that is not exactly one JSON object of the required shape (optionally inside a single `json` fence) counts as **malformed**. It is reported with its truncated raw text and is not scored.

### Quality dataset and pre-registered scoring

`evals/model/quality-cases.jsonl` holds 9 cases for `security-audit`, `efcore-patterns` and `dotnet-code-review`: 6 contain known defects (11 expected findings) and 3 are clean controls. Each expected finding has a category from the fixed taxonomy in `tools/ccdn/model_eval.py` (`CATEGORIES`), an anchor that must match exactly one code line, and, where the rulebook defines one, the acceptable active rule IDs. `acceptable` entries are legitimate secondary findings; they count as neither TP nor FP.

Both conditions use the same model, temperature (default 0), `max_tokens`, task instructions, output schema and user message. Only the skill condition adds `SKILL.md`, `examples.md` and, for `dotnet-code-review`, the supplied references to the system prompt.

These rules were fixed before any run:

- A predicted finding matches an expected finding if the category is the same and the line is within ±2 lines. Matching is one-to-one, in dataset order.
- Matched findings are TP and unmatched expected findings are FN. Unmatched predicted findings that are not `acceptable` are FP, and that includes every finding on a control.
- Precision = TP/(TP+FP) and recall = TP/(TP+FN). Both are `None` when the denominator is 0.
- A control has a false alarm if it gets at least one FP.
- A fabricated rule ID is any cited ID that is not an active (non-deprecated) ID in `skills/dotnet-code-review/references/guidline.en.md`. A misattributed rule ID is a real ID cited for a matched finding whose expected ID set is different.
- Routing accuracy is the contract pass rate over all cases, with the same expected/forbidden/acceptable logic as the reference backend; errors and malformed outputs count as failures. Expected-skill coverage is the fraction of expected skills selected.

This is structural agreement, not semantic correctness. A finding with the right category and line but a wrong explanation still counts as TP, and a valid problem outside the taxonomy (`other`) counts as FP.

### Manual review procedure

Before you report or act on a model result:

1. Open the JSON report and review every FP, FN and malformed row, with the recorded responses (`--record`) next to it.
2. For each FP, decide whether it is a real defect missing from the dataset, a duplicate, or wrong. For each TP, confirm that the summary describes the actual problem.
3. Record those decisions next to the report (reviewer, date, case id, decision, reason). Do not edit the generated report.
4. Change the dataset only in a separate commit, with a rationale, and re-run. Never tune expectations against a single run's output.

The offline tests in `tests/test_model_adapter.py` (fake transports, a local HTTP server, fixtures) prove adapter and scoring behaviour only. They are not evidence of model quality.

## Extending the dataset

Use realistic full prompts, not isolated keywords. Add a unique ID, expected/forbidden skills, category, and a concise routing rationale. Add negative cases when a signal risks over-activation, and boundary/multi-skill cases only when distinct responsibilities are actually requested. Keep cases independent of a single model's private reasoning.

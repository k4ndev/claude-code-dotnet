# Skill-routing evaluations

`routing-cases.jsonl` is the shared case dataset. It has 103 cases covering positive, negative, explicit requests (including negated skill mentions such as "do not use X"), ambiguous, multi-skill, boundary, and regression routing across all 20 skills. Each JSON object contains a stable `id`, natural-language `prompt`, `expected` skill list, skills that must not activate (`forbidden`), `category`, and `explanation`.

## Evaluation layers

1. **Deterministic routing contract** — `python evals/run_routing_eval.py --backend reference` exercises the explainable reference router from `tools/ccdn/routing.py`. It checks this dataset against a simple documented policy, not an LLM and not Claude Code's actual activation behavior.
2. **LLM-based routing evaluation** — reserved for an adapter that submits the same prompts and skill descriptions to an LLM, scores model selections against this contract, and records model/version/configuration. It must report model identity and failures and must not be conflated with contract checks.
3. **Real Claude Code integration** — requires Claude Code installed and a supported way to observe selected/loaded skills. Claude Code does not expose a repository-controlled deterministic priority engine or a stable skill-activation trace here; do not infer activation from answer text. This integration is not implemented or claimed as passing.

Run the reference evaluator from the project root. It writes `evals/reports/routing-latest.md` and exits nonzero when a case violates the contract. CI runs the same command. Reports are generated artifacts and should record the backend; model-based results must be reviewed before changing routing descriptions.

## Extending the dataset

Use realistic full prompts, not isolated keywords. Add a unique ID, expected/forbidden skills, category, and a concise routing rationale. Add negative cases when a signal risks over-activation, and boundary/multi-skill cases only when distinct responsibilities are actually requested. Keep cases independent of a single model's private reasoning.

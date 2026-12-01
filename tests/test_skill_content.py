from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"

CSHARP_FENCE = re.compile(r"^```(?:csharp|cs|c#)[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
# `FindAsync(id, token)` binds to `params object[] keyValues` and passes the token as a second key value.
FIND_ASYNC_TOKEN_AS_KEY = re.compile(
    r"\.FindAsync\(\s*[A-Za-z_][A-Za-z0-9_]*\s*,\s*(?:cancellationToken|ct|token|cancellation)\s*\)"
)
LIST_PACKAGE_COMMAND = re.compile(r"`(dotnet list package[^`]*)`")


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def csharp_blocks(text: str) -> list[str]:
    return CSHARP_FENCE.findall(text)


def section(markdown: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", markdown, re.MULTILINE | re.DOTALL)
    if not match:
        raise AssertionError(f"missing section: {heading}")
    return match.group(1)


class SkillContentRegressionTests(unittest.TestCase):
    def test_no_find_async_passes_cancellation_token_as_key_value(self) -> None:
        offenders = []
        for path in sorted(SKILLS.rglob("*.md")):
            for block in csharp_blocks(path.read_text(encoding="utf-8")):
                offenders.extend(f"{path.relative_to(ROOT)}: {m.group(0)}" for m in FIND_ASYNC_TOKEN_AS_KEY.finditer(block))
        self.assertEqual([], offenders)

    def test_insecure_tenant_example_uses_key_values_overload_and_stays_insecure(self) -> None:
        blocks = csharp_blocks(read("skills/security-audit/examples.md"))
        incorrect = blocks[0]
        self.assertRegex(incorrect, r"\.FindAsync\(\s*(?:new\s+object\[\]\s*\{\s*invoiceId\s*\}|\[\s*invoiceId\s*\])\s*,\s*cancellationToken\s*\)")
        # The "Incorrect" sample must still demonstrate the missing ownership check.
        self.assertNotIn("TenantId", incorrect)
        self.assertIn("TenantId", blocks[1])

    def test_outbox_example_has_no_manual_transaction_outside_execution_strategy(self) -> None:
        text = read("skills/messaging-patterns/examples.md")
        for block in csharp_blocks(text):
            begin = block.find("BeginTransactionAsync")
            if begin == -1:
                continue
            strategy = block.find("ExecuteAsync")
            self.assertTrue(
                "CreateExecutionStrategy" in block and -1 < strategy < begin,
                "BeginTransactionAsync must run inside CreateExecutionStrategy().ExecuteAsync(...)",
            )
        outbox = section(text, "Transactional outbox record")
        self.assertIn("SaveChangesAsync", csharp_blocks(outbox)[0])
        self.assertIn("CreateExecutionStrategy().ExecuteAsync", outbox)

    def test_payment_retry_example_requires_one_persisted_idempotency_key(self) -> None:
        examples = read("skills/resilience-idempotency/examples.md")
        unsafe = csharp_blocks(section(examples, "Unsafe: retrying a payment without a key"))[0]
        self.assertIn("RetryAsync(3)", unsafe)
        self.assertNotIn("Idempotency-Key", unsafe)

        safe = csharp_blocks(section(examples, "Safer: one persisted key across bounded attempts"))[0]
        key_created = safe.index("GetOrCreateKeyAsync")
        pipeline_built = safe.index(".Build()")
        execute = safe.index(".ExecuteAsync")
        header_set = safe.index('request.Headers.Add("Idempotency-Key", idempotencyKey)')
        self.assertLess(key_created, pipeline_built)
        self.assertLess(pipeline_built, execute)
        self.assertLess(execute, header_set)
        self.assertIn("MaxRetryAttempts = MaxRetryAttempts", safe)

    def test_dependency_audit_commands_include_transitive_and_are_not_combined(self) -> None:
        skill = read("skills/dependency-audit/SKILL.md")
        workflow = section(skill, "Workflow")
        commands = LIST_PACKAGE_COMMAND.findall(workflow)
        vulnerable = [c for c in commands if "--vulnerable" in c.split()]
        outdated = [c for c in commands if "--outdated" in c.split()]
        self.assertTrue(vulnerable and outdated, commands)
        for command in vulnerable + outdated:
            self.assertIn("--include-transitive", command.split(), command)
            self.assertFalse({"--vulnerable", "--outdated"} <= set(command.split()), command)

    def test_dependency_audit_documents_tech07_flag_conflict(self) -> None:
        edge_cases = section(read("skills/dependency-audit/SKILL.md"), "Edge cases")
        note = next((line for line in edge_cases.splitlines() if "TECH-07" in line), "")
        self.assertIn("--vulnerable --outdated", note)
        self.assertIn("cannot be combined", note)

    def test_code_review_documents_api12_minimal_api_binding_attributes(self) -> None:
        edge_cases = section(read("skills/dotnet-code-review/SKILL.md"), "Edge cases")
        note = next((line for line in edge_cases.splitlines() if "API-12" in line), "")
        for attribute in ("[FromRoute]", "[FromQuery]", "[FromHeader]", "[FromBody]", "[FromServices]", "[AsParameters]"):
            self.assertIn(attribute, note)
        self.assertIn("not a finding", note)

    def test_code_review_documents_skills_alias_and_missing_archive(self) -> None:
        required = section(read("skills/dotnet-code-review/SKILL.md"), "Required context")
        self.assertRegex(required, r"`SKILLS\.md`[^.]*refers to `references/SKILLS 1\.md`")
        self.assertIn("archive/", required)
        self.assertIn("not shipped", required)


if __name__ == "__main__":
    unittest.main()

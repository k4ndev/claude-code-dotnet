from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "tools" / "snippet-check"
FENCE = "```"
COUNTS = re.compile(r"discovered (\d+), parsed (\d+), skipped (\d+), failed (\d+)")


def dotnet_environment() -> dict[str, str]:
    environment = dict(os.environ)
    environment.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    environment.setdefault("DOTNET_NOLOGO", "1")
    environment.setdefault("DOTNET_GENERATE_ASPNET_CERTIFICATE", "false")
    return environment


def counts(output: str) -> tuple[int, int, int, int]:
    match = COUNTS.search(output)
    if match is None:
        raise AssertionError(f"no counts in output:\n{output}")
    return tuple(int(value) for value in match.groups())


class SnippetCheckTests(unittest.TestCase):
    dll: Path

    @classmethod
    def setUpClass(cls) -> None:
        dotnet = shutil.which("dotnet")
        if dotnet is None:
            if os.environ.get("CCDN_REQUIRE_DOTNET") == "1":
                raise AssertionError("CCDN_REQUIRE_DOTNET=1 but the dotnet SDK was not found on PATH")
            raise unittest.SkipTest("dotnet SDK not found on PATH; snippet-check tests skipped")
        build = tempfile.TemporaryDirectory(prefix="ccdn-snippet-build-")
        cls.addClassCleanup(build.cleanup)
        source = Path(build.name) / "snippet-check"
        source.mkdir()
        for name in ("Program.cs", "snippet-check.csproj"):
            shutil.copyfile(PROJECT / name, source / name)
        output = Path(build.name) / "out"
        result = subprocess.run(
            [dotnet, "build", str(source / "snippet-check.csproj"), "-c", "Release", "-o", str(output), "-nologo", "-v", "q"],
            env=dotnet_environment(), capture_output=True, text=True, timeout=300,
        )
        if result.returncode != 0:
            raise AssertionError(f"dotnet build failed ({result.returncode}):\n{result.stdout}\n{result.stderr}")
        cls.dotnet = dotnet
        cls.dll = output / "snippet-check.dll"

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="ccdn-snippet-docs-")
        self.addCleanup(temporary.cleanup)
        self.docs = Path(temporary.name) / "docs with spaces"
        self.docs.mkdir()

    def write(self, relative: str, *lines: str) -> None:
        path = self.docs / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def check(self, *args: str) -> subprocess.CompletedProcess[str]:
        arguments = list(args) if args else [str(self.docs)]
        return subprocess.run([self.dotnet, str(self.dll), *arguments], env=dotnet_environment(), capture_output=True, text=True, timeout=120)

    def assert_passed(self, result: subprocess.CompletedProcess[str], discovered: int, parsed: int, skipped: int) -> None:
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("C# syntax check passed:", result.stdout)
        self.assertIn("(syntax only; not compiled)", result.stdout)
        self.assertEqual(counts(result.stdout), (discovered, parsed, skipped, 0))
        self.assertEqual(result.stderr, "")

    def assert_failed(self, result: subprocess.CompletedProcess[str]) -> str:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertNotIn("passed", result.stdout + result.stderr)
        self.assertIn("C# syntax check failed:", result.stderr)
        return result.stderr

    def test_all_csharp_aliases_are_discovered_and_parsed(self) -> None:
        self.write(
            "aliases.md",
            "# Aliases",
            f"{FENCE}csharp",
            "var a = 1;",
            FENCE,
            f"{FENCE}cs",
            "public sealed record Order(int Id);",
            FENCE,
            f"{FENCE}c#",
            "public int Total { get; init; }",
            FENCE,
            f"{FENCE} CSharp title=\"info string\"",
            "await System.Threading.Tasks.Task.Delay(1);",
            FENCE,
            "~~~cs",
            "int b = 2;",
            "~~~",
            f"{FENCE}text",
            "this is not C# {{{",
            FENCE,
        )
        self.assert_passed(self.check(), discovered=5, parsed=5, skipped=0)

    def test_csharp_fence_nested_in_markdown_fence_is_checked(self) -> None:
        self.write(
            "nested.md",
            f"{FENCE}`markdown",
            "**Fix:**",
            f"{FENCE}csharp",
            "ArgumentNullException.ThrowIfNull(customer);",
            FENCE,
            f"{FENCE}`",
        )
        self.assert_passed(self.check(), discovered=1, parsed=1, skipped=0)

    def test_inline_and_unrelated_fences_are_not_snippets(self) -> None:
        self.write("other.md", "Use ```` ```csharp ```` fences.", f"{FENCE}json", "{ \"a\": 1 }", FENCE)
        stderr = self.assert_failed(self.check())
        self.assertIn("no ```csharp, ```cs or ```c# fences were found", stderr)

    def error_lines(self, stderr: str, relative: str, snippet: int) -> set[int]:
        pattern = rf"(?m)^{re.escape(relative)}:(\d+) \(snippet {snippet}\): "
        return {int(line) for line in re.findall(pattern, stderr)}

    def test_syntax_error_reports_markdown_line_in_compilation_unit_context(self) -> None:
        self.write(
            "sub dir/errors.md",
            "# Title",
            "",
            f"{FENCE}csharp",
            "using System;",
            "",
            "int value = (1 + ;",
            "Console.WriteLine(value);",
            FENCE,
        )
        stderr = self.assert_failed(self.check())
        self.assertRegex(stderr, r"(?m)^sub dir/errors\.md:6 \(snippet 1\): CS1525: .*\[best context: compilation unit\]$")
        self.assertEqual(self.error_lines(stderr, "sub dir/errors.md", 1), {6})
        self.assertEqual(counts(stderr), (1, 0, 0, 1))

    def test_syntax_error_reports_markdown_line_in_class_member_context(self) -> None:
        self.write(
            "member.md",
            "Intro",
            f"{FENCE}csharp",
            "var ok = 0;",
            FENCE,
            "",
            f"{FENCE}cs",
            "public void Handle()",
            "{",
            "}",
            "",
            "public int Count => ;",
            FENCE,
        )
        stderr = self.assert_failed(self.check())
        self.assertRegex(stderr, r"(?m)^member\.md:11 \(snippet 2\): CS1525: .*\[best context: class member\]$")
        self.assertEqual(self.error_lines(stderr, "member.md", 2), {11})
        self.assertNotRegex(stderr, r"\(snippet 1\)")
        self.assertEqual(counts(stderr), (2, 1, 0, 1))

    def test_syntax_error_reports_markdown_line_in_async_method_body_context(self) -> None:
        self.write(
            "body.md",
            f"{FENCE}csharp",
            "await Task.Delay(10);",
            "}",
            "",
            "private static async Task OtherAsync() {",
            "await Task.Yield();",
            "int value = (1 + ;",
            FENCE,
        )
        stderr = self.assert_failed(self.check())
        self.assertRegex(stderr, r"(?m)^body\.md:7 \(snippet 1\): CS1525: .*\[best context: async method body\]$")
        self.assertEqual(self.error_lines(stderr, "body.md", 1), {7})

    def test_error_at_end_of_snippet_maps_inside_fence(self) -> None:
        self.write("eof.md", "x", "y", f"{FENCE}csharp", "void Run()", "{", "    var x = 1;", FENCE)
        stderr = self.assert_failed(self.check())
        lines = [int(line) for line in re.findall(r"(?m)^eof\.md:(\d+) \(snippet 1\): ", stderr)]
        self.assertTrue(lines, stderr)
        self.assertTrue(all(3 <= line <= 7 for line in lines), stderr)

    def test_skip_marker_with_reason_is_counted_and_reported(self) -> None:
        self.write(
            "skip.md",
            "Intro",
            "<!-- snippet-check: skip pseudo-code placeholder -->",
            f"{FENCE}csharp",
            "this is <not> valid C# {",
            FENCE,
            f"{FENCE}csharp",
            "var checkedSnippet = true;",
            FENCE,
        )
        result = self.check()
        self.assert_passed(result, discovered=2, parsed=1, skipped=1)
        self.assertIn("SKIP skip.md:3 (snippet 1): pseudo-code placeholder", result.stdout)

    def test_skip_marker_without_reason_is_an_error(self) -> None:
        self.write("noreason.md", "<!-- snippet-check: skip -->", f"{FENCE}csharp", "var a = 1;", FENCE, f"{FENCE}cs", "var b = 2;", FENCE)
        stderr = self.assert_failed(self.check())
        self.assertIn("noreason.md:1 (snippet 1): snippet-check skip marker has no reason", stderr)
        self.assertEqual(counts(stderr), (2, 1, 0, 1))

    def test_skip_marker_not_followed_by_csharp_fence_is_an_error(self) -> None:
        self.write("orphan.md", "<!-- snippet-check: skip reason -->", "", f"{FENCE}csharp", "var a = 1;", FENCE)
        stderr = self.assert_failed(self.check())
        self.assertIn("orphan.md:1: snippet-check skip marker is not directly followed by", stderr)
        self.assertEqual(counts(stderr), (1, 1, 0, 0))

    def test_unrecognised_directive_is_an_error(self) -> None:
        self.write("typo.md", "<!-- snippet-check: skp reason -->", f"{FENCE}csharp", "var a = 1;", FENCE)
        stderr = self.assert_failed(self.check())
        self.assertIn("typo.md:1: unrecognised snippet-check directive", stderr)

    def test_only_skipped_snippets_fail(self) -> None:
        self.write("allskipped.md", "<!-- snippet-check: skip not runnable -->", f"{FENCE}csharp", "var a = 1;", FENCE)
        result = self.check()
        stderr = self.assert_failed(result)
        self.assertIn("nothing was parsed", stderr)
        self.assertIn("SKIP allskipped.md:2 (snippet 1): not runnable", result.stdout)

    def test_unclosed_fence_is_an_error(self) -> None:
        self.write("unclosed.md", f"{FENCE}csharp", "var a = 1;", "", "text", f"{FENCE}csharp", "var b = 2;")
        stderr = self.assert_failed(self.check())
        self.assertIn("unclosed.md:1 (snippet 1): unclosed C# fence", stderr)

    def test_directory_without_markdown_fences_fails(self) -> None:
        self.write("empty.md", "# Nothing here")
        stderr = self.assert_failed(self.check())
        self.assertIn("no ```csharp, ```cs or ```c# fences were found", stderr)

    def test_usage_errors_exit_2(self) -> None:
        self.assertEqual(self.check(str(self.docs / "missing")).returncode, 2)
        self.assertEqual(subprocess.run([self.dotnet, str(self.dll)], env=dotnet_environment(), capture_output=True, text=True, timeout=120).returncode, 2)

    def test_repository_skills_pass(self) -> None:
        result = self.check(str(ROOT / "skills"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        discovered, parsed, skipped, failed = counts(result.stdout)
        self.assertGreater(parsed, 0)
        self.assertEqual((discovered, failed), (parsed + skipped, 0))


if __name__ == "__main__":
    unittest.main()

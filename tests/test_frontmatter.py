from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.frontmatter import parse_frontmatter


class FrontmatterTests(unittest.TestCase):
    def test_parses_bom_and_crlf(self) -> None:
        metadata, body = parse_frontmatter('\ufeff---\r\nname: sample\r\ndescription: "Short skill"\r\n---\r\n\r\n# Body\r\n')
        self.assertEqual({"name": "sample", "description": "Short skill"}, metadata)
        self.assertIn("# Body", body)

    def test_rejects_duplicate_keys(self) -> None:
        with self.assertRaisesRegex(ValueError, "duplicate frontmatter key"):
            parse_frontmatter("---\nname: a\nname: b\n---\nbody")

    def test_rejects_missing_delimiters(self) -> None:
        with self.assertRaisesRegex(ValueError, "missing YAML frontmatter"):
            parse_frontmatter("name: sample\n")

    def test_rejects_unsupported_yaml_with_line_number(self) -> None:
        cases = {
            "flow sequence": ("description: [unclosed", "line 3: unsupported YAML syntax"),
            "flow mapping": ("description: {a: b}", "line 3: unsupported YAML syntax"),
            "folded block scalar": ("description: >", "line 3: unsupported YAML syntax"),
            "literal block scalar": ("description: |", "line 3: unsupported YAML syntax"),
            "anchor": ("description: &anchor text", "line 3: unsupported YAML syntax"),
            "backtick": ("description: `code` first", "line 3: unsupported YAML syntax"),
            "sequence entry": ("description: - item", "line 3: unsupported YAML syntax"),
            "unbalanced double quote": ('description: "Short skill', "line 3: unbalanced double quote"),
            "unbalanced single quote": ("description: 'Short skill", "line 3: unbalanced single quote"),
            "mismatched quotes": ("description: \"Short skill'", "line 3: unbalanced double quote"),
            "text after quote": ('description: "Short" skill', "line 3: unbalanced double quote or text after"),
            "unquoted colon": ("description: Reviews code: carefully", "line 3: plain value must not contain ': '"),
            "unquoted comment": ("description: Reviews code # note", "line 3: plain value must not contain ' #'"),
            "missing space after colon": ("description:Reviews", "line 3: expected 'key: value'"),
            "unknown escape": ('description: "bad \\q escape"', "line 3: unsupported escape"),
        }
        for label, (line, message) in cases.items():
            with self.subTest(label):
                with self.assertRaisesRegex(ValueError, "invalid frontmatter " + message):
                    parse_frontmatter(f"---\nname: sample\n{line}\n---\nbody")

    def test_rejects_indented_continuation_line(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid frontmatter line 4: indented or continuation"):
            parse_frontmatter("---\nname: sample\ndescription: first part\n  continued here\n---\nbody")

    def test_accepts_quoted_values_and_preserves_scalar_meaning(self) -> None:
        metadata, _ = parse_frontmatter(
            "---\n"
            "name: sample\n"
            "description: \"Reviews code: carefully # not a comment \\\"quoted\\\"\"\n"
            "  # indented comment line\n"
            "title: 'It''s [fine]: yes'\n"
            "empty:\n"
            "plain: Uses `code`, it's fine - and C# too\n"
            "---\n"
        )
        self.assertEqual("Reviews code: carefully # not a comment \"quoted\"", metadata["description"])
        self.assertEqual("It's [fine]: yes", metadata["title"])
        self.assertEqual("", metadata["empty"])
        self.assertEqual("Uses `code`, it's fine - and C# too", metadata["plain"])


if __name__ == "__main__":
    unittest.main()
from __future__ import annotations

import re
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "tests" / "csharp-examples"
# `<!-- doc-snippet: path#region [path#region ...] -->` immediately followed by a C# fence: the fence must equal
# the named regions of compiled, tested source, joined by one blank line.
MARKER = re.compile(r"^<!-- doc-snippet: (?P<refs>[^>]+?) -->\n```csharp\n(?P<body>.*?)^```", re.MULTILINE | re.DOTALL)
REGION = re.compile(r"^[ \t]*// <doc:(?P<name>[a-z0-9-]+)>\n(?P<body>.*?)^[ \t]*// </doc:(?P=name)>", re.MULTILINE | re.DOTALL)
# The critical positive examples that must stay compiled and behaviour-tested.
REQUIRED = {
    "skills/messaging-patterns/examples.md": {"outbox-mapping", "outbox-record"},
    "skills/efcore-patterns/examples.md": {"keyset-projection", "keyset-summary-record", "rowversion-mapping"},
}


def regions(path: Path) -> dict[str, str]:
    return {m.group("name"): textwrap.dedent(m.group("body")).strip("\n") for m in REGION.finditer(path.read_text(encoding="utf-8"))}


def doc_snippets() -> list[tuple[Path, list[tuple[str, str]], str]]:
    found = []
    for path in sorted((ROOT / "skills").rglob("*.md")):
        for match in MARKER.finditer(path.read_text(encoding="utf-8")):
            refs = [tuple(ref.split("#", 1)) for ref in match.group("refs").split()]
            found.append((path, refs, match.group("body").strip("\n")))
    return found


class DocSnippetDriftTests(unittest.TestCase):
    def test_marked_fences_match_compiled_example_regions(self) -> None:
        snippets = doc_snippets()
        self.assertTrue(snippets)
        for path, refs, body in snippets:
            with self.subTest(doc=path.relative_to(ROOT).as_posix(), refs=refs):
                parts = []
                for source, name in refs:
                    source_path = ROOT / source
                    self.assertTrue(source_path.is_file(), source)
                    available = regions(source_path)
                    self.assertIn(name, available, f"{source} has no // <doc:{name}> region")
                    parts.append(available[name])
                self.assertEqual("\n\n".join(parts), body, "the markdown example drifted from the tested source; update both")

    def test_critical_examples_are_marked(self) -> None:
        marked: dict[str, set[str]] = {}
        for path, refs, _ in doc_snippets():
            marked.setdefault(path.relative_to(ROOT).as_posix(), set()).update(name for _, name in refs)
        for doc, names in REQUIRED.items():
            with self.subTest(doc=doc):
                self.assertLessEqual(names, marked.get(doc, set()))

    def test_every_source_region_is_documented(self) -> None:
        referenced = {(ROOT / source, name) for _, refs, _ in doc_snippets() for source, name in refs}
        for source in sorted(EXAMPLES.rglob("*.cs")):
            if {"bin", "obj"} & set(source.relative_to(EXAMPLES).parts):
                continue
            for name in regions(source):
                with self.subTest(source=source.relative_to(ROOT).as_posix(), region=name):
                    self.assertIn((source, name), referenced)

    def test_outbox_event_is_created_from_an_application_assigned_key(self) -> None:
        record = regions(EXAMPLES / "Messaging" / "OutboxExample.cs")["outbox-record"]
        self.assertLess(record.index("Id = Guid.NewGuid()"), record.index("new OrderPlaced(order.Id)"))
        self.assertLess(record.index("new OrderPlaced(order.Id)"), record.index("await db.SaveChangesAsync"))
        self.assertIn("ValueGeneratedNever()", regions(EXAMPLES / "Messaging" / "OutboxExample.cs")["outbox-mapping"])


if __name__ == "__main__":
    unittest.main()

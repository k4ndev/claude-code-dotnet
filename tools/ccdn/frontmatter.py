"""Small, dependency-free parser for the project's constrained YAML frontmatter.

Only a strict subset of YAML is accepted, and anything outside it is rejected
explicitly instead of being misread:

- one ``key: value`` mapping entry per line (``key:`` alone is an empty value);
- values are plain scalars, or complete single-quoted / double-quoted scalars;
- full-line ``#`` comments and blank lines are ignored.

Rejected with a line-specific ``ValueError``: indented or continuation lines,
flow collections and other YAML indicators at the start of a plain value
(``[ { > | & * ! % @ , #`` and backtick, ``- ``/``? ``/``: ``), unbalanced or
mismatched quotes, text after a closing quote, and plain values containing
``: `` or `` #`` (which YAML would read as nested mappings or comments).
"""

from __future__ import annotations

import re

_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:[ \t]+(.*)|[ \t]*)$")
_DOUBLE = re.compile(r'^"((?:[^"\\]|\\.)*)"[ \t]*$')
_SINGLE = re.compile(r"^'((?:[^']|'')*)'[ \t]*$")
_DOUBLE_ESCAPES = {"\\": "\\", '"': '"', "/": "/", "n": "\n", "t": "\t", "r": "\r"}
_INDICATORS = set("[]{}>|&*!%@,#`")


def _unescape_double(value: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char != "\\":
            result.append(char)
            index += 1
            continue
        escape = value[index + 1]
        if escape in _DOUBLE_ESCAPES:
            result.append(_DOUBLE_ESCAPES[escape])
            index += 2
        elif escape == "u" and re.fullmatch(r"[0-9A-Fa-f]{4}", value[index + 2:index + 6]):
            result.append(chr(int(value[index + 2:index + 6], 16)))
            index += 6
        else:
            raise ValueError(f"unsupported escape sequence '\\{escape}' in double-quoted value")
    return "".join(result)


def _parse_value(raw: str) -> str:
    value = raw.strip()
    if not value:
        return ""
    if value[0] == '"':
        match = _DOUBLE.match(value)
        if not match:
            raise ValueError("unbalanced double quote or text after the closing quote")
        return _unescape_double(match.group(1))
    if value[0] == "'":
        match = _SINGLE.match(value)
        if not match:
            raise ValueError("unbalanced single quote or text after the closing quote")
        return match.group(1).replace("''", "'")
    if value[0] in _INDICATORS or (value[0] in "-?:" and (len(value) == 1 or value[1] in " \t")):
        raise ValueError(f"unsupported YAML syntax: plain value must not start with {value[0]!r} (quote the value)")
    if ": " in value or value.endswith(":"):
        raise ValueError("plain value must not contain ': ' (quote the value)")
    if " #" in value or "\t#" in value:
        raise ValueError("plain value must not contain ' #' (YAML comment; quote the value)")
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    text = text.removeprefix("\ufeff").replace("\r\n", "\n")
    match = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", text, re.DOTALL)
    if not match:
        raise ValueError("missing YAML frontmatter delimited by ---")
    metadata: dict[str, str] = {}
    # Line numbers are file line numbers: the opening delimiter is line 1.
    for line_number, line in enumerate(match.group(1).split("\n"), 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t":
            raise ValueError(f"invalid frontmatter line {line_number}: indented or continuation lines are not supported: {line!r}")
        found = _KEY.match(line)
        if not found:
            raise ValueError(f"invalid frontmatter line {line_number}: expected 'key: value': {line!r}")
        key = found.group(1)
        if key in metadata:
            raise ValueError(f"duplicate frontmatter key: {key} (line {line_number})")
        try:
            metadata[key] = _parse_value(found.group(2) or "")
        except ValueError as exc:
            raise ValueError(f"invalid frontmatter line {line_number}: {exc}: {line!r}") from None
    return metadata, text[match.end():]

from __future__ import annotations

import re

from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
from pygments.token import Comment
from pygments.util import ClassNotFound

from .models import FilterResult


SENSITIVE_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|private[_-]?key|secret|password|passwd|token)"
    r"\b(\s*[:=]\s*)([\"']).*?(\3)"
)


def strip_comments(path: str, text: str, language: str) -> FilterResult:
    """Strip lexer-recognized comments and blank lines while preserving line mapping."""

    try:
        lexer = get_lexer_for_filename(path, stripall=False)
    except ClassNotFound:
        try:
            lexer = get_lexer_by_name(language, stripall=False)
        except ClassNotFound:
            return _blank_line_filter(text, needs_review=True, reason="unknown lexer")

    mask = bytearray(len(text))
    for index, token_type, value in lexer.get_tokens_unprocessed(text):
        if token_type in Comment:
            for offset, char in enumerate(value):
                if char != "\n":
                    mask[index + offset] = 1

    lines: list[str] = []
    line_map: list[int] = []
    cursor = 0
    for line_number, raw_line in enumerate(text.splitlines(keepends=True), start=1):
        end = cursor + len(raw_line)
        filtered = "".join(
            char for char, hidden in zip(raw_line, mask[cursor:end], strict=False) if not hidden
        ).rstrip("\r\n")
        cursor = end
        if filtered.strip():
            lines.append(filtered.rstrip())
            line_map.append(line_number)

    return FilterResult(lines=lines, line_map=line_map)


def redact_sensitive_lines(lines: list[str]) -> tuple[list[str], int]:
    redacted: list[str] = []
    count = 0
    for line in lines:
        updated, replacements = SENSITIVE_ASSIGNMENT_RE.subn(
            lambda match: f"{match.group(1)}{match.group(2)}{match.group(3)}***REDACTED***{match.group(4)}",
            line,
        )
        if "-----BEGIN " in updated and " PRIVATE KEY-----" in updated:
            updated = "***REDACTED PRIVATE KEY BLOCK***"
            replacements += 1
        count += replacements
        redacted.append(updated)
    return redacted, count


def _blank_line_filter(text: str, needs_review: bool, reason: str) -> FilterResult:
    lines: list[str] = []
    line_map: list[int] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if line.strip():
            lines.append(line.rstrip())
            line_map.append(line_number)
    return FilterResult(lines=lines, line_map=line_map, needs_review=needs_review, reason=reason)

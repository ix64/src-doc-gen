from srcdocgen.filters import redact_sensitive_lines, strip_comments


def test_strip_comments_keeps_urls_and_strings() -> None:
    source = '''
def build_url():
    url = "https://example.com/path#frag"  # keep the string
    return url  # remove this
'''

    result = strip_comments("example.py", source, "python")

    assert '"https://example.com/path#frag"' in "\n".join(result.lines)
    assert "remove this" not in "\n".join(result.lines)
    assert result.line_map == [2, 3, 4]


def test_redact_sensitive_assignments() -> None:
    lines, count = redact_sensitive_lines(
        ["api_key = 'abc123'", 'password: "secret"', "safe = 'ok'"]
    )

    assert count == 2
    assert lines[0] == "api_key = '***REDACTED***'"
    assert lines[1] == 'password: "***REDACTED***"'
    assert lines[2] == "safe = 'ok'"

from srcdocgen.models import FileCandidate
from srcdocgen.tui import display_reason, display_status


def test_tui_displays_status_and_reason_in_chinese() -> None:
    candidate = FileCandidate(
        path="package-lock.json",
        language="unknown",
        status="excluded",
        reason="matched exclude glob: **/package-lock.json",
        original_line_count=0,
        filtered_line_count=0,
        business_score=0,
        risk_score=0,
    )

    assert display_status(candidate) == "已排除"
    assert display_reason(candidate.reason) == "匹配排除规则：**/package-lock.json"


def test_tui_displays_known_review_reason_in_chinese() -> None:
    assert display_reason("unknown source language") == "未识别源码语言"

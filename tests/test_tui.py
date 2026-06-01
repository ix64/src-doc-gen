from srcdocgen.models import FileCandidate
from srcdocgen.tui import display_reason, display_status, set_candidate_review_status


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


def test_set_candidate_review_status_can_include_excluded_source() -> None:
    candidate = FileCandidate(
        path="tests/service_test.py",
        language="python",
        status="excluded",
        reason="matched exclude glob: **/tests/**",
        original_line_count=2,
        filtered_line_count=2,
        business_score=0,
        risk_score=0,
        line_map=[1, 2],
        lines=["def test_service():", "    assert True"],
    )

    set_candidate_review_status(candidate, "included")

    assert candidate.status == "included"
    assert display_reason(candidate.reason) == "TUI 手动纳入"


def test_set_candidate_review_status_rejects_files_without_lines() -> None:
    candidate = FileCandidate(
        path="image.png",
        language="unknown",
        status="excluded",
        reason="binary or unreadable text file",
        original_line_count=0,
        filtered_line_count=0,
        business_score=0,
        risk_score=0,
    )

    try:
        set_candidate_review_status(candidate, "included")
    except ValueError as error:
        assert str(error) == "文件没有可用源码行，无法纳入"
    else:
        raise AssertionError("expected ValueError")

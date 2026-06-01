from srcdocgen.models import FileCandidate
from srcdocgen.config import AppConfig
from srcdocgen.tui import (
    _cell_plain_text,
    display_language,
    display_path,
    display_reason,
    display_status,
    position_counter,
    preview_page_counter,
    preview_lexer,
    preview_syntax,
    preview_text,
    preview_title,
    set_candidate_review_status,
    sync_review_rule,
)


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
    assert display_reason("generated file marker") == "文件头包含生成标记"


def test_tui_displays_non_source_language_labels_in_chinese() -> None:
    assert display_language("lock-file") == "锁定文件"
    assert display_language("data-file") == "数据文件"
    assert display_language("python") == "python"


def test_tui_displays_bracketed_paths_as_plain_text() -> None:
    path = "app/(console)/zones/[zoneId]/publishing/page.tsx"
    rendered = display_path(path)

    assert rendered.plain == path
    assert _cell_plain_text(rendered) == path


def test_tui_builds_code_preview_text_and_title() -> None:
    candidate = FileCandidate(
        path="app/(console)/zones/[zoneId]/publishing/page.tsx",
        language="tsx",
        status="included",
        reason="eligible source file",
        original_line_count=3,
        filtered_line_count=2,
        business_score=0,
        risk_score=0,
        lines=["export const title = 'ok';", "export default Page;"],
    )

    assert preview_lexer(candidate.language) == "tsx"
    assert preview_text(candidate) == "export const title = 'ok';\nexport default Page;"
    assert preview_title(candidate) == (
        "预览过滤后源码 | app/(console)/zones/[zoneId]/publishing/page.tsx | "
        "tsx | 已纳入"
    )
    syntax = preview_syntax(candidate)
    assert syntax.code == "export const title = 'ok';\nexport default Page;"
    assert syntax.line_numbers is True
    assert syntax.word_wrap is False


def test_tui_code_preview_handles_empty_files() -> None:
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

    assert preview_lexer(candidate.language) == "text"
    assert preview_text(candidate) == "文件没有可预览的源码行。"


def test_tui_position_counter_uses_current_total_format() -> None:
    assert position_counter(0, 10) == "1 / 10"
    assert position_counter(4, 10) == "5 / 10"
    assert position_counter(99, 10) == "10 / 10"
    assert position_counter(0, 0) == "0 / 0"


def test_tui_preview_page_counter_uses_current_total_format() -> None:
    assert preview_page_counter(line_count=120, viewport_height=50, scroll_y=0) == "1 / 3"
    assert preview_page_counter(line_count=120, viewport_height=50, scroll_y=50) == "2 / 3"
    assert preview_page_counter(line_count=120, viewport_height=50, scroll_y=500) == "3 / 3"
    assert preview_page_counter(line_count=0, viewport_height=0, scroll_y=0) == "1 / 1"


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
    assert display_reason(candidate.reason) == "手动纳入"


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


def test_sync_review_rule_moves_paths_between_include_and_exclude() -> None:
    config = AppConfig(
        review_include_paths=["src/app.py"],
        review_exclude_paths=["README.md"],
    )

    sync_review_rule(config, "README.md", "included")
    sync_review_rule(config, "src/app.py", "excluded")

    assert config.review_include_paths == ["README.md"]
    assert config.review_exclude_paths == ["src/app.py"]

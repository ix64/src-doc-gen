from pathlib import Path

from srcdocgen.models import FileCandidate
from srcdocgen.config import AppConfig
from srcdocgen.tui import (
    _cell_plain_text,
    clamp_column_index,
    column_header_label,
    column_key_at,
    display_language,
    display_path,
    display_reason,
    display_status,
    footer_key_sort_key,
    FOOTER_KEY_ORDER,
    generation_success_message,
    header_sort_column_key,
    _invalidate_data_table_render_cache,
    is_preview_column,
    is_toggle_status_column,
    MAIN_KEY_BINDINGS,
    PREVIEW_KEY_BINDINGS,
    PREVIEW_BACKGROUND,
    move_column_selection,
    SELECTED_HEADER_STYLE,
    preview_lexer,
    preview_syntax,
    preview_text,
    preview_title,
    set_candidate_review_status,
    set_software_metadata,
    software_metadata_missing,
    sort_candidates,
    sync_review_rule,
    toggle_sort_state,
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

    assert display_status(candidate) == "× 已排除"
    assert display_reason(candidate.reason) == "匹配排除规则：**/package-lock.json"


def test_tui_displays_known_review_reason_in_chinese() -> None:
    assert display_reason("binary file type") == "二进制文件类型"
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
        "tsx | ✓ 已纳入"
    )
    syntax = preview_syntax(candidate)
    assert syntax.code == "export const title = 'ok';\nexport default Page;"
    assert syntax.line_numbers is True
    assert syntax.word_wrap is False
    assert syntax.tab_size == 4
    assert syntax.background_color == PREVIEW_BACKGROUND

    custom_syntax = preview_syntax(candidate, tab_width=2)
    assert custom_syntax.tab_size == 2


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


def test_tui_sorts_candidates_by_default_and_selected_column() -> None:
    candidates = [
        FileCandidate(
            path="b.py",
            language="python",
            status="excluded",
            reason="manual exclude from config",
            original_line_count=10,
            filtered_line_count=10,
            business_score=20,
            risk_score=1,
        ),
        FileCandidate(
            path="a.py",
            language="python",
            status="included",
            reason="eligible source file",
            original_line_count=3,
            filtered_line_count=3,
            business_score=5,
            risk_score=0,
        ),
        FileCandidate(
            path="c.py",
            language="python",
            status="included",
            reason="eligible source file",
            original_line_count=30,
            filtered_line_count=30,
            business_score=10,
            risk_score=5,
        ),
    ]

    assert [item.path for item in sort_candidates(candidates, None, False)] == [
        "c.py",
        "a.py",
        "b.py",
    ]
    assert [item.path for item in sort_candidates(candidates, "lines", True)] == [
        "c.py",
        "b.py",
        "a.py",
    ]
    assert [item.path for item in sort_candidates(candidates, "path", False)] == [
        "a.py",
        "b.py",
        "c.py",
    ]


def test_tui_sort_state_toggles_current_column_direction() -> None:
    assert toggle_sort_state(None, False, "business") == ("business", True)
    assert toggle_sort_state("business", True, "business") == ("business", False)
    assert toggle_sort_state("business", False, "path") == ("path", False)


def test_tui_column_selection_is_clamped() -> None:
    assert clamp_column_index(-1, 3) == 0
    assert clamp_column_index(5, 3) == 2
    assert move_column_selection(1, -1, 3) == 0
    assert move_column_selection(1, 1, 3) == 2
    assert column_key_at(0) == "path"
    assert header_sort_column_key(5) == "status"


def test_tui_header_label_highlights_selected_and_sorted_columns() -> None:
    selected = column_header_label("status", "status", None, False)
    sorted_header = column_header_label("status", "path", "status", True)
    selected_sorted = column_header_label("status", "status", "status", True)
    plain = column_header_label("status", "path", None, False)

    assert selected.plain == "状态  "
    assert selected.style == SELECTED_HEADER_STYLE
    assert sorted_header.plain == "状态 ↓"
    assert sorted_header.style == ""
    assert selected_sorted.plain == "状态 ↓"
    assert selected_sorted.style == SELECTED_HEADER_STYLE
    assert plain.plain == "状态  "
    assert plain.style == ""


def test_tui_header_refresh_invalidates_render_cache() -> None:
    class FakeDataTable:
        def __init__(self) -> None:
            self._update_count = 4
            self.cleared = False

        def _clear_caches(self) -> None:
            self.cleared = True

    table = FakeDataTable()

    _invalidate_data_table_render_cache(table)

    assert table._update_count == 5
    assert table.cleared is True


def test_tui_path_column_opens_preview() -> None:
    assert is_preview_column("path") is True
    assert is_preview_column("language") is False
    assert is_preview_column(None) is False


def test_tui_status_column_toggles_status() -> None:
    assert is_toggle_status_column("status") is True
    assert is_toggle_status_column("path") is False
    assert is_toggle_status_column(None) is False


def test_tui_key_bindings_keep_primary_actions_first() -> None:
    main_keys = [key for key, _action, _label, _priority in MAIN_KEY_BINDINGS]
    preview_keys = [key for key, _action, _label in PREVIEW_KEY_BINDINGS]
    main_priorities = {
        key: priority for key, _action, _label, priority in MAIN_KEY_BINDINGS
    }

    assert main_keys == list(FOOTER_KEY_ORDER)
    assert sorted(reversed(FOOTER_KEY_ORDER), key=footer_key_sort_key) == list(
        FOOTER_KEY_ORDER
    )
    assert main_keys.index("left") > main_keys.index("s")
    assert main_keys.index("right") > main_keys.index("s")
    assert main_keys.index("c") < main_keys.index("g")
    assert "p" not in main_keys
    assert main_priorities["enter"] is False
    assert main_priorities["c"] is False
    assert preview_keys == ["escape", "space"]
    assert set(preview_keys).isdisjoint({"g", "p", "r", "s"})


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


def test_software_metadata_missing_requires_both_fields() -> None:
    assert software_metadata_missing(AppConfig()) is True
    assert software_metadata_missing(AppConfig(software_name="测试软件")) is True
    assert software_metadata_missing(AppConfig(software_version="V1.0")) is True
    assert (
        software_metadata_missing(
            AppConfig(software_name="测试软件", software_version="V1.0")
        )
        is False
    )


def test_set_software_metadata_trims_and_rejects_empty_values() -> None:
    config = AppConfig()

    set_software_metadata(config, " 测试软件 ", " V1.0 ")

    assert config.software_name == "测试软件"
    assert config.software_version == "V1.0"

    try:
        set_software_metadata(config, "", "V1.1")
    except ValueError as error:
        assert str(error) == "系统名称和版本号不能为空"
    else:
        raise AssertionError("expected ValueError")


def test_generation_success_message_uses_dialog_friendly_lines() -> None:
    message = generation_success_message(10, Path("/tmp/softdoc"), "源码不足")

    assert message == "已导出 10 行源码到 /tmp/softdoc\n源码不足"

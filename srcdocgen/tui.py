from __future__ import annotations

from pathlib import Path

from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound
from rich.syntax import Syntax
from rich.text import Text

from .config import DEFAULT_CONFIG_FILE, AppConfig, save_config
from .errors import SrcDocGenError
from .export import generate_documents_from_scan
from .models import (
    MANUAL_EXCLUDE_REASON,
    MANUAL_INCLUDE_REASON,
    FileCandidate,
    ReviewStatus,
    ScanResult,
)
from .scanner import scan_repository


STATUS_LABELS = {
    "included": "已纳入",
    "excluded": "已排除",
    "needs-review": "待复核",
}

REASON_LABELS = {
    "binary or unreadable text file": "二进制或无法读取的文本文件",
    "comment stripping needs review": "注释剥离需复核",
    "eligible source file": "可纳入源码文件",
    "generated file marker": "文件头包含生成标记",
    MANUAL_EXCLUDE_REASON: "手动排除",
    MANUAL_INCLUDE_REASON: "手动纳入",
    "no non-comment source lines": "无非注释源码行",
    "unknown lexer": "未识别词法分析器",
    "unknown source language": "未识别源码语言",
}

LANGUAGE_LABELS = {
    "binary": "二进制",
    "config-file": "配置文件",
    "data-file": "数据文件",
    "git-attributes": "Git 属性",
    "ignore-rules": "规则文件",
    "lock-file": "锁定文件",
    "markdown": "文档",
    "package-manager-rules": "包管理规则",
    "plain-text": "纯文本",
    "repository-rules": "仓库规则",
    "unknown": "未知",
}

PREVIEW_LEXER_ALIASES = {
    "binary": "text",
    "config-file": "toml",
    "data-file": "json",
    "git-attributes": "text",
    "ignore-rules": "text",
    "lock-file": "text",
    "package-manager-rules": "text",
    "plain-text": "text",
    "repository-rules": "text",
    "unknown": "text",
}


def display_status(candidate: FileCandidate) -> str:
    return STATUS_LABELS.get(candidate.status, candidate.status)


def display_language(language: str) -> str:
    return LANGUAGE_LABELS.get(language, language)


def display_path(path: str) -> Text:
    return Text(path, no_wrap=True, end="")


def display_reason(reason: str) -> str:
    if reason.startswith("matched exclude glob: "):
        return f"匹配排除规则：{reason.removeprefix('matched exclude glob: ')}"
    return REASON_LABELS.get(reason, reason)


def preview_lexer(language: str) -> str:
    resolved = PREVIEW_LEXER_ALIASES.get(language, language)
    try:
        get_lexer_by_name(resolved)
    except ClassNotFound:
        return "text"
    return resolved


def preview_text(candidate: FileCandidate) -> str:
    if not candidate.lines:
        return "文件没有可预览的源码行。"
    return "\n".join(candidate.lines)


def preview_title(candidate: FileCandidate) -> str:
    return (
        f"预览过滤后源码 | {candidate.path} | "
        f"{display_language(candidate.language)} | {display_status(candidate)}"
    )


def preview_syntax(candidate: FileCandidate) -> Syntax:
    return Syntax(
        preview_text(candidate),
        preview_lexer(candidate.language),
        line_numbers=True,
        word_wrap=False,
        tab_size=4,
    )


def position_counter(current_index: int, total: int) -> str:
    if total <= 0:
        return "0 / 0"
    current = min(max(current_index + 1, 1), total)
    return f"{current} / {total}"


def preview_page_counter(line_count: int, viewport_height: int, scroll_y: float) -> str:
    page_size = max(1, viewport_height)
    total_pages = max(1, (max(1, line_count) + page_size - 1) // page_size)
    current_page = min(max(int(scroll_y) // page_size + 1, 1), total_pages)
    return f"{current_page} / {total_pages}"


def set_candidate_review_status(candidate: FileCandidate, status: ReviewStatus) -> None:
    if status == "included":
        if not candidate.lines:
            raise ValueError("文件没有可用源码行，无法纳入")
        candidate.status = "included"
        candidate.reason = MANUAL_INCLUDE_REASON
        return
    if status == "excluded":
        candidate.status = "excluded"
        candidate.reason = MANUAL_EXCLUDE_REASON
        candidate.selected_line_count = 0
        return
    candidate.status = "needs-review"
    candidate.reason = "comment stripping needs review"


def sync_review_rule(config: AppConfig, path: str, status: ReviewStatus) -> None:
    if status == "included":
        _add_unique(config.review_include_paths, path)
        _remove_value(config.review_exclude_paths, path)
    elif status == "excluded":
        _add_unique(config.review_exclude_paths, path)
        _remove_value(config.review_include_paths, path)


def _add_unique(values: list[str], value: str) -> None:
    if value not in values:
        values.append(value)


def _remove_value(values: list[str], value: str) -> None:
    while value in values:
        values.remove(value)


def run_tui(repo: Path, out_dir: Path, config: AppConfig) -> None:
    from textual.app import App, ComposeResult
    from textual.containers import ScrollableContainer
    from textual.message import Message
    from textual.screen import Screen
    from textual.widgets import DataTable, Footer, Header, Static

    class PreviewScroll(ScrollableContainer):
        class Scrolled(Message):
            def __init__(self, scroll: PreviewScroll) -> None:
                self.scroll = scroll
                super().__init__()

        def watch_scroll_y(self, old_value: float, new_value: float) -> None:
            super().watch_scroll_y(old_value, new_value)
            self.post_message(self.Scrolled(self))

    class CodePreviewScreen(Screen[None]):
        CSS = """
        #preview-title {
            padding: 1;
        }
        #preview-code {
            height: 1fr;
        }
        #preview-page-counter {
            height: 1;
            padding: 0 1;
            text-align: right;
        }
        #preview-content {
            width: auto;
        }
        """

        BINDINGS = [
            ("escape", "close_preview", "返回"),
            ("q", "close_preview", "返回"),
        ]

        def __init__(self, candidate: FileCandidate) -> None:
            super().__init__()
            self.candidate = candidate

        def compose(self) -> ComposeResult:
            yield Static(preview_title(self.candidate), id="preview-title", markup=False)
            yield PreviewScroll(
                Static(
                    preview_syntax(self.candidate),
                    id="preview-content",
                    markup=False,
                ),
                id="preview-code",
                can_focus=True,
            )
            yield Static(id="preview-page-counter", markup=False)
            yield Footer()

        def on_mount(self) -> None:
            self.query_one("#preview-code", PreviewScroll).focus()
            self._update_preview_page_counter()

        def on_resize(self) -> None:
            self.call_after_refresh(self._update_preview_page_counter)

        def on_preview_scroll_scrolled(self, _: PreviewScroll.Scrolled) -> None:
            self._update_preview_page_counter()

        def action_close_preview(self) -> None:
            self.dismiss()

        def _update_preview_page_counter(self) -> None:
            scroll = self.query_one("#preview-code", PreviewScroll)
            self.query_one("#preview-page-counter", Static).update(
                preview_page_counter(
                    len(preview_text(self.candidate).splitlines()),
                    scroll.size.height,
                    scroll.scroll_y,
                )
            )

    class ReviewApp(App[None]):
        CSS = """
        #summary {
            padding: 1;
        }
        DataTable {
            height: 1fr;
        }
        #position-counter {
            height: 1;
            padding: 0 1;
            text-align: right;
        }
        """

        BINDINGS = [
            ("space", "toggle_status", "切换"),
            ("i", "include", "纳入"),
            ("e", "exclude", "排除"),
            ("g", "generate", "生成"),
            ("p", "preview", "预览"),
            ("r", "refresh", "刷新"),
            ("q", "quit", "退出"),
        ]

        def compose(self) -> ComposeResult:
            yield Header()
            yield Static(id="summary", markup=False)
            yield DataTable(id="files")
            yield Static(id="position-counter", markup=False)
            yield Footer()

        def on_mount(self) -> None:
            self.title = "软著源码材料生成器"
            self.scan: ScanResult | None = None
            self.candidates_by_path: dict[str, FileCandidate] = {}
            self._load_scan()

        def action_refresh(self) -> None:
            self._load_scan()

        def action_toggle_status(self) -> None:
            candidate = self._current_candidate()
            if candidate is None:
                self._set_summary("没有可修改的文件")
                return
            next_status: ReviewStatus = (
                "excluded" if candidate.status == "included" else "included"
            )
            self._set_candidate_status(candidate, next_status)

        def action_include(self) -> None:
            candidate = self._current_candidate()
            if candidate is None:
                self._set_summary("没有可纳入的文件")
                return
            self._set_candidate_status(candidate, "included")

        def action_exclude(self) -> None:
            candidate = self._current_candidate()
            if candidate is None:
                self._set_summary("没有可排除的文件")
                return
            self._set_candidate_status(candidate, "excluded")

        def action_generate(self) -> None:
            if self.scan is None:
                self._set_summary("尚未完成扫描，无法生成")
                return
            try:
                result = generate_documents_from_scan(self.scan, out_dir, config)
            except SrcDocGenError as error:
                self._set_summary(f"导出失败：{error}")
                return
            message = f"已导出 {len(result.selection.lines)} 行源码到 {result.out_dir}"
            if result.selection.warning:
                message = f"{message} | {result.selection.warning}"
            self._set_summary(message)

        def action_preview(self) -> None:
            candidate = self._current_candidate()
            if candidate is None:
                self._set_summary("没有可预览的文件")
                return
            self.push_screen(CodePreviewScreen(candidate))

        def _load_scan(self) -> None:
            table = self.query_one("#files", DataTable)
            table.clear(columns=True)
            table.cursor_type = "row"
            table.add_column("文件路径", key="path")
            table.add_column("语言", key="language")
            table.add_column("过滤后行数", key="lines")
            table.add_column("业务分", key="business")
            table.add_column("风险分", key="risk")
            table.add_column("状态", key="status")
            table.add_column("原因", key="reason")
            try:
                scan = scan_repository(repo, config)
            except SrcDocGenError as error:
                self.scan = None
                self.candidates_by_path = {}
                self._set_summary(str(error))
                return
            self.scan = scan
            self.candidates_by_path = {
                candidate.path: candidate for candidate in scan.candidates
            }

            for candidate in sorted(
                scan.candidates,
                key=lambda item: (item.status != "included", -item.business_score, item.path),
            ):
                table.add_row(
                    display_path(candidate.path),
                    display_language(candidate.language),
                    str(candidate.filtered_line_count),
                    str(candidate.business_score),
                    str(candidate.risk_score),
                    display_status(candidate),
                    display_reason(candidate.reason),
                    key=candidate.path,
                )
            self._update_summary()
            self._update_position_counter()

        def on_data_table_row_highlighted(self, _: DataTable.RowHighlighted) -> None:
            self._update_position_counter()

        def _current_candidate(self) -> FileCandidate | None:
            table = self.query_one("#files", DataTable)
            if table.row_count == 0 or not table.is_valid_row_index(table.cursor_row):
                return None
            row = table.get_row_at(table.cursor_row)
            if not row:
                return None
            return self.candidates_by_path.get(_cell_plain_text(row[0]))

        def _set_candidate_status(
            self,
            candidate: FileCandidate,
            status: ReviewStatus,
        ) -> None:
            try:
                set_candidate_review_status(candidate, status)
            except ValueError as error:
                self._set_summary(f"修改失败：{error}")
                return
            sync_review_rule(config, candidate.path, status)
            if self.scan is None:
                self._set_summary("尚未完成扫描，无法保存配置")
                return
            try:
                save_config(self.scan.repo / DEFAULT_CONFIG_FILE, config)
            except OSError as error:
                self._set_summary(f"保存配置失败：{error}")
                return

            table = self.query_one("#files", DataTable)
            table.update_cell(candidate.path, "status", display_status(candidate))
            table.update_cell(
                candidate.path,
                "reason",
                display_reason(candidate.reason),
                update_width=True,
            )
            self._update_summary(
                f"{candidate.path} -> {display_status(candidate)}，已保存到 {DEFAULT_CONFIG_FILE}"
            )

        def _update_summary(self, message: str | None = None) -> None:
            if self.scan is None:
                self._set_summary(message or "尚未扫描")
                return
            included = sum(
                1 for item in self.scan.candidates if item.status == "included"
            )
            needs_review = sum(
                1 for item in self.scan.candidates if item.status == "needs-review"
            )
            excluded = sum(
                1 for item in self.scan.candidates if item.status == "excluded"
            )
            summary = (
                f"{self.scan.repo} | 模板={config.template} | 已纳入={included} "
                f"待复核={needs_review} 已排除={excluded}"
            )
            if message:
                summary = f"{summary} | {message}"
            self._set_summary(summary)

        def _set_summary(self, message: str) -> None:
            self.query_one("#summary", Static).update(message)

        def _update_position_counter(self) -> None:
            table = self.query_one("#files", DataTable)
            self.query_one("#position-counter", Static).update(
                position_counter(table.cursor_row, table.row_count)
            )

    ReviewApp().run()


def _cell_plain_text(value: object) -> str:
    if isinstance(value, Text):
        return value.plain
    return str(value)

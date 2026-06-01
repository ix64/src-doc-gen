from __future__ import annotations

from collections.abc import Callable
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
    "included": "✓ 已纳入",
    "excluded": "× 已排除",
    "needs-review": "? 待复核",
}

REASON_LABELS = {
    "binary file type": "二进制文件类型",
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

PREVIEW_BACKGROUND = "#272822"
PREVIEW_KEY_BINDINGS = (
    ("escape", "close_preview", "退出"),
    ("space", "toggle_status", "切换"),
)
MAIN_KEY_BINDINGS = (
    ("escape", "quit", "退出", False),
    ("space", "toggle_status", "切换", False),
    ("enter", "preview", "预览", False),
    ("c", "configure_metadata", "配置", False),
    ("g", "generate", "生成", False),
    ("r", "refresh", "刷新", False),
    ("s", "sort_current_column", "排序", False),
    ("left", "select_previous_column", "上一列", True),
    ("right", "select_next_column", "下一列", True),
)
FOOTER_KEY_ORDER = ("escape", "space", "enter", "c", "g", "r", "s", "left", "right")
FOOTER_KEY_ORDER_INDEX = {key: index for index, key in enumerate(FOOTER_KEY_ORDER)}

TABLE_COLUMNS = (
    ("path", "文件路径"),
    ("language", "语言"),
    ("lines", "过滤后行数"),
    ("business", "业务分"),
    ("risk", "风险分"),
    ("status", "状态"),
    ("reason", "原因"),
)

SORT_COLUMN_LABELS = dict(TABLE_COLUMNS)
SELECTED_HEADER_STYLE = "underline"

DESC_FIRST_SORT_COLUMNS = {"lines", "business", "risk"}
STATUS_SORT_ORDER = {
    "included": 0,
    "needs-review": 1,
    "excluded": 2,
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


def preview_syntax(candidate: FileCandidate, tab_width: int = 4) -> Syntax:
    return Syntax(
        preview_text(candidate),
        preview_lexer(candidate.language),
        line_numbers=True,
        word_wrap=False,
        tab_size=tab_width,
        background_color=PREVIEW_BACKGROUND,
    )


def default_sort_reverse(column: str) -> bool:
    return column in DESC_FIRST_SORT_COLUMNS


def toggle_sort_state(
    current_column: str | None,
    current_reverse: bool,
    selected_column: str,
) -> tuple[str, bool]:
    if selected_column == current_column:
        return selected_column, not current_reverse
    return selected_column, default_sort_reverse(selected_column)


def column_header_label(
    column: str,
    selected_column: str | None,
    sort_column: str | None,
    sort_reverse: bool,
) -> Text:
    direction = " "
    style = ""
    if column == sort_column:
        direction = "↓" if sort_reverse else "↑"
    if column == selected_column:
        style = SELECTED_HEADER_STYLE
    return Text(
        f"{SORT_COLUMN_LABELS.get(column, column)} {direction}",
        style=style,
    )


def clamp_column_index(index: int, column_count: int = len(TABLE_COLUMNS)) -> int:
    if column_count <= 0:
        return 0
    return min(max(index, 0), column_count - 1)


def move_column_selection(
    current_index: int,
    offset: int,
    column_count: int = len(TABLE_COLUMNS),
) -> int:
    return clamp_column_index(current_index + offset, column_count)


def column_key_at(index: int) -> str:
    return TABLE_COLUMNS[clamp_column_index(index)][0]


def header_sort_column_key(column_index: int) -> str:
    return column_key_at(column_index)


def footer_key_sort_key(key: str) -> tuple[int, str]:
    return (FOOTER_KEY_ORDER_INDEX.get(key, len(FOOTER_KEY_ORDER)), key)


def _invalidate_data_table_render_cache(table: object) -> None:
    update_count = getattr(table, "_update_count", None)
    if isinstance(update_count, int):
        setattr(table, "_update_count", update_count + 1)
    clear_caches = getattr(table, "_clear_caches", None)
    if callable(clear_caches):
        clear_caches()


def is_preview_column(column: str | None) -> bool:
    return column == "path"


def is_toggle_status_column(column: str | None) -> bool:
    return column == "status"


def sort_candidates(
    candidates: list[FileCandidate],
    column: str | None,
    reverse: bool,
) -> list[FileCandidate]:
    if column is None:
        return sorted(
            candidates,
            key=lambda item: (
                item.status != "included",
                -item.business_score,
                item.path.lower(),
            ),
        )
    by_path = sorted(candidates, key=lambda item: item.path.lower())
    return sorted(
        by_path,
        key=lambda item: _candidate_sort_value(item, column),
        reverse=reverse,
    )


def _candidate_sort_value(candidate: FileCandidate, column: str) -> object:
    if column == "path":
        return candidate.path.lower()
    if column == "language":
        return display_language(candidate.language).lower()
    if column == "lines":
        return candidate.filtered_line_count
    if column == "business":
        return candidate.business_score
    if column == "risk":
        return candidate.risk_score
    if column == "status":
        return STATUS_SORT_ORDER.get(candidate.status, len(STATUS_SORT_ORDER))
    if column == "reason":
        return display_reason(candidate.reason).lower()
    return candidate.path.lower()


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


def software_metadata_missing(config: AppConfig) -> bool:
    return not config.software_name.strip() or not config.software_version.strip()


def set_software_metadata(config: AppConfig, name: str, version: str) -> None:
    name = name.strip()
    version = version.strip()
    if not name or not version:
        raise ValueError("系统名称和版本号不能为空")
    config.software_name = name
    config.software_version = version


def generation_success_message(line_count: int, out_dir: Path, warning: str | None) -> str:
    message = f"已导出 {line_count} 行源码到 {out_dir}"
    if warning:
        message = f"{message}\n{warning}"
    return message


def _add_unique(values: list[str], value: str) -> None:
    if value not in values:
        values.append(value)


def _remove_value(values: list[str], value: str) -> None:
    while value in values:
        values.remove(value)


def run_tui(repo: Path, out_dir: Path, config: AppConfig) -> None:
    from textual import events
    from textual.app import App, ComposeResult
    from textual.binding import Binding
    from textual.containers import Container, Horizontal, ScrollableContainer
    from textual.coordinate import Coordinate
    from textual.screen import ModalScreen
    from textual.widgets import Button, DataTable, Footer, Header, Input, Static
    from textual.widgets._footer import FooterKey

    class OrderedFooter(Footer):
        def compose(self) -> ComposeResult:
            if not self._bindings_ready:
                return
            active_bindings = sorted(
                self.screen.active_bindings.values(),
                key=lambda active: footer_key_sort_key(active.binding.key),
            )
            bindings = [
                (binding, enabled, tooltip)
                for (_node, binding, enabled, tooltip) in active_bindings
                if binding.show
            ]
            self.styles.grid_size_columns = len(bindings)
            for binding, enabled, tooltip in bindings:
                yield FooterKey(
                    binding.key,
                    self.app.get_key_display(binding),
                    binding.description,
                    binding.action,
                    disabled=not enabled,
                    tooltip=tooltip,
                ).data_bind(compact=Footer.compact)

    class ReviewDataTable(DataTable):
        def action_select_cursor(self) -> None:
            self.app.action_preview()

        async def _on_click(self, event: events.Click) -> None:
            meta = event.style.meta
            row_index = meta.get("row")
            column_index = meta.get("column")
            body_cell_clicked = (
                isinstance(row_index, int)
                and isinstance(column_index, int)
                and row_index >= 0
                and column_index >= 0
                and self.is_valid_row_index(row_index)
                and self.is_valid_column_index(column_index)
            )
            coordinate = (
                Coordinate(row_index, column_index) if body_cell_clicked else None
            )

            if coordinate is None:
                return
            # Textual dispatches both this handler and DataTable's base click handler.
            # Do not call super() here; doing so posts header events twice.
            cell_key = self.coordinate_to_cell_key(coordinate)
            self.post_message(
                DataTable.CellSelected(
                    self,
                    self.get_cell_at(coordinate),
                    coordinate=coordinate,
                    cell_key=cell_key,
                )
            )

    class CodePreviewScreen(ModalScreen[None]):
        CSS = """
        #preview-title {
            padding: 1;
        }
        #preview-code {
            height: 1fr;
            background: #272822;
        }
        #preview-content {
            width: auto;
            background: #272822;
        }
        """

        BINDINGS = list(PREVIEW_KEY_BINDINGS)

        def __init__(
            self,
            candidate: FileCandidate,
            on_toggle_status: Callable[[FileCandidate], bool],
        ) -> None:
            super().__init__()
            self.candidate = candidate
            self.tab_width = config.tab_width
            self.on_toggle_status = on_toggle_status

        def compose(self) -> ComposeResult:
            yield Static(preview_title(self.candidate), id="preview-title", markup=False)
            yield ScrollableContainer(
                Static(
                    preview_syntax(self.candidate, self.tab_width),
                    id="preview-content",
                    markup=False,
                ),
                id="preview-code",
                can_focus=True,
            )
            yield OrderedFooter()

        def on_mount(self) -> None:
            self.query_one("#preview-code", ScrollableContainer).focus()

        def action_close_preview(self) -> None:
            self.dismiss()

        def action_toggle_status(self) -> None:
            if self.on_toggle_status(self.candidate):
                self.query_one("#preview-title", Static).update(
                    preview_title(self.candidate)
                )

    class SoftwareMetadataScreen(ModalScreen[None]):
        CSS = """
        SoftwareMetadataScreen {
            align: center middle;
        }
        #metadata-dialog {
            width: 68;
            height: auto;
            padding: 1 2;
            border: round $accent;
            background: $surface;
        }
        #metadata-title {
            text-style: bold;
            margin-bottom: 1;
        }
        .metadata-label {
            margin-top: 1;
        }
        #metadata-error {
            color: $error;
            min-height: 1;
            margin-top: 1;
        }
        #metadata-actions {
            height: auto;
            align-horizontal: right;
            margin-top: 1;
        }
        """

        BINDINGS = [
            Binding("enter", "save_metadata", "保存", priority=True),
            ("ctrl+s", "save_metadata", "保存"),
            Binding("escape", "cancel_metadata", "取消", priority=True),
            Binding("tab", "focus_next", "下一项", show=False),
            Binding("shift+tab", "focus_previous", "上一项", show=False),
        ]

        def __init__(
            self,
            config: AppConfig,
            config_path: Path,
            on_saved: Callable[[], None],
            required: bool,
        ) -> None:
            super().__init__()
            self.config = config
            self.config_path = config_path
            self.on_saved = on_saved
            self.required = required

        def compose(self) -> ComposeResult:
            buttons = [Button("保存", id="metadata-save", variant="primary")]
            if not self.required:
                buttons.append(Button("取消", id="metadata-cancel"))
            yield Container(
                Static("配置系统信息", id="metadata-title", markup=False),
                Static("系统名称", classes="metadata-label", markup=False),
                Input(value=self.config.software_name, id="software-name"),
                Static("版本号", classes="metadata-label", markup=False),
                Input(value=self.config.software_version, id="software-version"),
                Static("", id="metadata-error", markup=False),
                Horizontal(
                    *buttons,
                    id="metadata-actions",
                ),
                id="metadata-dialog",
            )

        def on_mount(self) -> None:
            field_id = (
                "#software-name"
                if not self.config.software_name.strip()
                else "#software-version"
            )
            self.query_one(field_id, Input).focus()

        def on_button_pressed(self, event: Button.Pressed) -> None:
            if event.button.id == "metadata-save":
                self._save_metadata()
            elif event.button.id == "metadata-cancel":
                self.action_cancel_metadata()

        def on_input_submitted(self, _event: Input.Submitted) -> None:
            self._save_metadata()

        def action_save_metadata(self) -> None:
            self._save_metadata()

        def action_cancel_metadata(self) -> None:
            if self.required:
                self.query_one("#metadata-error", Static).update(
                    "请填写系统名称和版本号"
                )
                return
            self.dismiss()

        def action_focus_next(self) -> None:
            self.focus_next()

        def action_focus_previous(self) -> None:
            self.focus_previous()

        def _save_metadata(self) -> None:
            name_input = self.query_one("#software-name", Input)
            version_input = self.query_one("#software-version", Input)
            try:
                set_software_metadata(self.config, name_input.value, version_input.value)
                save_config(self.config_path, self.config)
            except (OSError, ValueError) as error:
                self.query_one("#metadata-error", Static).update(f"保存失败：{error}")
                if not name_input.value.strip():
                    name_input.focus()
                elif not version_input.value.strip():
                    version_input.focus()
                return
            self.dismiss()
            self.on_saved()

    class MessageDialogScreen(ModalScreen[None]):
        CSS = """
        MessageDialogScreen {
            align: center middle;
        }
        #message-dialog {
            width: 72;
            height: auto;
            padding: 1 2;
            border: round $success;
            background: $surface;
        }
        #message-title {
            text-style: bold;
            margin-bottom: 1;
        }
        #message-body {
            margin-bottom: 1;
        }
        #message-actions {
            height: auto;
            align-horizontal: right;
        }
        """

        BINDINGS = [
            Binding("enter", "close_dialog", "关闭", priority=True),
            Binding("escape", "close_dialog", "关闭", priority=True),
        ]

        def __init__(self, title: str, message: str) -> None:
            super().__init__()
            self.dialog_title = title
            self.message = message

        def compose(self) -> ComposeResult:
            yield Container(
                Static(self.dialog_title, id="message-title", markup=False),
                Static(self.message, id="message-body", markup=False),
                Horizontal(
                    Button("确定", id="message-close", variant="primary"),
                    id="message-actions",
                ),
                id="message-dialog",
            )

        def on_mount(self) -> None:
            self.query_one("#message-close", Button).focus()

        def on_button_pressed(self, event: Button.Pressed) -> None:
            if event.button.id == "message-close":
                self.dismiss()

        def action_close_dialog(self) -> None:
            self.dismiss()

    class ReviewApp(App[None]):
        CSS = """
        #summary {
            padding: 1;
        }
        DataTable {
            height: 1fr;
        }
        """

        BINDINGS = [
            Binding(key, action, label, priority=True)
            if priority
            else (key, action, label)
            for key, action, label, priority in MAIN_KEY_BINDINGS
        ]

        def compose(self) -> ComposeResult:
            yield Header()
            yield Static(id="summary", markup=False)
            yield ReviewDataTable(id="files")
            yield OrderedFooter()

        def on_mount(self) -> None:
            self.title = "软著源码材料生成器"
            self.scan: ScanResult | None = None
            self.candidates_by_path: dict[str, FileCandidate] = {}
            self.selected_column_index = 0
            self.sort_column: str | None = None
            self.sort_reverse = False
            if software_metadata_missing(config):
                self._set_summary("请先填写软件名称和版本号")
                self.push_screen(
                    SoftwareMetadataScreen(
                        config,
                        repo / DEFAULT_CONFIG_FILE,
                        self._load_scan,
                        required=True,
                    )
                )
                return
            self._load_scan()

        def action_configure_metadata(self) -> None:
            self.push_screen(
                SoftwareMetadataScreen(
                    config,
                    repo / DEFAULT_CONFIG_FILE,
                    self._metadata_saved,
                    required=False,
                )
            )

        def action_select_previous_column(self) -> None:
            self._select_column_index(
                move_column_selection(self.selected_column_index, -1)
            )

        def action_select_next_column(self) -> None:
            self._select_column_index(
                move_column_selection(self.selected_column_index, 1)
            )

        def action_refresh(self) -> None:
            selected = self._current_candidate()
            self._load_scan(selected.path if selected else None)

        def action_toggle_status(self) -> None:
            candidate = self._current_candidate()
            if candidate is None:
                self._set_summary("没有可修改的文件")
                return
            self._toggle_candidate_status(candidate)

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
            message = generation_success_message(
                len(result.selection.lines),
                result.out_dir,
                result.selection.warning,
            )
            self.push_screen(MessageDialogScreen("导出成功", message))

        def _metadata_saved(self) -> None:
            self._update_summary(f"系统信息已保存到 {DEFAULT_CONFIG_FILE}")

        def action_preview(self) -> None:
            candidate = self._current_candidate()
            if candidate is None:
                self._set_summary("没有可预览的文件")
                return
            self._open_preview(candidate)

        def action_sort_current_column(self) -> None:
            column = self._current_column_key()
            self._sort_by_column(column, self.selected_column_index)

        def on_data_table_header_selected(
            self,
            event: DataTable.HeaderSelected,
        ) -> None:
            self._sort_by_column(
                header_sort_column_key(event.column_index),
                event.column_index,
            )

        def on_data_table_cell_selected(self, event: DataTable.CellSelected) -> None:
            self._select_column_index(event.coordinate.column)
            candidate = self.candidates_by_path.get(event.cell_key.row_key.value)
            if candidate is None:
                self._set_summary("没有可修改的文件")
                return
            column = event.cell_key.column_key.value
            if is_preview_column(column):
                self._open_preview(candidate)
                return
            if is_toggle_status_column(column):
                self._toggle_candidate_status(candidate)
                return

        def _open_preview(self, candidate: FileCandidate) -> None:
            self.push_screen(CodePreviewScreen(candidate, self._toggle_candidate_status))

        def _toggle_candidate_status(self, candidate: FileCandidate) -> bool:
            next_status: ReviewStatus = (
                "excluded" if candidate.status == "included" else "included"
            )
            return self._set_candidate_status(candidate, next_status)

        def _sort_by_column(
            self,
            column: str | None,
            selected_column: int,
        ) -> None:
            if column is None or column not in SORT_COLUMN_LABELS:
                self._set_summary("当前列不支持排序")
                return
            selected = self._current_candidate()
            self.selected_column_index = clamp_column_index(selected_column)
            self.sort_column, self.sort_reverse = toggle_sort_state(
                self.sort_column,
                self.sort_reverse,
                column,
            )
            self._render_table(
                selected.path if selected else None,
                selected_column,
            )
            self._update_summary()

        def _load_scan(self, selected_path: str | None = None) -> None:
            table = self.query_one("#files", DataTable)
            table.clear(columns=True)
            table.cursor_type = "row"
            selected_column = self._current_column_key()
            for column, _label in TABLE_COLUMNS:
                table.add_column(
                    column_header_label(
                        column,
                        selected_column,
                        self.sort_column,
                        self.sort_reverse,
                    ),
                    key=column,
                )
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
            self._render_table(selected_path)
            self._update_summary()

        def _render_table(
            self,
            selected_path: str | None = None,
            selected_column: int | None = None,
        ) -> None:
            if self.scan is None:
                return
            table = self.query_one("#files", DataTable)
            column = (
                clamp_column_index(selected_column)
                if selected_column is not None
                else clamp_column_index(self.selected_column_index)
            )
            self.selected_column_index = column
            table.clear(columns=False)
            selected_row = 0
            for row_index, candidate in enumerate(
                sort_candidates(self.scan.candidates, self.sort_column, self.sort_reverse)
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
                if candidate.path == selected_path:
                    selected_row = row_index
            if table.row_count:
                table.move_cursor(
                    row=selected_row,
                    column=min(column, max(len(table.columns) - 1, 0)),
                    scroll=True,
                )
            self._render_table_headers()

        def _select_column_index(self, selected_column: int) -> None:
            self.selected_column_index = clamp_column_index(selected_column)
            table = self.query_one("#files", DataTable)
            if table.row_count:
                table.move_cursor(
                    row=table.cursor_row,
                    column=self.selected_column_index,
                    scroll=True,
                )
            self._render_table_headers()

        def _render_table_headers(self) -> None:
            table = self.query_one("#files", DataTable)
            selected_column = self._current_column_key()
            for index, column in enumerate(table.ordered_columns):
                column.label = column_header_label(
                    column.key.value,
                    selected_column,
                    self.sort_column,
                    self.sort_reverse,
                )
            _invalidate_data_table_render_cache(table)
            table.refresh()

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
        ) -> bool:
            try:
                set_candidate_review_status(candidate, status)
            except ValueError as error:
                self._set_summary(f"修改失败：{error}")
                return False
            sync_review_rule(config, candidate.path, status)
            if self.scan is None:
                self._set_summary("尚未完成扫描，无法保存配置")
                return False
            try:
                save_config(self.scan.repo / DEFAULT_CONFIG_FILE, config)
            except OSError as error:
                self._set_summary(f"保存配置失败：{error}")
                return False

            table = self.query_one("#files", DataTable)
            table.update_cell(candidate.path, "status", display_status(candidate))
            table.update_cell(
                candidate.path,
                "reason",
                display_reason(candidate.reason),
                update_width=True,
            )
            self._render_table(candidate.path)
            self._update_summary(
                f"{candidate.path} -> {display_status(candidate)}，已保存到 {DEFAULT_CONFIG_FILE}"
            )
            return True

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

        def _current_column_key(self) -> str | None:
            if not TABLE_COLUMNS:
                return None
            return column_key_at(self.selected_column_index)

    ReviewApp().run()


def _cell_plain_text(value: object) -> str:
    if isinstance(value, Text):
        return value.plain
    return str(value)

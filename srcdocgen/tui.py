from __future__ import annotations

from pathlib import Path

from .config import AppConfig
from .errors import SrcDocGenError
from .export import generate_documents
from .models import FileCandidate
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
    "no non-comment source lines": "无非注释源码行",
    "unknown lexer": "未识别词法分析器",
    "unknown source language": "未识别源码语言",
}


def display_status(candidate: FileCandidate) -> str:
    return STATUS_LABELS.get(candidate.status, candidate.status)


def display_reason(reason: str) -> str:
    if reason.startswith("matched exclude glob: "):
        return f"匹配排除规则：{reason.removeprefix('matched exclude glob: ')}"
    return REASON_LABELS.get(reason, reason)


def run_tui(repo: Path, out_dir: Path, config: AppConfig) -> None:
    from textual.app import App, ComposeResult
    from textual.widgets import DataTable, Footer, Header, Static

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
            ("g", "generate", "生成"),
            ("r", "refresh", "刷新"),
            ("q", "quit", "退出"),
        ]

        def compose(self) -> ComposeResult:
            yield Header()
            yield Static(id="summary")
            yield DataTable(id="files")
            yield Footer()

        def on_mount(self) -> None:
            self.title = "软著源码材料生成器"
            self._load_scan()

        def action_refresh(self) -> None:
            self._load_scan()

        def action_generate(self) -> None:
            summary = self.query_one("#summary", Static)
            try:
                result = generate_documents(repo, out_dir, config)
            except SrcDocGenError as error:
                summary.update(f"导出失败：{error}")
                return
            summary.update(
                f"已导出 {len(result.selection.lines)} 行源码到 {result.out_dir}"
            )

        def _load_scan(self) -> None:
            summary = self.query_one("#summary", Static)
            table = self.query_one("#files", DataTable)
            table.clear(columns=True)
            table.add_columns(
                "文件路径",
                "语言",
                "过滤后行数",
                "业务分",
                "风险分",
                "状态",
                "原因",
            )
            try:
                scan = scan_repository(repo, config)
            except SrcDocGenError as error:
                summary.update(str(error))
                return

            included = sum(1 for item in scan.candidates if item.status == "included")
            needs_review = sum(
                1 for item in scan.candidates if item.status == "needs-review"
            )
            excluded = sum(1 for item in scan.candidates if item.status == "excluded")
            summary.update(
                f"{scan.repo} | 模板={config.template} | 已纳入={included} "
                f"待复核={needs_review} 已排除={excluded}"
            )
            for candidate in sorted(
                scan.candidates,
                key=lambda item: (item.status != "included", -item.business_score, item.path),
            ):
                table.add_row(
                    candidate.path,
                    candidate.language,
                    str(candidate.filtered_line_count),
                    str(candidate.business_score),
                    str(candidate.risk_score),
                    display_status(candidate),
                    display_reason(candidate.reason),
                )

    ReviewApp().run()

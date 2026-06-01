from __future__ import annotations

from pathlib import Path

from .config import AppConfig
from .errors import SrcDocGenError
from .export import generate_documents
from .scanner import scan_repository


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
            ("g", "generate", "Generate"),
            ("r", "refresh", "Refresh"),
            ("q", "quit", "Quit"),
        ]

        def compose(self) -> ComposeResult:
            yield Header()
            yield Static(id="summary")
            yield DataTable(id="files")
            yield Footer()

        def on_mount(self) -> None:
            self.title = "srcdocgen"
            self._load_scan()

        def action_refresh(self) -> None:
            self._load_scan()

        def action_generate(self) -> None:
            summary = self.query_one("#summary", Static)
            try:
                result = generate_documents(repo, out_dir, config)
            except SrcDocGenError as error:
                summary.update(f"Export failed: {error}")
                return
            summary.update(
                f"Exported {len(result.selection.lines)} lines to {result.out_dir}"
            )

        def _load_scan(self) -> None:
            summary = self.query_one("#summary", Static)
            table = self.query_one("#files", DataTable)
            table.clear(columns=True)
            table.add_columns(
                "Path",
                "Language",
                "Lines",
                "Business",
                "Risk",
                "Status",
                "Reason",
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
                f"{scan.repo} | template={config.template} | included={included} "
                f"needs-review={needs_review} excluded={excluded}"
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
                    candidate.status,
                    candidate.reason,
                )

    ReviewApp().run()

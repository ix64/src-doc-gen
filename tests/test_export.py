import json
import subprocess
from pathlib import Path
from zipfile import ZipFile

from srcdocgen.config import AppConfig
from srcdocgen.export import (
    _compact_line_ranges,
    _draw_pdf_header,
    _format_pdf_source_line,
    _page_label,
    generate_documents,
    generate_documents_from_scan,
)
from srcdocgen.scanner import scan_repository


def test_generate_documents_writes_all_artifacts(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    source = repo / "service.py"
    source.write_text(
        "\n".join(f"def service_{index}(): return {index}" for index in range(1, 15)),
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "service.py"], cwd=repo, check=True, capture_output=True)

    out_dir = tmp_path / "out"
    result = generate_documents(
        repo,
        out_dir,
        AppConfig(page_count=2, lines_per_page=5, max_lines_per_file=20),
    )

    assert result.pdf_path.exists()
    assert result.docx_path.exists()
    assert result.manifest_path.exists()
    assert not (out_dir / "selection.yml").exists()

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))

    assert manifest["line_count"] == 10
    assert manifest["artifacts"]["source-code.pdf"]
    assert manifest["artifacts"]["source-code.docx"]
    assert manifest["files"][0]["line_ranges"] == ["1-14"]
    assert "line_map" not in manifest["files"][0]


def test_compact_line_ranges_uses_ranges_for_consecutive_numbers() -> None:
    assert _compact_line_ranges([]) == []
    assert _compact_line_ranges([3]) == ["3"]
    assert _compact_line_ranges([1, 2, 3, 7, 9, 10, 11]) == [
        "1-3",
        "7",
        "9-11",
    ]


def test_generated_documents_include_header_metadata_and_page_numbers(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    (repo / "service.py").write_text(
        "\n".join(f"def service_{index}(): return {index}" for index in range(1, 15)),
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "service.py"], cwd=repo, check=True, capture_output=True)

    result = generate_documents(
        repo,
        tmp_path / "out",
        AppConfig(
            software_name="测试软件",
            software_version="V1.0",
            page_count=2,
            lines_per_page=5,
            max_lines_per_file=20,
        ),
    )

    with ZipFile(result.docx_path) as archive:
        header_xml = "\n".join(
            archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.startswith("word/header")
        )
        footer_xml = "\n".join(
            archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.startswith("word/footer")
        )

    assert "软件名称：测试软件" in header_xml
    assert "版本号：V1.0" in header_xml
    assert "1 / 2" in header_xml
    assert "2 / 2" in header_xml
    assert "w:bottom" in header_xml
    assert "1 / 2" not in footer_xml
    assert "2 / 2" not in footer_xml


def test_pdf_header_uses_metadata_page_number_and_rule() -> None:
    class FakePdf:
        def __init__(self) -> None:
            self.font_calls: list[tuple[str, float]] = []
            self.left_text_calls: list[tuple[float, float, str]] = []
            self.right_text_calls: list[tuple[float, float, str]] = []
            self.line_width_calls: list[float] = []
            self.line_calls: list[tuple[float, float, float, float]] = []

        def setFont(self, font_name: str, font_size: float) -> None:
            self.font_calls.append((font_name, font_size))

        def drawString(self, x: float, y: float, text: str) -> None:
            self.left_text_calls.append((x, y, text))

        def drawRightString(self, x: float, y: float, text: str) -> None:
            self.right_text_calls.append((x, y, text))

        def setLineWidth(self, width: float) -> None:
            self.line_width_calls.append(width)

        def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
            self.line_calls.append((x1, y1, x2, y2))

    pdf = FakePdf()
    _draw_pdf_header(
        pdf,
        page_width=595,
        page_height=842,
        margin_x=36,
        rule_y=800,
        font_name="Courier",
        font_size=9,
        config=AppConfig(software_name="测试软件", software_version="V1.0"),
        page_index=1,
        page_count=3,
    )

    assert _page_label(1, 3) == "2 / 3"
    assert pdf.font_calls == [("Courier", 8.0)]
    assert pdf.left_text_calls == [(36, 814, "软件名称：测试软件  版本号：V1.0")]
    assert pdf.right_text_calls == [(559, 814, "2 / 3")]
    assert pdf.line_width_calls == [0.5]
    assert pdf.line_calls == [(36, 800, 559, 800)]


def test_pdf_source_line_expands_tabs_before_line_number_prefix() -> None:
    assert _format_pdf_source_line(1, "\treturn value", tab_width=4) == (
        "0001     return value"
    )
    assert _format_pdf_source_line(2, "a\tb\tc", tab_width=2) == "0002 a b c"
    assert "\t" not in _format_pdf_source_line(3, "call(\targ)", tab_width=4)


def test_generate_documents_from_scan_respects_modified_status(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    (repo / "first.py").write_text(
        "\n".join(f"def first_{index}(): return {index}" for index in range(1, 8)),
        encoding="utf-8",
    )
    (repo / "second.py").write_text(
        "\n".join(f"def second_{index}(): return {index}" for index in range(1, 8)),
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", "first.py", "second.py"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    config = AppConfig(page_count=1, lines_per_page=5)
    scan = scan_repository(repo, config)
    by_path = {candidate.path: candidate for candidate in scan.candidates}
    by_path["first.py"].status = "excluded"
    by_path["first.py"].reason = "manual exclude from TUI"

    result = generate_documents_from_scan(scan, tmp_path / "out", config)

    assert {line.path for line in result.selection.lines} == {"second.py"}
    assert by_path["first.py"].selected_line_count == 0
    assert by_path["second.py"].selected_line_count == 5


def test_generate_documents_writes_all_lines_for_short_project(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    (repo / "small.py").write_text(
        "\n".join(f"def small_{index}(): return {index}" for index in range(1, 8)),
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "small.py"], cwd=repo, check=True, capture_output=True)

    result = generate_documents(
        repo,
        tmp_path / "out",
        AppConfig(page_count=3, lines_per_page=5),
    )
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))

    assert result.selection.available_line_count == 7
    assert len(result.selection.lines) == 7
    assert result.selection.output_page_count == 2
    assert result.selection.warning == "过滤后源码仅 7 行，少于默认要求 15 行；建议上传全部源代码。"
    assert manifest["line_count"] == 7
    assert manifest["output_page_count"] == 2
    assert manifest["warning"] == result.selection.warning

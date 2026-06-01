import json
import subprocess
from pathlib import Path

import yaml

from srcdocgen.config import AppConfig
from srcdocgen.export import generate_documents, generate_documents_from_scan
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
    assert result.selection_path.exists()

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    selection = yaml.safe_load(result.selection_path.read_text(encoding="utf-8"))

    assert manifest["line_count"] == 10
    assert manifest["artifacts"]["source-code.pdf"]
    assert manifest["artifacts"]["source-code.docx"]
    assert selection["files"][0]["selected_line_count"] == 10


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

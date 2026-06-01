import json
import subprocess
from pathlib import Path

import yaml

from srcdocgen.config import AppConfig
from srcdocgen.export import generate_documents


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

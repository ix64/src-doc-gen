import subprocess
from pathlib import Path

from srcdocgen.config import config_for_template
from srcdocgen.models import MANUAL_EXCLUDE_REASON, MANUAL_INCLUDE_REASON
from srcdocgen.scanner import scan_repository


def test_scan_repository_filters_tracked_source(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "service.py").write_text(
        "class Service:\n"
        "    # removed\n"
        "    def handle(self):\n"
        "        return 'ok'\n",
        encoding="utf-8",
    )
    (tmp_path / "package-lock.json").write_text("{}", encoding="utf-8")
    subprocess.run(
        ["git", "add", "src/service.py", "package-lock.json"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("python"))

    by_path = {candidate.path: candidate for candidate in result.candidates}
    assert by_path["src/service.py"].status == "included"
    assert by_path["src/service.py"].filtered_line_count == 3
    assert by_path["package-lock.json"].language == "lock-file"
    assert by_path["package-lock.json"].status == "excluded"
    assert by_path["package-lock.json"].reason == "matched exclude glob: **/package-lock.json"


def test_scan_repository_keeps_lines_for_excluded_source(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "service_test.py").write_text(
        "def test_service():\n"
        "    # removed\n"
        "    assert True\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", "tests/service_test.py"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("python"))
    candidate = result.candidates[0]

    assert candidate.status == "excluded"
    assert candidate.reason == "matched exclude glob: **/tests/**"
    assert candidate.filtered_line_count == 2
    assert candidate.lines == ["def test_service():", "    assert True"]


def test_scan_repository_recognizes_markdown_as_excluded_document(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "README.md").write_text(
        "# Project\n\nThis is documentation.\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", "README.md"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    candidate = result.candidates[0]

    assert candidate.language == "markdown"
    assert candidate.status == "excluded"
    assert candidate.reason == "matched exclude glob: **/*.md"
    assert candidate.filtered_line_count == 2


def test_scan_repository_recognizes_dot_rule_files_without_dropping_dot(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / ".gitignore").write_text(
        "__pycache__/\n*.pyc\n",
        encoding="utf-8",
    )
    (tmp_path / ".dockerignore").write_text(
        ".venv/\ndist/\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", ".gitignore", ".dockerignore"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert set(by_path) == {".dockerignore", ".gitignore"}
    assert by_path[".gitignore"].language == "ignore-rules"
    assert by_path[".gitignore"].status == "excluded"
    assert by_path[".gitignore"].reason == "matched exclude glob: **/.gitignore"
    assert by_path[".dockerignore"].language == "ignore-rules"
    assert by_path[".dockerignore"].status == "excluded"


def test_scan_repository_recognizes_config_files_as_excluded(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    files = {
        "pyproject.toml": "[project]\nname = \"demo\"\n",
        "compose.yml": "services: {}\n",
        "workflow.yaml": "name: ci\n",
    }
    for relative_path, content in files.items():
        (tmp_path / relative_path).write_text(content, encoding="utf-8")
    subprocess.run(
        ["git", "add", *files],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert by_path["pyproject.toml"].language == "config-file"
    assert by_path["pyproject.toml"].status == "excluded"
    assert by_path["pyproject.toml"].reason == "matched exclude glob: **/*.toml"
    assert by_path["compose.yml"].language == "config-file"
    assert by_path["compose.yml"].status == "excluded"
    assert by_path["compose.yml"].reason == "matched exclude glob: **/*.yml"
    assert by_path["workflow.yaml"].language == "config-file"
    assert by_path["workflow.yaml"].status == "excluded"
    assert by_path["workflow.yaml"].reason == "matched exclude glob: **/*.yaml"


def test_scan_repository_recognizes_stylesheet_files(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    styles_dir = tmp_path / "styles"
    styles_dir.mkdir()
    files = {
        "styles/app.css": "/* removed */\n.button { color: red; }\n",
        "styles/app.scss": "// removed\n$primary: red;\n.button { color: $primary; }\n",
        "styles/app.sass": "// removed\n$primary: red\n.button\n  color: $primary\n",
        "styles/app.less": "// removed\n@primary: red;\n.button { color: @primary; }\n",
    }
    for relative_path, content in files.items():
        (tmp_path / relative_path).write_text(content, encoding="utf-8")
    subprocess.run(
        ["git", "add", *files],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert by_path["styles/app.css"].language == "css"
    assert by_path["styles/app.css"].status == "included"
    assert by_path["styles/app.scss"].language == "scss"
    assert by_path["styles/app.scss"].status == "included"
    assert by_path["styles/app.sass"].language == "sass"
    assert by_path["styles/app.sass"].status == "included"
    assert by_path["styles/app.less"].language == "less"
    assert by_path["styles/app.less"].status == "included"
    assert all(candidate.reason != "unknown source language" for candidate in by_path.values())


def test_scan_repository_excludes_plain_text_data_and_font_files(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "notes.txt").write_text("plain text\n", encoding="utf-8")
    (tmp_path / "data.json").write_text('{"ok": true}\n', encoding="utf-8")
    (tmp_path / "font.ttf").write_bytes(b"\0binary")
    (tmp_path / "font.otf").write_bytes(b"\0binary")
    subprocess.run(
        ["git", "add", "notes.txt", "data.json", "font.ttf", "font.otf"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert by_path["notes.txt"].language == "plain-text"
    assert by_path["notes.txt"].status == "excluded"
    assert by_path["notes.txt"].reason == "matched exclude glob: **/*.txt"
    assert by_path["data.json"].language == "data-file"
    assert by_path["data.json"].status == "excluded"
    assert by_path["data.json"].reason == "matched exclude glob: **/*.json"
    assert by_path["font.ttf"].language == "binary"
    assert by_path["font.ttf"].status == "excluded"
    assert by_path["font.ttf"].reason == "matched exclude glob: **/*.ttf"
    assert by_path["font.otf"].language == "binary"
    assert by_path["font.otf"].status == "excluded"
    assert by_path["font.otf"].reason == "matched exclude glob: **/*.otf"


def test_scan_repository_excludes_document_binary_file_types(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    files = {
        "source-code.doc": b"\0doc",
        "source-code.docx": b"PK\0docx",
        "slides.ppt": b"\0ppt",
        "slides.pptx": b"PK\0pptx",
        "report.pdf": b"%PDF-1.7\0",
        "sheet.xls": b"\0xls",
        "sheet.xlsx": b"PK\0xlsx",
    }
    for relative_path, content in files.items():
        (tmp_path / relative_path).write_bytes(content)
    subprocess.run(
        ["git", "add", *files],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    for relative_path in files:
        assert by_path[relative_path].language == "binary"
        assert by_path[relative_path].status == "excluded"
    assert by_path["source-code.doc"].reason == "matched exclude glob: **/*.doc"
    assert by_path["source-code.docx"].reason == "matched exclude glob: **/*.docx"
    assert by_path["slides.ppt"].reason == "matched exclude glob: **/*.ppt"
    assert by_path["slides.pptx"].reason == "matched exclude glob: **/*.pptx"
    assert by_path["report.pdf"].reason == "matched exclude glob: **/*.pdf"
    assert by_path["sheet.xls"].reason == "matched exclude glob: **/*.xls"
    assert by_path["sheet.xlsx"].reason == "matched exclude glob: **/*.xlsx"


def test_scan_repository_excludes_binary_language_without_matching_glob(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "report.pdf").write_bytes(b"%PDF-1.7\nreadable header\n")
    subprocess.run(
        ["git", "add", "report.pdf"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    config = config_for_template("generic")
    config.exclude_globs = []

    result = scan_repository(tmp_path, config)
    candidate = result.candidates[0]

    assert candidate.language == "binary"
    assert candidate.status == "excluded"
    assert candidate.reason == "binary file type"


def test_scan_repository_excludes_lock_files(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / ".python-version").write_text("3.12\n", encoding="utf-8")
    (tmp_path / ".node-version").write_text("22\n", encoding="utf-8")
    (tmp_path / "custom.lock").write_text("locked\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", ".python-version", ".node-version", "custom.lock"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert by_path[".python-version"].language == "lock-file"
    assert by_path[".python-version"].status == "excluded"
    assert by_path[".python-version"].reason == "matched exclude glob: **/.python-version"
    assert by_path[".node-version"].language == "lock-file"
    assert by_path[".node-version"].status == "excluded"
    assert by_path["custom.lock"].language == "lock-file"
    assert by_path["custom.lock"].status == "excluded"
    assert by_path["custom.lock"].reason == "matched exclude glob: **/*.lock"


def test_scan_repository_excludes_files_with_generated_header(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    files = {
        "app/(console)/zones/[zoneId]/publishing/page.tsx": (
            '// @generated by protoc-gen-connect-query v2.2.0 with parameter "target=ts"\n'
            "export const getAccount = AccountAdminService.method.getAccount;\n"
        ),
        "rpc/sparkid/v1/admin_service.pb.go": (
            "// Code generated by protoc-gen-go. DO NOT EDIT.\n"
            "package sparkidv1\n"
        ),
        "ddl/ent/backupcodeset_create.go": (
            "// Code generated by ent, DO NOT EDIT.\n"
            "package ent\n"
        ),
    }
    for relative_path, content in files.items():
        file_path = tmp_path / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
    subprocess.run(
        ["git", "add", *files],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    result = scan_repository(tmp_path, config_for_template("generic"))
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert by_path[
        "app/(console)/zones/[zoneId]/publishing/page.tsx"
    ].language == "tsx"
    assert by_path[
        "app/(console)/zones/[zoneId]/publishing/page.tsx"
    ].status == "excluded"
    assert by_path[
        "app/(console)/zones/[zoneId]/publishing/page.tsx"
    ].reason == "generated file marker"
    assert by_path["rpc/sparkid/v1/admin_service.pb.go"].language == "go"
    assert by_path["rpc/sparkid/v1/admin_service.pb.go"].status == "excluded"
    assert by_path["rpc/sparkid/v1/admin_service.pb.go"].reason == "generated file marker"
    assert by_path["ddl/ent/backupcodeset_create.go"].language == "go"
    assert by_path["ddl/ent/backupcodeset_create.go"].status == "excluded"
    assert by_path["ddl/ent/backupcodeset_create.go"].reason == "generated file marker"
    assert by_path["ddl/ent/backupcodeset_create.go"].filtered_line_count == 1


def test_scan_repository_applies_review_rules_from_config(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "README.md").write_text("# Docs\n", encoding="utf-8")
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "legacy.py").write_text("def legacy():\n    return True\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "README.md", "src/legacy.py"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    config = config_for_template("generic")
    config.review_include_paths = ["README.md"]
    config.review_exclude_paths = ["src/legacy.py"]

    result = scan_repository(tmp_path, config)
    by_path = {candidate.path: candidate for candidate in result.candidates}

    assert by_path["README.md"].status == "included"
    assert by_path["README.md"].reason == MANUAL_INCLUDE_REASON
    assert by_path["src/legacy.py"].status == "excluded"
    assert by_path["src/legacy.py"].reason == MANUAL_EXCLUDE_REASON

from srcdocgen.templates import language_for_path, normalize_path


def test_normalize_path_preserves_leading_dot_in_filename() -> None:
    assert normalize_path("./.gitignore") == ".gitignore"
    assert normalize_path(".dockerignore") == ".dockerignore"


def test_language_for_ignore_rule_files() -> None:
    assert language_for_path(".gitignore") == "ignore-rules"
    assert language_for_path(".dockerignore") == "ignore-rules"
    assert language_for_path("docs/README.md") == "markdown"


def test_language_for_config_files() -> None:
    assert language_for_path("pyproject.toml") == "config-file"
    assert language_for_path("compose.yml") == "config-file"
    assert language_for_path("workflow.yaml") == "config-file"


def test_language_for_lock_files() -> None:
    assert language_for_path(".python-version") == "lock-file"
    assert language_for_path(".node-version") == "lock-file"
    assert language_for_path("package-lock.json") == "lock-file"
    assert language_for_path("uv.lock") == "lock-file"
    assert language_for_path("custom.lock") == "lock-file"


def test_language_for_non_source_file_types() -> None:
    assert language_for_path("notes.txt") == "plain-text"
    assert language_for_path("package.json") == "data-file"
    assert language_for_path("font.ttf") == "binary"
    assert language_for_path("font.otf") == "binary"
    assert language_for_path("docs/source-code.doc") == "binary"
    assert language_for_path("docs/source-code.docx") == "binary"
    assert language_for_path("docs/slides.ppt") == "binary"
    assert language_for_path("docs/slides.pptx") == "binary"
    assert language_for_path("docs/report.pdf") == "binary"
    assert language_for_path("docs/sheet.xls") == "binary"
    assert language_for_path("docs/sheet.xlsx") == "binary"


def test_language_for_stylesheet_files() -> None:
    assert language_for_path("styles/app.css") == "css"
    assert language_for_path("styles/app.scss") == "scss"
    assert language_for_path("styles/app.sass") == "sass"
    assert language_for_path("styles/app.less") == "less"

from pathlib import Path

from srcdocgen.config import (
    DEFAULT_CONFIG_FILE,
    config_for_template,
    load_config,
    save_config,
    save_default_config,
)


def test_save_default_config_writes_toml(tmp_path: Path) -> None:
    path = save_default_config(tmp_path / DEFAULT_CONFIG_FILE, "python")
    text = path.read_text(encoding="utf-8")

    assert path.name == "srcdocgen.toml"
    assert 'template = "python"' in text
    assert 'software_name = ""' in text
    assert 'software_version = ""' in text
    assert "[review]" in text


def test_load_config_reads_toml_and_review_rules(tmp_path: Path) -> None:
    config_path = tmp_path / DEFAULT_CONFIG_FILE
    config_path.write_text(
        'template = "generic"\n'
        'software_name = "测试软件"\n'
        'software_version = "V1.0"\n'
        'include_globs = ["src/**"]\n'
        'exclude_globs = ["docs/**"]\n'
        'business_keywords = ["service"]\n'
        'risk_keywords = ["secret"]\n'
        "max_lines_per_file = 42\n"
        "redact = false\n"
        "page_count = 2\n"
        "lines_per_page = 10\n"
        "tab_width = 2\n"
        'font_path = "/tmp/custom-font.ttf"\n'
        "\n"
        "[review]\n"
        'include = ["README.md"]\n'
        'exclude = ["src/legacy.py"]\n',
        encoding="utf-8",
    )

    config = load_config(tmp_path)

    assert config.template == "generic"
    assert config.software_name == "测试软件"
    assert config.software_version == "V1.0"
    assert "src/**" in config.include_globs
    assert "docs/**" in config.exclude_globs
    assert "service" in config.business_keywords
    assert "secret" in config.risk_keywords
    assert config.max_lines_per_file == 42
    assert config.redact is False
    assert config.page_count == 2
    assert config.lines_per_page == 10
    assert config.tab_width == 2
    assert config.font_path == "/tmp/custom-font.ttf"
    assert config.review_include_paths == ["README.md"]
    assert config.review_exclude_paths == ["src/legacy.py"]


def test_save_config_writes_review_rules(tmp_path: Path) -> None:
    config = config_for_template("generic")
    config.review_include_paths = ["README.md"]
    config.review_exclude_paths = ["src/legacy.py"]

    save_config(tmp_path / DEFAULT_CONFIG_FILE, config)
    loaded = load_config(tmp_path)

    assert loaded.software_name == config.software_name
    assert loaded.software_version == config.software_version
    assert loaded.tab_width == config.tab_width
    assert loaded.review_include_paths == ["README.md"]
    assert loaded.review_exclude_paths == ["src/legacy.py"]

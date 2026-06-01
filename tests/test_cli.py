from pathlib import Path

from srcdocgen.config import DEFAULT_CONFIG_FILE
from srcdocgen import cli


def test_default_to_tui_normalizes_empty_and_option_args() -> None:
    assert cli._default_to_tui([]) == ["tui"]
    assert cli._default_to_tui(["--repo", "."]) == ["tui", "--repo", "."]
    assert cli._default_to_tui(["--help"]) == ["--help"]
    assert cli._default_to_tui(["generate", "--repo", "."]) == ["generate", "--repo", "."]


def test_main_without_subcommand_opens_tui_for_current_directory(
    tmp_path: Path,
    monkeypatch,
) -> None:
    calls: list[tuple[Path, Path, str]] = []

    def fake_run_tui(repo: Path, out_dir: Path, config) -> None:
        calls.append((repo, out_dir, config.template))

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "run_tui", fake_run_tui)

    assert cli.main([]) == 0
    assert calls == [(tmp_path, tmp_path / "softdoc", "generic")]


def test_main_without_subcommand_accepts_tui_options(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    out_dir = tmp_path / "out"
    repo.mkdir()
    calls: list[tuple[Path, Path, str]] = []

    def fake_run_tui(repo: Path, out_dir: Path, config) -> None:
        calls.append((repo, out_dir, config.template))

    monkeypatch.setattr(cli, "run_tui", fake_run_tui)

    assert (
        cli.main(
            [
                "--repo",
                str(repo),
                "--template",
                "python",
                "--out-dir",
                str(out_dir),
            ]
        )
        == 0
    )
    assert calls == [(repo.resolve(), out_dir.resolve(), "python")]


def test_init_config_requires_software_metadata(tmp_path: Path) -> None:
    try:
        cli.main(["init-config", "--repo", str(tmp_path), "--template", "python"])
    except SystemExit as error:
        assert error.code == 2
    else:
        raise AssertionError("expected argparse to reject missing software metadata")


def test_init_config_writes_software_metadata(tmp_path: Path) -> None:
    assert (
        cli.main(
            [
                "init-config",
                "--repo",
                str(tmp_path),
                "--template",
                "python",
                "--software-name",
                "测试系统",
                "--software-version",
                "V1.0",
            ]
        )
        == 0
    )

    text = (tmp_path / DEFAULT_CONFIG_FILE).read_text(encoding="utf-8")

    assert 'software_name = "测试系统"' in text
    assert 'software_version = "V1.0"' in text

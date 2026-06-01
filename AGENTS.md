# Repository Guidelines

## Project Structure & Module Organization

This is a Python 3.12 CLI/TUI package for generating software copyright source-code materials from Git repositories.

- `srcdocgen/` contains the package code. Key modules include `cli.py` for command dispatch, `tui.py` for the Textual UI, `scanner.py` and `filters.py` for source selection, and `export.py` for PDF/DOCX/manifest output.
- `tests/` contains pytest coverage, with files named `test_*.py` by feature area.
- `docs/` contains product and user documentation.
- `softdoc/` contains sample generated artifacts: `source-code.pdf`, `source-code.docx`, and `manifest.json`.
- `srcdocgen/assets/fonts/` stores bundled font assets and their license/source metadata.
- `scripts/` contains maintenance utilities, such as font asset updates.

## Build, Test, and Development Commands

- `uv run srcdocgen --help` shows CLI options and subcommands.
- `uv run srcdocgen init-config --repo ./project --template python --software-name "Example" --software-version "V1.0"` writes a default `srcdocgen.toml`.
- `uv run srcdocgen generate --repo ./project --template python --out-dir ./softdoc` generates PDF, DOCX, and manifest outputs.
- `uv run srcdocgen --repo ./project` opens the default TUI workflow.
- `uv run pytest` runs the full test suite.
- `uv build` builds distributable package artifacts with Hatchling.

## Coding Style & Naming Conventions

Use modern typed Python with `from __future__ import annotations` where annotations need forward-compatible behavior. Follow the existing 4-space indentation and small, single-purpose function style. Use `snake_case` for functions, variables, modules, and test names; use `PascalCase` for classes and exceptions. Keep command-line behavior in `cli.py`, document-export logic in `export.py`, and filtering/scanning decisions in their dedicated modules.

## Testing Guidelines

Tests use pytest. Add focused tests near the behavior being changed, named `test_<expected_behavior>`. Use `tmp_path` for filesystem cases and `monkeypatch` for CLI or environment isolation. Run `uv run pytest` before submitting changes; for targeted work, run a single file such as `uv run pytest tests/test_cli.py`.

## Commit & Pull Request Guidelines

Git history uses Conventional Commits, often with scopes: `feat(cli): ...`, `fix(tui): ...`, `docs: ...`, `chore: ...`. Keep commits narrowly focused and use the scope when it clarifies the affected area.

Pull requests should include a concise description, the commands run for verification, and screenshots or terminal notes for TUI-facing changes. Mention any intentional updates to generated files under `softdoc/`.

## Security & Configuration Tips

The default project config is `srcdocgen.toml`. Do not commit private source repositories, credentials, or user-specific generated output. Keep bundled binary/font updates intentional and include source/license metadata when changing assets.

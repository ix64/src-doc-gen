from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import DEFAULT_CONFIG_FILE, load_config, save_default_config
from .errors import SrcDocGenError
from .export import generate_documents
from .templates import TEMPLATES
from .tui import run_tui


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(_default_to_tui(argv))

    try:
        if args.command == "init-config":
            return _cmd_init_config(args)
        if args.command == "generate":
            return _cmd_generate(args)
        if args.command == "tui":
            return _cmd_tui(args)
    except (SrcDocGenError, ValueError) as error:
        print(f"srcdocgen: {error}", file=sys.stderr)
        return 2

    return _cmd_tui(args)


def _default_to_tui(argv: list[str] | None) -> list[str] | None:
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        return ["tui"]
    if argv[0] in {"-h", "--help"}:
        return argv
    if argv[0].startswith("-"):
        return ["tui", *argv]
    return argv


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="srcdocgen",
        description="Generate software copyright source-code materials from Git repositories.",
    )
    subparsers = parser.add_subparsers(dest="command")

    init_config = subparsers.add_parser("init-config", help="write a srcdocgen.toml file")
    init_config.add_argument("--repo", type=Path, default=Path("."))
    init_config.add_argument(
        "--template",
        choices=sorted(TEMPLATES),
        default="generic",
    )
    init_config.add_argument("--software-name", required=True)
    init_config.add_argument("--software-version", required=True)
    init_config.add_argument("--output", type=Path)

    generate = subparsers.add_parser("generate", help="generate PDF, DOCX and manifest")
    generate.add_argument("--repo", type=Path, default=Path("."))
    generate.add_argument("--template", choices=sorted(TEMPLATES))
    generate.add_argument("--config", type=Path)
    generate.add_argument("--out-dir", type=Path, default=Path("softdoc"))

    tui = subparsers.add_parser("tui", help="open the terminal review UI")
    tui.add_argument("--repo", type=Path, default=Path("."))
    tui.add_argument("--template", choices=sorted(TEMPLATES))
    tui.add_argument("--config", type=Path)
    tui.add_argument("--out-dir", type=Path, default=Path("softdoc"))

    return parser


def _cmd_init_config(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    config_path = args.output or repo / DEFAULT_CONFIG_FILE
    save_default_config(
        config_path,
        args.template,
        args.software_name,
        args.software_version,
    )
    print(f"wrote {config_path}")
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    config = load_config(repo, args.config, args.template)
    result = generate_documents(repo, args.out_dir.resolve(), config)
    print(f"generated {result.pdf_path}")
    print(f"generated {result.docx_path}")
    print(f"generated {result.manifest_path}")
    print(f"generated {result.selection_path}")
    if result.selection.warning:
        print(f"提示：{result.selection.warning}")
    return 0


def _cmd_tui(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    config = load_config(repo, args.config, args.template)
    run_tui(repo, args.out_dir.resolve(), config)
    return 0

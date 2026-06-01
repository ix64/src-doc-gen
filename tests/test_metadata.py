import importlib.metadata
import tomllib
from pathlib import Path

import srcdocgen


def test_package_version_matches_project_metadata() -> None:
    project_root = Path(__file__).resolve().parents[1]
    project = tomllib.loads(
        (project_root / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]

    assert srcdocgen.__version__ == project["version"]
    assert importlib.metadata.version("srcdocgen") == project["version"]

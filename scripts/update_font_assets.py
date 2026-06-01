#!/usr/bin/env python3
"""Update bundled CJK font assets and source metadata.

The PDF renderer needs a CJK-capable TrueType font in headless Linux
environments. This script pins the upstream source to a Noto CJK release tag,
downloads the font, extracts the license from the matching release asset, and
writes SOURCE.json with URLs and SHA256 checksums.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile


REPO_ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = REPO_ROOT / "srcdocgen" / "assets" / "fonts"
FONT_FILE = FONT_DIR / "NotoSansMonoCJKsc-VF.ttf"
LICENSE_FILE = FONT_DIR / "OFL.txt"
SOURCE_FILE = FONT_DIR / "SOURCE.json"

UPSTREAM = {
    "project": "Noto Sans Mono CJK SC",
    "version": "Sans2.004",
    "font_url": (
        "https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/"
        "Sans/Variable/TTF/Mono/NotoSansMonoCJKsc-VF.ttf"
    ),
    "font_sha256": "9fe57a71eb48e50cccb77903123d08857edefcf289c7b309462c4c3d82208126",
    "license_zip_url": (
        "https://github.com/notofonts/noto-cjk/releases/download/Sans2.004/"
        "13_NotoSansMonoCJKsc.zip"
    ),
    "license_zip_sha256": "e252c39994f8a278676507600a955663c23c24a7827dc63a4300b2f7b427cd5d",
    "license_member": "LICENSE",
    "license_sha256": "6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2",
    "license": "SIL Open Font License 1.1",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="verify existing assets without downloading",
    )
    args = parser.parse_args()

    if args.verify_only:
        verify_existing_assets()
        return 0

    FONT_DIR.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        font_path = tmp_path / FONT_FILE.name
        license_zip_path = tmp_path / "license.zip"

        download(UPSTREAM["font_url"], font_path)
        assert_sha256(font_path, UPSTREAM["font_sha256"])
        download(UPSTREAM["license_zip_url"], license_zip_path)
        assert_sha256(license_zip_path, UPSTREAM["license_zip_sha256"])

        with ZipFile(license_zip_path) as archive:
            license_bytes = archive.read(UPSTREAM["license_member"])
        license_path = tmp_path / LICENSE_FILE.name
        license_path.write_bytes(license_bytes)
        assert_sha256(license_path, UPSTREAM["license_sha256"])

        FONT_FILE.write_bytes(font_path.read_bytes())
        LICENSE_FILE.write_bytes(license_path.read_bytes())

    write_source_manifest()
    verify_existing_assets()
    print(f"updated {FONT_FILE}")
    print(f"updated {LICENSE_FILE}")
    print(f"updated {SOURCE_FILE}")
    return 0


def download(url: str, path: Path) -> None:
    print(f"downloading {url}")
    with urlopen(url, timeout=60) as response:
        path.write_bytes(response.read())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_sha256(path: Path, expected: str) -> None:
    actual = sha256(path)
    if actual != expected:
        raise RuntimeError(f"{path} sha256 mismatch: expected {expected}, got {actual}")


def write_source_manifest() -> None:
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **UPSTREAM,
        "files": {
            FONT_FILE.name: {
                "path": str(FONT_FILE.relative_to(REPO_ROOT)),
                "sha256": sha256(FONT_FILE),
                "bytes": FONT_FILE.stat().st_size,
                "source_url": UPSTREAM["font_url"],
            },
            LICENSE_FILE.name: {
                "path": str(LICENSE_FILE.relative_to(REPO_ROOT)),
                "sha256": sha256(LICENSE_FILE),
                "bytes": LICENSE_FILE.stat().st_size,
                "source_zip_url": UPSTREAM["license_zip_url"],
                "source_zip_member": UPSTREAM["license_member"],
            },
        },
    }
    SOURCE_FILE.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def verify_existing_assets() -> None:
    assert_sha256(FONT_FILE, UPSTREAM["font_sha256"])
    assert_sha256(LICENSE_FILE, UPSTREAM["license_sha256"])
    manifest = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    if manifest["files"][FONT_FILE.name]["sha256"] != UPSTREAM["font_sha256"]:
        raise RuntimeError(f"{SOURCE_FILE} font checksum is stale")
    if manifest["files"][LICENSE_FILE.name]["sha256"] != UPSTREAM["license_sha256"]:
        raise RuntimeError(f"{SOURCE_FILE} license checksum is stale")


if __name__ == "__main__":
    raise SystemExit(main())

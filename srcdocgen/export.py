from __future__ import annotations

import hashlib
from importlib import resources
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .config import AppConfig
from .models import ScanResult, SelectionResult, SourceLine
from .scanner import scan_repository
from .selection import select_lines


@dataclass(slots=True)
class GenerationResult:
    out_dir: Path
    pdf_path: Path
    docx_path: Path
    manifest_path: Path
    selection_path: Path
    scan: ScanResult
    selection: SelectionResult


def generate_documents(repo: Path, out_dir: Path, config: AppConfig) -> GenerationResult:
    scan = scan_repository(repo, config)
    return generate_documents_from_scan(scan, out_dir, config)


def generate_documents_from_scan(
    scan: ScanResult,
    out_dir: Path,
    config: AppConfig,
) -> GenerationResult:
    selection = select_lines(scan, config)

    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / "source-code.pdf"
    docx_path = out_dir / "source-code.docx"
    manifest_path = out_dir / "manifest.json"
    selection_path = out_dir / "selection.yml"

    _write_pdf(pdf_path, selection.lines, config, selection.output_page_count)
    _write_docx(docx_path, selection.lines, config, selection.output_page_count)
    _write_selection(selection_path, scan)
    _write_manifest(manifest_path, scan, selection, config, pdf_path, docx_path)

    return GenerationResult(
        out_dir=out_dir,
        pdf_path=pdf_path,
        docx_path=docx_path,
        manifest_path=manifest_path,
        selection_path=selection_path,
        scan=scan,
        selection=selection,
    )


def _write_pdf(
    path: Path,
    lines: list[SourceLine],
    config: AppConfig,
    page_count: int,
) -> None:
    font_name = _register_mono_font(config)
    page_width, page_height = A4
    margin_x = 36
    margin_top = 34
    margin_bottom = 26
    line_height = (page_height - margin_top - margin_bottom) / config.lines_per_page
    font_size = min(9.0, line_height * 0.68)
    max_width = page_width - margin_x * 2

    pdf = canvas.Canvas(str(path), pagesize=A4)
    pdf.setTitle("source-code")
    for page_index in range(page_count):
        page_lines = _page_slice(lines, config, page_index)
        y = page_height - margin_top - font_size
        pdf.setFont(font_name, font_size)
        for row_index, line in enumerate(page_lines, start=1):
            global_line = page_index * config.lines_per_page + row_index
            rendered = f"{global_line:04d} {line.text}"
            pdf.drawString(margin_x, y, _fit_text(rendered, font_name, font_size, max_width))
            y -= line_height
        _draw_pdf_page_number(
            pdf,
            page_width,
            margin_x,
            margin_bottom,
            font_name,
            font_size,
            page_index,
            page_count,
        )
        pdf.showPage()
    pdf.save()


def _write_docx(
    path: Path,
    lines: list[SourceLine],
    config: AppConfig,
    page_count: int,
) -> None:
    document = Document()
    normal_style = document.styles["Normal"]
    normal_style.font.name = "Courier New"
    normal_style.font.size = Pt(8)

    for page_index in range(page_count):
        section = document.sections[0]
        if page_index > 0:
            section = document.add_section(WD_SECTION.NEW_PAGE)
        _set_docx_footer(section, _page_label(page_index, page_count))
        for row_index, line in enumerate(_page_slice(lines, config, page_index), start=1):
            global_line = page_index * config.lines_per_page + row_index
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            run = paragraph.add_run(f"{global_line:04d} {line.text}")
            run.font.name = "Courier New"
            run.font.size = Pt(8)
    document.save(path)


def _page_label(page_index: int, page_count: int) -> str:
    return f"{page_index + 1} / {page_count}"


def _draw_pdf_page_number(
    pdf: canvas.Canvas,
    page_width: float,
    margin_x: float,
    margin_bottom: float,
    font_name: str,
    font_size: float,
    page_index: int,
    page_count: int,
) -> None:
    footer_size = min(8.0, font_size)
    pdf.setFont(font_name, footer_size)
    pdf.drawRightString(
        page_width - margin_x,
        margin_bottom * 0.45,
        _page_label(page_index, page_count),
    )


def _set_docx_footer(section: object, label: str) -> None:
    footer = section.footer
    footer.is_linked_to_previous = False
    paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    paragraph.clear()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run(label)
    run.font.name = "Courier New"
    run.font.size = Pt(8)


def _write_selection(path: Path, scan: ScanResult) -> None:
    data = {
        "repo": str(scan.repo),
        "commit": scan.commit,
        "dirty": scan.dirty,
        "files": [candidate.manifest_entry() for candidate in scan.candidates],
    }
    path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def _write_manifest(
    path: Path,
    scan: ScanResult,
    selection: SelectionResult,
    config: AppConfig,
    pdf_path: Path,
    docx_path: Path,
) -> None:
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo": str(scan.repo),
        "git_commit": scan.commit,
        "git_dirty": scan.dirty,
        "template": config.template,
        "config": config.to_dict(),
        "line_count": len(selection.lines),
        "available_line_count": selection.available_line_count,
        "required_line_count": selection.required_line_count,
        "output_page_count": selection.output_page_count,
        "warning": selection.warning,
        "segment_counts": {
            "front": sum(1 for line in selection.lines if line.segment == "front"),
            "back": sum(1 for line in selection.lines if line.segment == "back"),
            "all": sum(1 for line in selection.lines if line.segment == "all"),
        },
        "files": [candidate.manifest_entry() for candidate in scan.candidates],
        "artifacts": {
            "source-code.pdf": _sha256(pdf_path),
            "source-code.docx": _sha256(docx_path),
        },
    }
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _page_slice(
    lines: list[SourceLine],
    config: AppConfig,
    page_index: int,
) -> list[SourceLine]:
    start = page_index * config.lines_per_page
    end = start + config.lines_per_page
    page_lines = lines[start:end]
    if not page_lines:
        raise ValueError("selected line count does not match configured page layout")
    return page_lines


def _register_mono_font(config: AppConfig) -> str:
    font_name = "SrcDocMono"
    if font_name in pdfmetrics.getRegisteredFontNames():
        return font_name
    for candidate in _font_candidates(config):
        if candidate and candidate.exists():
            try:
                pdfmetrics.registerFont(TTFont(font_name, str(candidate)))
            except TTFError:
                continue
            return font_name
    return "Courier"


def _font_candidates(config: AppConfig) -> list[Path | None]:
    configured = Path(config.font_path).expanduser() if config.font_path else None
    return [
        configured,
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansMonoCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansMonoCJKsc-Regular.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJKsc-Regular.ttf"),
        _bundled_font_path(),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSansMono.ttf"),
        Path("/System/Library/Fonts/Menlo.ttc"),
    ]


def _bundled_font_path() -> Path:
    return Path(
        resources.files("srcdocgen")
        / "assets"
        / "fonts"
        / "NotoSansMonoCJKsc-VF.ttf"
    )


def _fit_text(text: str, font_name: str, font_size: float, max_width: float) -> str:
    if pdfmetrics.stringWidth(text, font_name, font_size) <= max_width:
        return text
    ellipsis = "..."
    while text and pdfmetrics.stringWidth(text + ellipsis, font_name, font_size) > max_width:
        text = text[:-1]
    return text + ellipsis


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

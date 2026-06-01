from __future__ import annotations

from math import ceil

from .config import AppConfig
from .errors import InsufficientSourceError
from .models import FileCandidate, ScanResult, SelectionResult, SourceLine


def select_lines(scan: ScanResult, config: AppConfig) -> SelectionResult:
    required = config.page_count * config.lines_per_page
    ordered_candidates = sorted(
        scan.included,
        key=lambda candidate: (
            -candidate.business_score,
            candidate.risk_score,
            candidate.path,
        ),
    )

    available_lines: list[SourceLine] = []
    for candidate in scan.candidates:
        candidate.selected_line_count = 0
    for candidate in ordered_candidates:
        available_lines.extend(_candidate_lines(candidate, segment="all"))

    available = len(available_lines)
    warning = None
    if available == 0:
        raise InsufficientSourceError(available=available, required=required)

    if available < required:
        selected = available_lines
        output_page_count = ceil(available / config.lines_per_page)
        warning = (
            f"过滤后源码仅 {available} 行，少于默认要求 {required} 行；"
            "建议上传全部源代码。"
        )
    elif available == required:
        selected = available_lines
        output_page_count = config.page_count
    else:
        front_count = (config.page_count // 2) * config.lines_per_page
        back_count = required - front_count
        front = [
            SourceLine(line.path, line.source_line, line.text, "front")
            for line in available_lines[:front_count]
        ]
        back = [
            SourceLine(line.path, line.source_line, line.text, "back")
            for line in available_lines[-back_count:]
        ]
        selected = front + back
        output_page_count = config.page_count

    by_path = {candidate.path: candidate for candidate in scan.candidates}
    for line in selected:
        by_path[line.path].selected_line_count += 1

    return SelectionResult(
        lines=selected,
        available_line_count=available,
        required_line_count=required,
        output_page_count=output_page_count,
        warning=warning,
    )


def _candidate_lines(candidate: FileCandidate, segment: str) -> list[SourceLine]:
    return [
        SourceLine(
            path=candidate.path,
            source_line=line_number,
            text=text,
            segment=segment,  # type: ignore[arg-type]
        )
        for text, line_number in zip(candidate.lines, candidate.line_map, strict=False)
    ]

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


ReviewStatus = Literal["included", "excluded", "needs-review"]
MANUAL_INCLUDE_REASON = "manual include from config"
MANUAL_EXCLUDE_REASON = "manual exclude from config"


@dataclass(slots=True)
class FilterResult:
    lines: list[str]
    line_map: list[int]
    needs_review: bool = False
    reason: str = ""


@dataclass(slots=True)
class FileCandidate:
    path: str
    language: str
    status: ReviewStatus
    reason: str
    original_line_count: int
    filtered_line_count: int
    business_score: int
    risk_score: int
    selected_line_count: int = 0
    redact_count: int = 0
    line_map: list[int] = field(default_factory=list)
    lines: list[str] = field(default_factory=list, repr=False)

    def manifest_entry(self) -> dict[str, object]:
        return {
            "path": self.path,
            "language": self.language,
            "status": self.status,
            "reason": self.reason,
            "original_line_count": self.original_line_count,
            "filtered_line_count": self.filtered_line_count,
            "selected_line_count": self.selected_line_count,
            "business_score": self.business_score,
            "risk_score": self.risk_score,
            "redact_count": self.redact_count,
            "line_map": self.line_map,
        }


@dataclass(slots=True)
class ScanResult:
    repo: Path
    commit: str | None
    dirty: bool
    candidates: list[FileCandidate]

    @property
    def included(self) -> list[FileCandidate]:
        return [candidate for candidate in self.candidates if candidate.status == "included"]


@dataclass(slots=True)
class SourceLine:
    path: str
    source_line: int
    text: str
    segment: Literal["front", "back", "all"]


@dataclass(slots=True)
class SelectionResult:
    lines: list[SourceLine]
    available_line_count: int
    required_line_count: int
    output_page_count: int
    warning: str | None = None

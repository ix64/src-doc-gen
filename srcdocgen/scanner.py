from __future__ import annotations

import subprocess
from pathlib import Path

from .config import AppConfig
from .errors import RepositoryError
from .filters import redact_sensitive_lines, strip_comments
from .models import (
    MANUAL_EXCLUDE_REASON,
    MANUAL_INCLUDE_REASON,
    FileCandidate,
    ScanResult,
)
from .templates import language_for_path, matches_any, normalize_path


def discover_git_root(repo: Path) -> Path:
    result = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RepositoryError(f"{repo} is not inside a Git repository")
    return Path(result.stdout.strip()).resolve()


def scan_repository(repo: Path, config: AppConfig) -> ScanResult:
    root = discover_git_root(repo)
    files = _git_ls_files(root)
    candidates = [_inspect_file(root, path, config) for path in files]
    return ScanResult(
        repo=root,
        commit=_git_output(root, "rev-parse", "HEAD") or None,
        dirty=bool(_git_output(root, "status", "--short")),
        candidates=candidates,
    )


def _inspect_file(root: Path, relative_path: str, config: AppConfig) -> FileCandidate:
    normalized_path = normalize_path(relative_path)
    language = language_for_path(normalized_path)
    excluded_by = matches_any(normalized_path, config.exclude_globs)

    file_path = root / normalized_path
    text = _read_text(file_path)
    if text is None:
        return FileCandidate(
            path=normalized_path,
            language=language,
            status="excluded",
            reason=(
                f"matched exclude glob: {excluded_by}"
                if excluded_by
                else "binary or unreadable text file"
            ),
            original_line_count=0,
            filtered_line_count=0,
            business_score=0,
            risk_score=0,
        )

    original_line_count = len(text.splitlines())
    filtered = strip_comments(normalized_path, text, language)
    lines = filtered.lines
    line_map = filtered.line_map
    redact_count = 0
    if config.redact:
        lines, redact_count = redact_sensitive_lines(lines)

    if config.max_lines_per_file > 0:
        lines = lines[: config.max_lines_per_file]
        line_map = line_map[: config.max_lines_per_file]

    business_score = _score(normalized_path, lines, config.business_keywords)
    include_match = matches_any(normalized_path, config.include_globs)
    if include_match:
        business_score += 20
    risk_score = _score(normalized_path, lines, config.risk_keywords)

    status = "included"
    reason = "eligible source file"
    if excluded_by:
        status = "excluded"
        reason = f"matched exclude glob: {excluded_by}"
    elif language == "unknown":
        status = "needs-review"
        reason = "unknown source language"
    elif filtered.needs_review:
        status = "needs-review"
        reason = filtered.reason or "comment stripping needs review"
    elif not lines:
        status = "excluded"
        reason = "no non-comment source lines"

    if normalized_path in config.review_exclude_paths:
        status = "excluded"
        reason = MANUAL_EXCLUDE_REASON
    elif normalized_path in config.review_include_paths and lines:
        status = "included"
        reason = MANUAL_INCLUDE_REASON

    return FileCandidate(
        path=normalized_path,
        language=language,
        status=status,
        reason=reason,
        original_line_count=original_line_count,
        filtered_line_count=len(filtered.lines),
        business_score=business_score,
        risk_score=risk_score,
        selected_line_count=0,
        redact_count=redact_count,
        line_map=line_map,
        lines=lines,
    )


def _git_ls_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise RepositoryError(stderr or f"failed to list files in {root}")
    return [
        item.decode("utf-8", errors="replace")
        for item in result.stdout.split(b"\0")
        if item
    ]


def _git_output(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def _read_text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _score(path: str, lines: list[str], keywords: list[str]) -> int:
    haystack_path = path.lower()
    sample = "\n".join(lines[:200]).lower()
    score = 0
    for keyword in keywords:
        needle = keyword.lower()
        if needle in haystack_path:
            score += 5
        score += min(sample.count(needle), 5)
    return score

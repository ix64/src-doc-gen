from pathlib import Path

from srcdocgen.config import AppConfig
from srcdocgen.models import FileCandidate, ScanResult
from srcdocgen.selection import select_lines


def test_select_lines_uses_front_and_back_segments() -> None:
    candidate = FileCandidate(
        path="src/app.py",
        language="python",
        status="included",
        reason="eligible",
        original_line_count=12,
        filtered_line_count=12,
        business_score=10,
        risk_score=0,
        line_map=list(range(1, 13)),
        lines=[f"line_{index}" for index in range(1, 13)],
    )
    scan = ScanResult(repo=Path("."), commit="abc", dirty=False, candidates=[candidate])
    config = AppConfig(page_count=2, lines_per_page=3)

    selection = select_lines(scan, config)

    assert [line.text for line in selection.lines] == [
        "line_1",
        "line_2",
        "line_3",
        "line_10",
        "line_11",
        "line_12",
    ]
    assert [line.segment for line in selection.lines] == [
        "front",
        "front",
        "front",
        "back",
        "back",
        "back",
    ]
    assert candidate.selected_line_count == 6
    assert selection.output_page_count == 2
    assert selection.warning is None


def test_select_lines_uses_all_lines_when_source_is_short() -> None:
    candidate = FileCandidate(
        path="src/app.py",
        language="python",
        status="included",
        reason="eligible",
        original_line_count=2,
        filtered_line_count=2,
        business_score=1,
        risk_score=0,
        line_map=[1, 2],
        lines=["a", "b"],
    )
    scan = ScanResult(repo=Path("."), commit=None, dirty=False, candidates=[candidate])

    selection = select_lines(scan, AppConfig(page_count=1, lines_per_page=3))

    assert [line.text for line in selection.lines] == ["a", "b"]
    assert [line.segment for line in selection.lines] == ["all", "all"]
    assert candidate.selected_line_count == 2
    assert selection.output_page_count == 1
    assert selection.warning == "过滤后源码仅 2 行，少于默认要求 3 行；建议上传全部源代码。"

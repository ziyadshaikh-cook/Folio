from pathlib import Path

from evaluate_filter import report


def test_published_filter_report_matches_current_behavior():
    saved = Path(__file__).resolve().parents[1] / "benchmarks" / "filter-report.md"
    assert saved.read_text(encoding="utf-8").rstrip() == report()

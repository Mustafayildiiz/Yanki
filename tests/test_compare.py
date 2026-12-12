"""Önce/sonra karşılaştırması (RAP-06)."""

from __future__ import annotations

from pathlib import Path

from test_report import EVIL, _finding, _report
from typer.testing import CliRunner

from yanki.cli import ExitCode, app
from yanki.config import ScoringConfig
from yanki.core.report.compare import compare_reports, render_comparison_html
from yanki.core.schema import KeyboardReport, ScanReport
from yanki.core.scoring import compute_score

runner = CliRunner()


def _ids(findings) -> list[str]:
    return sorted(f.selector for f in findings)


def _with_keyboard(report: ScanReport, keyboard: KeyboardReport | None) -> ScanReport:
    report.keyboard = keyboard
    report.score = compute_score(
        report.findings,
        rules=report.rules_summary,
        alt=report.alt_text,
        keyboard=keyboard,
        cfg=ScoringConfig(),
    )
    return report


def _scan(*numbers: int) -> ScanReport:
    kinds = {
        1: ("rule", "critical"),
        2: ("alt_text", "important"),
        3: ("keyboard", "moderate"),
        4: ("rule", "low"),
    }
    findings = [
        _finding(n, *kinds[n], **({"method": "model"} if kinds[n][0] == "alt_text" else {}))
        for n in numbers
    ]
    return _with_keyboard(_report(findings), KeyboardReport(tab_stops=10, completed=True))


def test_findings_are_split_into_resolved_new_and_remaining() -> None:
    result = compare_reports(_scan(1, 2, 3), _scan(2, 4))
    assert _ids(result.resolved) == ["#oge-1", "#oge-3"]
    assert _ids(result.added) == ["#oge-4"]
    assert _ids(result.remaining) == ["#oge-2"]
    assert result.unknown == []


def test_renumbered_findings_still_match() -> None:
    after = _scan(2)
    after.findings[0] = after.findings[0].model_copy(update={"id": "f-0099"})
    assert compare_reports(_scan(2), after).resolved == []


def test_module_that_did_not_run_resolves_nothing() -> None:
    after = _with_keyboard(_scan(), None)
    result = compare_reports(_scan(3), after)
    assert result.resolved == [] and _ids(result.unknown) == ["#oge-3"]


def test_image_that_failed_later_is_not_resolved() -> None:
    after = _scan()
    after.alt_text.images[0].selector = "#oge-2"
    after.alt_text.images[0].status = "failed"
    result = compare_reports(_scan(2), after)
    assert result.resolved == [] and _ids(result.unknown) == ["#oge-2"]


def test_html_shows_score_change_and_lists() -> None:
    before, after = _scan(1, 3), _scan(3)
    html = render_comparison_html(compare_reports(before, after))
    for text in ("Giderilen (1)", "Yeni (0)", "Süren (1)", "#oge-1", "Genel puan"):
        assert text in html, text
    assert str(after.score.overall).replace(".", ",") in html
    assert '<html lang="tr">' in html and html.count("<h1") == 1


def test_different_pages_are_pointed_out_and_text_is_escaped() -> None:
    after = _report([], url="https://example.org/baska", title=EVIL)
    html = render_comparison_html(compare_reports(_scan(1), after))
    assert "farklı adreslere" in html
    assert "<script>window.pwned" not in html


def test_cli_compare_writes_html(tmp_path: Path) -> None:
    paths = []
    for name, report in (("once", _scan(1)), ("sonra", _scan())):
        path = tmp_path / f"{name}.json"
        path.write_text(report.model_dump_json(), encoding="utf-8")
        paths.append(str(path))
    out = tmp_path / "fark.html"
    result = runner.invoke(app, ["compare", *paths, "-o", str(out)])
    assert result.exit_code == ExitCode.OK, result.output
    assert "Giderilen (1)" in out.read_text(encoding="utf-8")


def test_cli_compare_rejects_unreadable_report(tmp_path: Path) -> None:
    bad = tmp_path / "bozuk.json"
    bad.write_text("{}", encoding="utf-8")
    result = runner.invoke(app, ["compare", str(bad), str(bad), "-o", str(tmp_path / "f.html")])
    assert result.exit_code == ExitCode.USAGE, result.output

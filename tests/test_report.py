"""HTML rapor (RAP-01, RAP-02, RAP-03, RAP-05, PUA-02, PUA-05, NFR-06, NFR-09, NFR-10)."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from yanki.config import YankiConfig
from yanki.core.report import render_html, render_pdf
from yanki.core.report.compare import compare_reports, render_comparison_html
from yanki.core.scan import run_scan
from yanki.core.schema import (
    AltTextReport,
    Evidence,
    Finding,
    ImageAnalysis,
    KeyStep,
    PageInfo,
    RulesSummary,
    ScanReport,
    ToolVersions,
)
from yanki.core.scoring import compute_score

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

# 1x1 PNG
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63fcffff3f030005fe02fea7351ba10000000049454e44ae426082"
)

EVIL = "\"'><script>window.pwned=1</script><img src=x onerror=window.pwned=2>"


def _finding(n: int, kind: str, severity: str, *, review: bool = False, **evidence) -> Finding:
    return Finding(
        id=f"f-{n:04d}",
        type=kind,
        rule={"rule": "image-alt", "alt_text": "ALT-06", "keyboard": "KLV-05"}[kind],
        severity=severity,
        wcag=["1.1.1"],
        selector=f"#oge-{n}",
        evidence=Evidence(**evidence),
        confidence=1.0 if kind == "rule" else 0.62,
        needs_review=review,
        recommendation=f"Öneri {n}",
    )


def _report(findings: list[Finding] | None = None, **page: str) -> ScanReport:
    if findings is None:
        findings = [
            _finding(1, "rule", "critical", help_url="https://example.org/kural"),
            _finding(
                2,
                "alt_text",
                "important",
                method="model",
                alt="köpek",
                caption="a dog",
                screenshot="evidence/aa.png",
            ),
            _finding(
                3,
                "keyboard",
                "moderate",
                review=True,
                steps=[KeyStep(n=1, key="Tab", selector="#a", role="link", name="Ana")],
            ),
        ]
    rules = RulesSummary(
        tags=["wcag2a"], violations=1, passes=5, incomplete=0, inapplicable=0, audited_elements=20
    )
    alt = AltTextReport(
        backend="transformers",
        approach="translate",
        audited=4,
        images=[
            ImageAnalysis(selector="#iyi", status="analyzed"),
            ImageAnalysis(selector="#bozuk", status="failed", reason="decode_error"),
        ],
    )
    started = datetime(2026, 12, 10, 9, 30, tzinfo=UTC)
    return ScanReport(
        tool=ToolVersions(
            yanki="0.1.0",
            axe_core="4.14.0",
            playwright="1.65.2",
            browser="chromium 159",
            models={"captioner": "ornek/blip@abc123"},
        ),
        page=PageInfo(
            requested=page.get("url", "https://example.org/"),
            url=page.get("url", "https://example.org/"),
            final_url=page.get("url", "https://example.org/"),
            title=page.get("title", "Örnek sayfa"),
        ),
        started_at=started,
        finished_at=started,
        seed=0,
        config={},
        elements=[],
        findings=findings,
        rules_summary=rules,
        alt_text=alt,
        score=compute_score(
            findings, rules=rules, alt=alt, keyboard=None, cfg=YankiConfig().scoring
        ),
        warnings=["Bir uyarı"],
        artifacts={"evidence/aa.png": PNG},
    )


def _article(html: str, finding_id: str) -> str:
    match = re.search(rf'<article[^>]*id="{finding_id}".*?</article>', html, re.DOTALL)
    assert match, finding_id
    return match.group(0)


def test_every_finding_shows_the_required_fields() -> None:
    html = render_html(_report())
    article = _article(html, "f-0001")
    for text in ("image-alt", "Kritik", "1.1.1", "#oge-1", "1,00", "Öneri 1"):
        assert text in article, text
    assert 'href="https://example.org/kural"' in article


def test_list_evidence_is_readable() -> None:
    html = render_html(_report([_finding(1, "keyboard", "critical", cycle=["#a", "#b"])]))
    article = _article(html, "f-0001")
    assert "Döngüdeki öğeler" in article and "#a, #b" in article


def test_source_of_each_finding_is_named() -> None:
    html = render_html(_report())
    assert "Kural denetimi (axe-core)" in _article(html, "f-0001")
    assert "yapay zeka modeli" in _article(html, "f-0002")
    assert "Klavye testi" in _article(html, "f-0003")
    assert "yapay zeka" not in _article(html, "f-0001")


def test_review_findings_are_listed_apart() -> None:
    html = render_html(_report())
    definite, review = html.split('id="elle-incele"')
    assert 'id="f-0001"' in definite and 'id="f-0002"' in definite
    assert 'id="f-0003"' not in definite and 'id="f-0003"' in review


def test_score_panel_shows_scores_weights_and_missing_modules() -> None:
    report = _report()
    html = render_html(report)
    for text in ("Kural uyumu", "İçerik kalitesi", "Klavye başarısı", "modül kapalı"):
        assert text in html, text
    assert str(report.score.overall).replace(".", ",") in html
    assert "%30" in html and "%40" in html  # PUA-02: ağırlıklar görünür
    assert "tavan" in html  # kritik bulgu var


def test_versions_date_failures_and_warnings_are_shown() -> None:
    html = render_html(_report())
    for text in ("0.1.0", "4.14.0", "ornek/blip@abc123", "2026-12-10", "#bozuk", "Bir uyarı"):
        assert text in html, text


def test_report_is_self_contained() -> None:
    html = render_html(_report())
    assert '<html lang="tr">' in html
    assert html.count("<h1") == 1
    assert "data:image/png;base64," in html
    assert not re.search(r'<(?:link|iframe)\b|<script[^>]+src=|<img[^>]+src="(?!data:)', html)
    assert "Content-Security-Policy" in html


def test_page_text_is_escaped() -> None:
    findings = [
        _finding(
            1, "alt_text", "important", method="model", alt=EVIL, alt_translated=EVIL,
            caption=EVIL, html=EVIL, help=EVIL, detail=EVIL, failure_summary=EVIL,
            screenshot=EVIL, help_url="javascript:window.pwned=3", ek_alan=EVIL,
            steps=[KeyStep(n=1, key="Tab", selector=EVIL, role=EVIL, name=EVIL)],
        ).model_copy(update={"selector": EVIL, "recommendation": EVIL}),
    ]  # fmt: skip
    report = _report(findings, title=EVIL, url="javascript:window.pwned=4")
    report.warnings = [EVIL]
    html = render_html(report)
    assert "<script>window.pwned" not in html
    assert "<img src=x" not in html
    assert 'href="javascript:' not in html
    assert html.count("<script>") == 1  # yalnızca raporun kendi filtre kodu


def test_same_report_renders_the_same_html() -> None:
    assert render_html(_report()) == render_html(_report())


async def _in_page(html: str, tmp_path: Path, *, javascript: bool, action) -> object:
    path = tmp_path / "rapor.html"
    path.write_text(html, encoding="utf-8")
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            page = await browser.new_page(java_script_enabled=javascript)
            await page.goto(path.as_uri())
            return await action(page)
        finally:
            await browser.close()


@pytest.mark.browser
def test_filters_hide_by_severity_and_type(tmp_path: Path) -> None:
    async def action(page):
        seen = []
        await page.get_by_role("checkbox", name="Kritik").uncheck()
        seen.append(await page.locator("article:visible").count())
        await page.get_by_role("checkbox", name="Klavye").uncheck()
        seen.append(await page.locator("article:visible").count())
        seen.append(await page.locator("#filtre-durum").inner_text())
        return seen

    seen = asyncio.run(_in_page(render_html(_report()), tmp_path, javascript=True, action=action))
    assert seen == [2, 1, "3 bulgunun 1 tanesi gösteriliyor."]


@pytest.mark.browser
def test_without_javascript_everything_is_visible(tmp_path: Path) -> None:
    async def action(page):
        return await page.locator("article:visible").count(), await page.get_by_role(
            "checkbox"
        ).count()

    result = asyncio.run(
        _in_page(render_html(_report()), tmp_path, javascript=False, action=action)
    )
    assert result == (3, 0)


# Yalnızca yapının varlığı denetlenir; PDF/UA uygunluğu doğrulanmış sayılmaz.
@pytest.mark.browser
def test_pdf_is_tagged_with_language_and_outline() -> None:
    data = asyncio.run(render_pdf(render_html(_report())))
    assert data.startswith(b"%PDF-")
    for marker in (b"/StructTreeRoot", b"/MarkInfo", b"/Marked true", b"/Outlines", b"/Lang (tr)"):
        assert marker in data, marker
    # Başlıklar ve kanıt görüntüsünün metin karşılığı yapıya girer.
    for marker in (b"/S /H1", b"/S /H2", b"/S /Figure", b"/Alt "):
        assert marker in data, marker


def _assert_own_report_is_clean(tmp_path: Path, page: str) -> None:
    """NFR-10: Yankı'nın raporu Yankı ile taranır; kritik ya da önemli bulgu kalmaz."""
    source = asyncio.run(run_scan(str(FIXTURES / page)))
    assert source.findings
    path = tmp_path / "rapor.html"
    path.write_text(render_html(source), encoding="utf-8")
    own = asyncio.run(run_scan(str(path)))
    serious = [
        f"{f.rule} {f.evidence.check or ''} {f.selector}"
        for f in own.findings
        if f.severity in ("critical", "important") and not f.needs_review
    ]
    assert serious == []


@pytest.mark.browser
def test_comparison_view_has_no_serious_findings(tmp_path: Path) -> None:
    """NFR-10: önce/sonra görünümü de Yankı ile taranır."""
    before, after = _report(), _report([])
    path = tmp_path / "fark.html"
    path.write_text(render_comparison_html(compare_reports(before, after)), encoding="utf-8")
    own = asyncio.run(run_scan(str(path)))
    assert [f for f in own.findings if f.severity in ("critical", "important")] == []


OWN_REPORT_PAGES = ["known_issues/alt_missing.html", "known_issues/modal_broken.html"]


@pytest.mark.browser
@pytest.mark.parametrize("page", OWN_REPORT_PAGES)
def test_own_report_has_no_serious_findings(tmp_path: Path, page: str) -> None:
    _assert_own_report_is_clean(tmp_path, page)


@pytest.mark.browser
@pytest.mark.models
@pytest.mark.parametrize("page", OWN_REPORT_PAGES)
def test_own_report_has_no_serious_findings_with_models(tmp_path: Path, page: str) -> None:
    _assert_own_report_is_clean(tmp_path, page)

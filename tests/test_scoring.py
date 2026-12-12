"""Puanlama (PUA-01..05, SRS §7.2, NFR-06).

Beklenen değerler ``scoring.py`` yazılmadan önce elle hesaplandı:
``S_m = 100 * (1 - min(1, sum(w_i * c_i) / N_m))``, ``P = sum(a_m * S_m) / sum(a_m)``.

Kullanıcı kararları (2026-12-10): "elle incele" bulguları puana girmez; eksik alt
metnin axe ve ALT-01 bulgusu bir kez, içerik modülünde sayılır; çalışamayan ya da
denetleyecek öğesi olmayan modülün puanı yoktur.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from pydantic import ValidationError

from yanki.config import ScoringConfig, YankiConfig
from yanki.core.scan import run_scan
from yanki.core.schema import (
    AltTextReport,
    Evidence,
    Finding,
    ImageAnalysis,
    KeyboardReport,
    RulesSummary,
)
from yanki.core.scoring import compute_score, threshold_failures

CFG = ScoringConfig()


def _finding(
    kind: str,
    severity: str,
    *,
    selector: str = "#a",
    rule: str = "x",
    check: str | None = None,
    confidence: float = 1.0,
    needs_review: bool = False,
) -> Finding:
    return Finding(
        id="f-0000",
        type=kind,
        rule=rule,
        severity=severity,
        selector=selector,
        evidence=Evidence(check=check),
        confidence=confidence,
        needs_review=needs_review,
        recommendation="-",
    )


def _rules(audited: int = 20) -> RulesSummary:
    return RulesSummary(
        tags=["wcag2a"],
        violations=0,
        passes=0,
        incomplete=0,
        inapplicable=0,
        audited_elements=audited,
    )


def _alt(analyzed: int = 8, controls: int = 2, failed: tuple[str, ...] = ()) -> AltTextReport:
    images = [ImageAnalysis(selector=f"#i{i}", status="analyzed") for i in range(analyzed)]
    images += [
        ImageAnalysis(selector=f"#f{i}", status="failed", reason=reason)
        for i, reason in enumerate(failed)
    ]
    audited_images = analyzed + len(failed)
    return AltTextReport(
        backend="fake",
        approach="translate",
        images=images,
        audited_images=audited_images,
        audited_controls=controls,
        audited=audited_images + controls,
    )


def _keyboard(tab_stops: int = 10, error: str | None = None) -> KeyboardReport:
    return KeyboardReport(tab_stops=tab_stops, completed=True, error=error)


def _score(findings, *, rules=None, alt=..., keyboard=..., cfg=CFG):
    return compute_score(
        findings,
        rules=rules or _rules(),
        alt=_alt() if alt is ... else alt,
        keyboard=_keyboard() if keyboard is ... else keyboard,
        cfg=cfg,
    )


def _module(score, name):
    return next(m for m in score.modules if m.module == name)


def _mixed() -> list[Finding]:
    return [
        _finding("rule", "important"),
        _finding("rule", "moderate", selector="#b"),
        _finding("alt_text", "important", confidence=0.8, rule="ALT-06"),
        _finding("alt_text", "moderate", confidence=0.6, needs_review=True, rule="ALT-06"),
        _finding("keyboard", "critical", confidence=0.9, rule="KLV-05"),
    ]


def test_formula_matches_hand_computation() -> None:
    score = _score(_mixed())
    # kural: (0,6 + 0,3) / 20 ; içerik: 0,6*0,8 / 10 ; klavye: 1,0*0,9 / 10
    assert [_module(score, m).score for m in ("rule", "alt_text", "keyboard")] == [95.5, 95.2, 91.0]
    assert score.uncapped == 93.6  # 0,3*95,5 + 0,3*95,2 + 0,4*91,0 = 93,61
    assert (score.overall, score.capped) == (60.0, True)
    content = _module(score, "alt_text")
    assert (content.findings, content.needs_review, content.audited) == (1, 1, 10)
    assert content.weighted_sum == 0.48
    assert score.module_weights == CFG.module_weights  # PUA-02: raporda görünür
    assert score.severity_weights == CFG.severity_weights


def test_review_findings_neither_lower_the_score_nor_cap_it() -> None:
    score = _score([_finding("keyboard", "critical", confidence=0.6, needs_review=True)])
    assert (score.overall, score.capped) == (100.0, False)
    assert _module(score, "keyboard").needs_review == 1


def test_missing_module_has_no_score_and_weights_are_renormalized() -> None:
    score = _score([_finding("rule", "important")], keyboard=None)
    keyboard = _module(score, "keyboard")
    assert (keyboard.score, keyboard.reason) == (None, "disabled")
    # kural 100*(1-0,6/20)=97,0 ; içerik 100 ; (0,3*97 + 0,3*100) / 0,6
    assert score.overall == 98.5
    assert score.weight_covered == pytest.approx(0.6)


def test_nothing_to_audit_is_not_a_perfect_score() -> None:
    score = _score([], alt=_alt(analyzed=0, controls=0))
    content = _module(score, "alt_text")
    assert (content.score, content.reason) == (None, "nothing_to_audit")


def test_findings_without_audited_elements_score_zero() -> None:
    score = _score([_finding("keyboard", "critical")], keyboard=_keyboard(tab_stops=0))
    assert _module(score, "keyboard").score == 0.0


def test_ratio_is_capped_at_one() -> None:
    findings = [_finding("keyboard", "critical", selector=f"#k{i}") for i in range(30)]
    assert _module(_score(findings), "keyboard").score == 0.0


@pytest.mark.parametrize(
    ("alt", "reason"),
    [
        (_alt(analyzed=0, failed=("models_unavailable",)), "models_unavailable"),
        (_alt(analyzed=0, failed=("undecodable",)), "images_not_analyzed"),
        (AltTextReport(backend="fake", approach="translate", error="boom"), "failed"),
        (None, "disabled"),
    ],
)
def test_content_module_that_could_not_run_has_no_score(alt, reason) -> None:
    content = _module(_score([], alt=alt), "alt_text")
    assert (content.score, content.reason) == (None, reason)


def test_single_failed_image_is_left_out_of_the_denominator() -> None:
    alt = _alt(analyzed=3, controls=1, failed=("undecodable",))
    content = _module(
        _score([_finding("alt_text", "important", rule="ALT-06")], alt=alt), "alt_text"
    )
    assert (content.audited, content.score) == (4, 85.0)  # 100*(1-0,6/4)


def test_keyboard_error_before_traversal_has_no_score_and_after_is_partial() -> None:
    failed = _module(_score([], keyboard=_keyboard(tab_stops=0, error="x")), "keyboard")
    assert (failed.score, failed.reason) == (None, "failed")
    partial = _module(_score([], keyboard=_keyboard(error="x")), "keyboard")
    assert (partial.score, partial.partial) == (100.0, True)


def _missing_alt() -> list[Finding]:
    return [
        _finding("rule", "critical", selector="#logo", rule="image-alt"),
        _finding("alt_text", "critical", selector="#logo", rule="ALT-01", check="missing"),
    ]


def test_missing_alt_is_counted_once_in_content() -> None:
    score = _score(_missing_alt())
    assert _module(score, "rule").score == 100.0
    assert _module(score, "alt_text").score == 90.0  # 100*(1-1,0/10)
    assert score.duplicates_excluded == 1


def test_missing_alt_can_be_counted_in_both_modules() -> None:
    score = _score(_missing_alt(), cfg=ScoringConfig(count_missing_alt_once=False))
    assert _module(score, "rule").score == 95.0
    assert _module(score, "alt_text").score == 90.0
    assert score.duplicates_excluded == 0


def test_missing_alt_stays_in_rules_when_content_has_no_score() -> None:
    score = _score(_missing_alt(), alt=_alt(analyzed=0, failed=("models_unavailable",)))
    assert _module(score, "rule").score == 95.0
    assert score.duplicates_excluded == 0
    assert score.capped


def test_no_module_scores_means_no_overall_score() -> None:
    score = _score([], rules=_rules(audited=0), alt=None, keyboard=None)
    assert (score.overall, score.uncapped, score.capped) == (None, None, False)


def test_order_of_findings_does_not_change_the_score() -> None:
    assert _score(_mixed()) == _score(list(reversed(_mixed())))  # NFR-06


@pytest.mark.parametrize(
    "bad",
    [
        {"module_weights": {"rule": 0, "alt_text": 0, "keyboard": 0}},
        {"module_weights": {"rule": 1.0}},
        {"severity_weights": {"critical": -1, "important": 0, "moderate": 0, "low": 0}},
    ],
)
def test_config_rejects_bad_weights(bad) -> None:
    with pytest.raises(ValidationError):
        ScoringConfig(**bad)


# --- Eşikler (CLI-03, RAP-04) --------------------------------------------------------------


def test_min_score_compares_the_overall_score() -> None:
    score = _score(_mixed())  # genel puan 60,0 (tavanlı)
    assert threshold_failures(_mixed(), score, min_score=60.0) == []
    assert len(threshold_failures(_mixed(), score, min_score=60.1)) == 1


def test_min_score_fails_when_there_is_no_score() -> None:
    score = _score([], rules=_rules(audited=0), alt=None, keyboard=None)
    assert len(threshold_failures([], score, min_score=0.0)) == 1
    assert len(threshold_failures([], None, min_score=0.0)) == 1


@pytest.mark.parametrize(
    ("severity", "fail_on", "fails"),
    [
        ("critical", "critical", True),
        ("important", "critical", False),
        ("important", "important", True),
        ("critical", "low", True),
        ("low", "moderate", False),
    ],
)
def test_fail_on_means_that_severity_or_worse(severity, fail_on, fails) -> None:
    findings = [_finding("rule", severity)]
    assert bool(threshold_failures(findings, _score(findings), fail_on=fail_on)) is fails


def test_fail_on_ignores_review_findings() -> None:
    findings = [_finding("keyboard", "critical", needs_review=True)]
    assert threshold_failures(findings, _score(findings), fail_on="low") == []


@pytest.mark.browser
def test_missing_alt_is_matched_on_a_real_page() -> None:
    """axe seçicisi ile ALT-01 seçicisi aynı öğede eşleşmeli (çift sayım kararı)."""
    page = Path(__file__).resolve().parents[1] / "fixtures" / "known_issues" / "alt_missing.html"
    config = YankiConfig.model_validate({"keyboard": {"enabled": False}})
    report = asyncio.run(run_scan(str(page), config))
    assert report.score is not None
    assert report.score.duplicates_excluded == 4
    assert report.score.capped

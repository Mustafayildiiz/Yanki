"""Puanlama: üç alt puan ve genel puan (PUA-01..05, SRS §7.2).

    S_m = 100 * (1 - min(1, sum(w_i * c_i) / N_m))
    P   = sum(a_m * S_m) / sum(a_m)        (puanı olan modüller üzerinden)

``w`` ciddiyet ağırlığı, ``c`` güven skoru (kural bulgularında 1), ``N_m``
modülde denetlenen öğe sayısıdır: kural modülünde axe'ın denetlediği farklı
öğeler, içerik modülünde analiz edilebilen görseller ve adı denetlenen
bağlantı/düğmeler, klavye modülünde sekme durakları.

Kararlar (kullanıcı, 2026-12-10):

- "Elle incele" bulguları puana girmez, sayıları ayrıca verilir (PUA-05).
  Kritik tavanı da yalnızca kesin bulgulara bakar.
- Eksik alt metnin axe ve ALT-01 bulgusu bir kez, içerik modülünde sayılır
  (``count_missing_alt_once``). İçerik puanı yoksa axe bulgusu kuralda kalır.
- Çalışamayan ya da denetleyecek öğesi olmayan modülün puanı yoktur; genel puan
  kalan modüllerin ağırlıklarıyla hesaplanır.

Saf fonksiyonlardır: aynı girdi aynı puanı verir (PUA-04, NFR-06).
"""

from __future__ import annotations

from collections.abc import Sequence

from yanki.config import ScoringConfig
from yanki.core.schema import (
    AltTextReport,
    Finding,
    KeyboardReport,
    ModuleName,
    ModuleScore,
    RulesSummary,
    Score,
    Severity,
)

_DIGITS = 1
_SEVERITY_ORDER: tuple[Severity, ...] = ("critical", "important", "moderate", "low")


def _content_audit(alt: AltTextReport | None) -> tuple[int, str | None]:
    """İçerik modülünün ``N`` değeri; puan verilemiyorsa nedeni."""
    if alt is None:
        return 0, "disabled"
    failed = [r for r in alt.images if r.status == "failed"]
    audited = max(alt.audited - len(failed), 0)
    if alt.error:
        return audited, "failed"
    if any(r.reason == "models_unavailable" for r in failed):
        return audited, "models_unavailable"
    if failed and not any(r.status == "analyzed" for r in alt.images):
        return audited, "images_not_analyzed"
    return audited, None


def _keyboard_audit(keyboard: KeyboardReport | None) -> tuple[int, str | None]:
    if keyboard is None:
        return 0, "disabled"
    if keyboard.error and not keyboard.tab_stops:
        return 0, "failed"
    return keyboard.tab_stops, None


def _module(
    name: ModuleName,
    findings: Sequence[Finding],
    audited: int,
    unavailable: str | None,
    cfg: ScoringConfig,
    *,
    partial: bool = False,
) -> tuple[ModuleScore, float | None]:
    """Modül kaydı ve yuvarlanmamış alt puan."""
    definite = [f for f in findings if not f.needs_review]
    # Sıralı toplam: bulgu sırası kayan nokta sonucunu değiştirmesin (NFR-06).
    total = sum(sorted(cfg.severity_weights[f.severity] * f.confidence for f in definite))
    reason = unavailable
    value: float | None = None
    if reason is None:
        if audited > 0:
            value = 100.0 * (1.0 - min(1.0, total / audited))
        elif definite:
            value = 0.0  # denetlenen öğe yok ama kesin hata var
        else:
            reason = "nothing_to_audit"
    record = ModuleScore(
        module=name,
        score=None if value is None else round(value, _DIGITS),
        audited=audited,
        weighted_sum=round(total, 4),
        findings=len(definite),
        needs_review=len(findings) - len(definite),
        reason=reason,
        partial=partial,
    )
    return record, value


def compute_score(
    findings: Sequence[Finding],
    *,
    rules: RulesSummary,
    alt: AltTextReport | None,
    keyboard: KeyboardReport | None,
    cfg: ScoringConfig,
) -> Score:
    by_type: dict[str, list[Finding]] = {"rule": [], "alt_text": [], "keyboard": []}
    for finding in findings:
        by_type[finding.type].append(finding)

    content_audited, content_reason = _content_audit(alt)
    content = _module("alt_text", by_type["alt_text"], content_audited, content_reason, cfg)

    rule_findings = by_type["rule"]
    duplicates = 0
    if cfg.count_missing_alt_once and content[1] is not None:
        missing = {
            f.selector
            for f in by_type["alt_text"]
            if f.evidence.check == "missing" and not f.needs_review
        }
        kept = [
            f
            for f in rule_findings
            if not (f.rule in cfg.missing_alt_axe_rules and f.selector in missing)
        ]
        duplicates = len(rule_findings) - len(kept)
        rule_findings = kept

    keyboard_audited, keyboard_reason = _keyboard_audit(keyboard)
    results = [
        _module("rule", rule_findings, rules.audited_elements, None, cfg),
        content,
        _module(
            "keyboard",
            by_type["keyboard"],
            keyboard_audited,
            keyboard_reason,
            cfg,
            partial=bool(keyboard and keyboard.error and keyboard.tab_stops),
        ),
    ]

    scored = [(cfg.module_weights[m.module], value) for m, value in results if value is not None]
    covered = sum(weight for weight, _ in scored)
    overall = uncapped = None
    capped = False
    if covered > 0:
        raw = sum(weight * value for weight, value in scored) / covered
        uncapped = overall = round(raw, _DIGITS)
        critical = any(f.severity == "critical" and not f.needs_review for f in findings)
        if critical and overall > cfg.critical_cap:
            overall, capped = cfg.critical_cap, True

    return Score(
        overall=overall,
        uncapped=uncapped,
        capped=capped,
        critical_cap=cfg.critical_cap,
        weight_covered=round(covered, 4),
        modules=[m for m, _ in results],
        module_weights=dict(cfg.module_weights),
        severity_weights=dict(cfg.severity_weights),
        duplicates_excluded=duplicates,
    )


def threshold_failures(
    findings: Sequence[Finding],
    score: Score | None,
    *,
    min_score: float | None = None,
    fail_on: Severity | None = None,
) -> list[str]:
    """Aşılan eşiklerin açıklamaları; boş liste "geçti" demektir (CLI-03, RAP-04).

    ``fail_on`` verilen ciddiyeti ve daha ağırlarını kapsar, yalnızca kesin
    bulgulara bakar. Puan hesaplanamadıysa ``min_score`` geçilmiş sayılmaz.
    """
    failures: list[str] = []
    if min_score is not None:
        if score is None or score.overall is None:
            failures.append(f"puan hesaplanamadı, en düşük puan {min_score:g} doğrulanamıyor")
        elif score.overall < min_score:
            failures.append(f"genel puan {score.overall:g}, en düşük puan {min_score:g}")
    if fail_on is not None:
        levels = _SEVERITY_ORDER[: _SEVERITY_ORDER.index(fail_on) + 1]
        count = sum(1 for f in findings if f.severity in levels and not f.needs_review)
        if count:
            failures.append(f"'{fail_on}' ya da daha ağır {count} kesin bulgu")
    return failures

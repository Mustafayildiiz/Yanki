"""İki taramanın önce/sonra karşılaştırması (RAP-06).

Bulgular ``(tür, kural, denetim, seçici)`` ile eşlenir; ``id`` sırası kullanılmaz.
Bir bulgu yalnızca onu üretebilecek denetim sonraki taramada da çalıştıysa
"giderildi" sayılır; aksi hâlde "karşılaştırılamayan" olur.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from yanki.core.report import (
    MODULE_LABELS,
    SEVERITY_ICONS,
    SEVERITY_LABELS,
    TYPE_LABELS,
    _environment,
    _number,
)
from yanki.core.schema import SEVERITY_ORDER, Finding, ModuleName, ScanReport


@dataclass(frozen=True)
class Comparison:
    before: ScanReport
    after: ScanReport
    resolved: list[Finding]
    added: list[Finding]
    remaining: list[Finding]
    """Her iki taramada da var; sonraki taramadaki hâli."""
    unknown: list[Finding]
    notes: list[str]


def _key(finding: Finding) -> tuple[str, str, str, str]:
    return finding.type, finding.rule, finding.evidence.check or "", finding.selector


def _reason(report: ScanReport, module: ModuleName) -> str | None:
    if report.score is None:
        return "disabled"
    record = next(m for m in report.score.modules if m.module == module)
    if record.partial:
        return "failed"
    return None if record.reason == "nothing_to_audit" else record.reason


def _checked(finding: Finding, other: ScanReport) -> bool:
    """``other`` taraması bu bulguyu üretebilecek denetimi yaptı mı."""
    if finding.type == "rule":
        return True
    reason = _reason(other, finding.type)
    if finding.type == "keyboard":
        return reason is None
    if reason in ("disabled", "failed"):
        return False
    if other.alt_text and any(
        i.selector == finding.selector and i.status == "failed" for i in other.alt_text.images
    ):
        return False
    return finding.evidence.method != "model" or reason is None


def _ordered(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (SEVERITY_ORDER[f.severity], _key(f)))


def compare_reports(before: ScanReport, after: ScanReport) -> Comparison:
    pool: dict[tuple[str, str, str, str], list[Finding]] = defaultdict(list)
    for finding in before.findings:
        pool[_key(finding)].append(finding)

    remaining: list[Finding] = []
    added: list[Finding] = []
    unknown: list[Finding] = []
    for finding in after.findings:
        if pool[_key(finding)]:
            pool[_key(finding)].pop()
            remaining.append(finding)
        elif _checked(finding, before):
            added.append(finding)
        else:
            unknown.append(finding)

    resolved: list[Finding] = []
    for leftover in pool.values():
        for finding in leftover:
            (resolved if _checked(finding, after) else unknown).append(finding)

    notes = []
    if before.page.final_url != after.page.final_url:
        notes.append("Taramalar farklı adreslere ait.")
    if before.tool.yanki != after.tool.yanki or before.tool.models != after.tool.models:
        notes.append("Araç ya da model sürümleri farklı; fark sayfadan kaynaklanmayabilir.")
    if before.config != after.config:
        notes.append("Tarama yapılandırmaları farklı.")

    return Comparison(
        before=before,
        after=after,
        resolved=_ordered(resolved),
        added=_ordered(added),
        remaining=_ordered(remaining),
        unknown=_ordered(unknown),
        notes=notes,
    )


def _score_row(label: str, before: float | None, after: float | None) -> tuple[str, ...]:
    text = tuple("puan yok" if v is None else _number(v) for v in (before, after))
    if before is None or after is None:
        return (label, *text, "-")
    delta = round(after - before, 1)
    return (label, *text, f"{'+' if delta > 0 else ''}{_number(delta)}")


def _module_score(report: ScanReport, module: ModuleName) -> float | None:
    if report.score is None:
        return None
    return next(m.score for m in report.score.modules if m.module == module)


def render_comparison_html(comparison: Comparison) -> str:
    before, after = comparison.before, comparison.after
    scores = [
        _score_row(
            "Genel puan",
            before.score.overall if before.score else None,
            after.score.overall if after.score else None,
        )
    ]
    scores += [
        _score_row(label, _module_score(before, module), _module_score(after, module))
        for module, label in MODULE_LABELS.items()
    ]
    groups = [
        ("giderilen", "Giderilen", comparison.resolved, "Önce vardı, sonra yok."),
        ("yeni", "Yeni", comparison.added, "Önce yoktu, sonra var."),
        ("suren", "Süren", comparison.remaining, "Her iki taramada da var."),
        (
            "belirsiz",
            "Karşılaştırılamayan",
            comparison.unknown,
            "Taramalardan birinde ilgili denetim yapılamadı.",
        ),
    ]
    notes = [
        *comparison.notes,
        "Eşleme öğe seçicisine dayanır: sayfa yapısı değiştiyse aynı sorun hem "
        "giderilmiş hem yeni görünebilir.",
    ]
    return (
        _environment()
        .get_template("compare.html.j2")
        .render(
            c={"before": before, "after": after, "notes": notes},
            scores=scores,
            groups=groups,
            severity_labels=SEVERITY_LABELS,
            severity_icons=SEVERITY_ICONS,
            type_labels=TYPE_LABELS,
        )
    )

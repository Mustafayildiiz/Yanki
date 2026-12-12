"""HTML ve PDF rapor (RAP-01..03, RAP-05, PUA-02, PUA-05, NFR-09, NFR-10).

Rapor tek bir dosyadır: stil ve filtre kodu içinde, kanıt görüntüleri ``data:``
URI olarak gömülüdür; dışarıdan hiçbir şey yüklemez (NFR-07).

Sayfadan gelen her metin Jinja2 otomatik kaçışlamasıyla yazılır; şablonda
``safe`` süzgeci kullanılmaz. Bağlantı yalnızca ``http``, ``https`` ve ``file``
adreslerine verilir. İçerik güvenlik politikası, raporun kendi kodu dışında
betik çalışmasını ayrıca engeller (NFR-09).

Aynı rapor nesnesi aynı HTML'i üretir (NFR-06).
"""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Mapping
from functools import cache
from typing import Any
from urllib.parse import urlsplit

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup
from playwright.async_api import async_playwright

from yanki.core.schema import SEVERITY_ORDER, Evidence, Finding, ScanReport

SEVERITY_LABELS = {"critical": "Kritik", "important": "Önemli", "moderate": "Orta", "low": "Düşük"}
# Ciddiyet yalnızca renkle anlatılmaz: her düzeyin adı ve ayrı bir simgesi vardır.
SEVERITY_ICONS = {"critical": "▲", "important": "◆", "moderate": "●", "low": "○"}
TYPE_LABELS = {"rule": "Kural", "alt_text": "Alt metin", "keyboard": "Klavye"}
MODULE_LABELS = {
    "rule": "Kural uyumu",
    "alt_text": "İçerik kalitesi",
    "keyboard": "Klavye başarısı",
}
REASON_LABELS = {
    "disabled": "modül kapalı",
    "failed": "modül hata verdi",
    "models_unavailable": "model ağırlıkları yok",
    "images_not_analyzed": "görseller analiz edilemedi",
    "nothing_to_audit": "denetlenecek öğe yok",
}

_LINK_SCHEMES = {"http", "https", "file"}

_SCRIPT = """
(function () {
  var panel = document.getElementById("filtre");
  if (!panel) return;
  var items = Array.prototype.slice.call(document.querySelectorAll("article[data-severity]"));
  var status = document.getElementById("filtre-durum");
  function checked(name) {
    var on = {};
    panel.querySelectorAll("input[name=" + name + "]:checked").forEach(function (box) {
      on[box.value] = true;
    });
    return on;
  }
  function apply() {
    var severity = checked("severity"), type = checked("type"), shown = 0;
    items.forEach(function (item) {
      item.hidden = !(severity[item.dataset.severity] && type[item.dataset.type]);
      if (!item.hidden) shown += 1;
    });
    status.textContent = items.length + " bulgunun " + shown + " tanesi gösteriliyor.";
  }
  panel.hidden = false;
  panel.addEventListener("change", apply);
  apply();
})();
"""
_SCRIPT_HASH = base64.b64encode(hashlib.sha256(_SCRIPT.encode("utf-8")).digest()).decode("ascii")


def _number(value: float, digits: int = 1) -> str:
    """Türkçe ondalık virgülüyle sayı."""
    return f"{value:.{digits}f}".replace(".", ",")


def _score_text(value: float) -> str:
    return _number(value, 1)


def _percent(value: float) -> str:
    return f"%{value * 100:g}".replace(".", ",")


def _safe_href(url: str | None) -> str | None:
    if not url:
        return None
    try:
        scheme = urlsplit(url).scheme.lower()
    except ValueError:
        return None
    return url if scheme in _LINK_SCHEMES else None


@cache
def _environment() -> Environment:
    env = Environment(
        loader=PackageLoader("yanki.core.report", "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(number=_number, score=_score_text, percent=_percent, safe_href=_safe_href)
    return env


def _source_label(finding: Finding) -> str:
    """Bulgunun kaynağı; kural sonucu yapay zeka bulgusu gibi sunulmaz."""
    if finding.type == "rule":
        return "Kural denetimi (axe-core)"
    if finding.type == "keyboard":
        return "Klavye testi"
    if finding.evidence.method == "model":
        return "Alt metin analizi (yapay zeka modeli)"
    return "Alt metin analizi (kural tabanlı)"


_EVIDENCE_LABELS = {
    "alt": "Alt metin",
    "alt_translated": "Çeviri (İngilizce)",
    "caption": "Modelin görsel açıklaması",
    "label": "Sınıf",
    "similarity": "Uyum skoru",
    "e5": "E5 benzerliği",
    "clip": "CLIP benzerliği",
    "clip_threshold": "CLIP uyumsuzluk eşiği",
    "lang": "Tespit edilen dil",
    "check": "Denetim",
    "detail": "Ayrıntı",
    "focus": "Odaktaki öğe",
    "trigger": "Modali açan öğe",
    "previous": "Önceki öğe",
    "cycle": "Döngüdeki öğeler",
    "help": "axe açıklaması",
    "failure_summary": "axe hata özeti",
    "axe_impact": "axe etki düzeyi",
}


def _evidence_rows(evidence: Evidence) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    values: dict[str, Any] = {name: getattr(evidence, name, None) for name in _EVIDENCE_LABELS}
    values.update(sorted((evidence.model_extra or {}).items()))
    for name, value in values.items():
        if value is None:
            continue
        if isinstance(value, float):
            value = _number(value, 2)
        elif isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        elif value == "":
            value = "(boş)"
        rows.append((_EVIDENCE_LABELS.get(name, name), str(value)))
    return rows


def _finding_view(finding: Finding, artifacts: Mapping[str, bytes]) -> dict[str, Any]:
    shot = finding.evidence.screenshot
    png = artifacts.get(shot) if shot else None
    return {
        "f": finding,
        "source": _source_label(finding),
        "rows": _evidence_rows(finding.evidence),
        "image": f"data:image/png;base64,{base64.b64encode(png).decode('ascii')}" if png else None,
        "image_path": shot if shot and not png else None,
    }


def render_html(report: ScanReport) -> str:
    """Tarama raporunu tek dosyalık HTML'e dönüştürür.

    Kanıt görüntüleri ``report.artifacts`` içinden gömülür; JSON'dan yüklenmiş
    bir raporda görüntü yerine dosya yolu yazılır.
    """
    ordered = sorted(report.findings, key=lambda f: (SEVERITY_ORDER[f.severity], f.id))
    views = [_finding_view(f, report.artifacts) for f in ordered]
    definite = [v for v in views if not v["f"].needs_review]
    review = [v for v in views if v["f"].needs_review]
    counts = {
        severity: (
            sum(1 for v in definite if v["f"].severity == severity),
            sum(1 for v in review if v["f"].severity == severity),
        )
        for severity in SEVERITY_LABELS
    }
    images = report.alt_text.images if report.alt_text else []
    template = _environment().get_template("report.html.j2")
    return template.render(
        report=report,
        score=report.score,
        definite=definite,
        review=review,
        counts=counts,
        failed_images=[i for i in images if i.status == "failed"],
        severity_labels=SEVERITY_LABELS,
        severity_icons=SEVERITY_ICONS,
        type_labels=TYPE_LABELS,
        module_labels=MODULE_LABELS,
        reason_labels=REASON_LABELS,
        # Raporun kendi sabit kodu; sayfa verisi içermez.
        script=Markup(_SCRIPT),  # noqa: S704
        script_hash=_SCRIPT_HASH,
    )


async def render_pdf(html: str) -> bytes:
    """HTML raporu etiketli ve içindekiler listeli PDF'e dönüştürür (RAP-01).

    Betik kapalı ve ağ çevrimdışıdır: PDF'te her bulgu görünür ve rapor içindeki
    hiçbir şey dışarı istek yapamaz. Chromium'un ürettiği etiketli yapı PDF/UA
    uygunluğunu garanti etmez.
    """
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            context = await browser.new_context(java_script_enabled=False, offline=True)
            page = await context.new_page()
            await page.set_content(html, wait_until="load")
            return await page.pdf(
                format="A4",
                margin={"top": "15mm", "bottom": "15mm", "left": "12mm", "right": "12mm"},
                print_background=True,
                tagged=True,
                outline=True,
            )
        finally:
            await browser.close()

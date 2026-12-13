"""Arayüz metinleri."""

from __future__ import annotations

# Ciddiyet yalnızca renkle anlatılmaz: her düzeyin adı ve ayrı bir simgesi vardır (UI-06).
SEVERITIES = {
    "critical": "▲ Kritik",
    "important": "◆ Önemli",
    "moderate": "● Orta",
    "low": "○ Düşük",
}
TYPES = {"rule": "Kural", "alt_text": "Alt metin", "keyboard": "Klavye"}
MODULES = {"rule": "Kural uyumu", "alt_text": "İçerik kalitesi", "keyboard": "Klavye başarısı"}
REASONS = {
    "disabled": "modül kapalı",
    "failed": "modül hata verdi",
    "models_unavailable": "model ağırlıkları yok",
    "images_not_analyzed": "görseller analiz edilemedi",
    "nothing_to_audit": "denetlenecek öğe yok",
}
STAGES = {
    None: "Sırada bekliyor",
    "loading": "Sayfa yükleniyor",
    "rules": "Kurallar denetleniyor",
    "images": "Görseller toplanıyor",
    "keyboard": "Klavye testi",
    "alt_text": "Alt metinler analiz ediliyor",
    "scoring": "Puan hesaplanıyor",
}
_STAGE_ORDER = list(STAGES)


def number(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def stage_fraction(progress: dict[str, object]) -> tuple[float, str]:
    stage = progress.get("stage")
    index = _STAGE_ORDER.index(stage) if stage in STAGES else 0
    label = STAGES[_STAGE_ORDER[index]]
    step = 0.0
    done, total = progress.get("done"), progress.get("total")
    if isinstance(done, int) and isinstance(total, int) and total > 0:
        step = done / total
        label += f": {done}/{total} görsel"
    return min((index + step) / len(_STAGE_ORDER), 1.0), label


def source(finding: dict[str, object]) -> str:
    """Kural sonucu yapay zeka bulgusu gibi sunulmaz."""
    if finding["type"] == "rule":
        return "Kural denetimi (axe-core)"
    if finding["type"] == "keyboard":
        return "Klavye testi"
    evidence = finding["evidence"]
    if isinstance(evidence, dict) and evidence.get("method") == "model":
        return "Alt metin analizi (yapay zeka modeli)"
    return "Alt metin analizi (kural tabanlı)"

"""Tarama ilerlemesi bildirimi (UI-04). Arayüzden bağımsızdır."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

Stage = Literal["loading", "rules", "images", "keyboard", "alt_text", "scoring"]


@dataclass(frozen=True)
class Progress:
    stage: Stage
    done: int | None = None
    """Aşama içinde tamamlanan öğe sayısı (yalnızca ``alt_text``: görsel)."""
    total: int | None = None


ProgressCallback = Callable[[Progress], None]
"""Eşzamanlı çağrılır; ``alt_text`` olayları ayrı bir iş parçacığından gelir."""


def notify(
    callback: ProgressCallback | None,
    stage: Stage,
    done: int | None = None,
    total: int | None = None,
) -> None:
    """Geri çağrıdaki hata taramayı durdurmaz (NFR-16)."""
    if callback is None:
        return
    try:
        callback(Progress(stage, done, total))
    except Exception:  # noqa: S110 - ilerleme bildirimi taramayı etkilememeli
        pass

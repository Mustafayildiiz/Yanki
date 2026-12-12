"""REST API sunucu ayarları. İstek gövdesinden değiştirilemez (NFR-08)."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

_DEFAULT_HOSTS = ["localhost", "127.0.0.1", "api"]


class ApiSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_dir: Path = Path("scans")
    """SQLite dosyası ve tarama klasörleri. Silmek tüm kayıtları siler."""
    allowed_hosts: list[str] = Field(default_factory=lambda: list(_DEFAULT_HOSTS))
    """Kabul edilen ``Host`` başlıkları (DNS rebinding'e karşı)."""
    max_queue: int = Field(10, ge=0)
    """Bekleyen tarama üst sınırı; taramalar tek tek çalışır."""

    @classmethod
    def from_env(cls) -> ApiSettings:
        values: dict[str, object] = {}
        if data := os.environ.get("YANKI_DATA_DIR"):
            values["data_dir"] = data
        if hosts := os.environ.get("YANKI_API_ALLOWED_HOSTS"):
            values["allowed_hosts"] = [h.strip() for h in hosts.split(",") if h.strip()]
        return cls.model_validate(values)

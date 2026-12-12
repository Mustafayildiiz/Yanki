"""REST API (API-01..05). Yalnızca çekirdeği çağıran ince katmandır.

Çalıştırma::

    uvicorn --factory yanki.api:create_app --host 127.0.0.1 --port 8000

Kimlik doğrulama yoktur: yalnızca yerel makinede dinlemek üzere tasarlandı.
``GET /scans/{id}/evidence/{ad}`` SRS'in uç nokta listesinde yoktur; UI-03'ün
ekran görüntüsü göstermesi için eklendi (kullanıcı kararı, 2026-12-12).
"""

from __future__ import annotations

import json
import os
import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from yanki import __version__
from yanki.api.settings import ApiSettings
from yanki.api.store import Store
from yanki.api.worker import Worker
from yanki.config import YankiConfig, load_config
from yanki.core.alttext import models_available
from yanki.core.errors import TargetError
from yanki.core.netguard import NetworkPolicy
from yanki.core.schema import FindingType, Severity
from yanki.core.target import parse_target

__all__ = ["ApiSettings", "create_app"]

_SCAN_ID = re.compile(r"[0-9a-f]{32}")
_EVIDENCE_NAME = re.compile(r"[0-9a-f]{16}\.png")
_REPORT_TYPES = {
    "json": "application/json",
    "html": "text/html; charset=utf-8",
    "pdf": "application/pdf",
}
_SAFE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "frame-ancestors 'none'",
}


class ScanRequest(BaseModel):
    """Yalnızca adres; güvenlik ayarları sunucudadır (NFR-08)."""

    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=2048)


def _web_url(raw: str) -> str:
    """Yalnızca kimlik bilgisi içermeyen ``http``/``https`` (NFR-08, SRS §7.1)."""
    try:
        target = parse_target(raw)
    except TargetError as exc:
        raise HTTPException(422, {"code": exc.code, "message": exc.message}) from exc
    if target.kind != "url":
        raise HTTPException(
            422, {"code": "invalid_target", "message": "Yalnızca http ve https adresleri."}
        )
    if "@" in urlsplit(target.url).netloc:
        raise HTTPException(
            422, {"code": "invalid_target", "message": "Adres kullanıcı bilgisi içeremez."}
        )
    return target.url


def create_app(
    settings: ApiSettings | None = None,
    *,
    config: YankiConfig | None = None,
    policy: NetworkPolicy | None = None,
) -> FastAPI:
    """Uygulamayı kurar. Argümansız çağrıda ayarlar ortam değişkenlerinden okunur.

    ``YANKI_CONFIG``: tarama yapılandırması (TOML). Yerel ağ taraması yalnızca bu
    dosyadaki ``[scan] allow_private_network`` ile açılır.
    """
    settings = settings or ApiSettings.from_env()
    if config is None:
        path = os.environ.get("YANKI_CONFIG")
        config = load_config(Path(path) if path else None)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        store = Store(settings.data_dir)
        store.interrupt_unfinished()
        worker = Worker(store, config, policy)
        worker.start()
        app.state.store, app.state.worker = store, worker
        try:
            yield
        finally:
            worker.stop()

    app = FastAPI(title="Yankı", version=__version__, lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    def scan_row(request: Request, scan_id: str) -> dict[str, Any]:
        row = request.app.state.store.get(scan_id) if _SCAN_ID.fullmatch(scan_id) else None
        if row is None:
            raise HTTPException(404, {"code": "not_found", "message": "Tarama bulunamadı."})
        return row

    def finished(request: Request, scan_id: str) -> dict[str, Any]:
        row = scan_row(request, scan_id)
        if row["status"] != "done":
            raise HTTPException(
                409,
                {"code": "not_finished", "message": f"Tarama durumu: {row['status']}."},
            )
        return row

    @app.post("/scans", status_code=202)
    def create_scan(body: ScanRequest, request: Request, response: Response) -> dict[str, str]:
        """API-01."""
        url = _web_url(body.url)
        store: Store = request.app.state.store
        if store.counts()[0] >= settings.max_queue:
            raise HTTPException(429, {"code": "queue_full", "message": "Kuyruk dolu."})
        scan_id = uuid.uuid4().hex
        store.create(scan_id, url)
        request.app.state.worker.submit(scan_id, url)
        response.headers["Location"] = f"/scans/{scan_id}"
        return {"id": scan_id, "status": "queued"}

    @app.get("/scans/{scan_id}")
    def get_scan(scan_id: str, request: Request) -> dict[str, Any]:
        """API-02: durum, ilerleme (UI-04) ve puan."""
        row = scan_row(request, scan_id)
        return {
            "id": row["id"],
            "url": row["url"],
            "status": row["status"],
            "progress": {"stage": row["stage"], "done": row["done"], "total": row["total"]},
            "score": json.loads(row["score"]) if row["score"] else None,
            "warnings": json.loads(row["warnings"]) if row["warnings"] else [],
            "error": {"code": row["error_code"], "message": row["error_message"]}
            if row["error_code"]
            else None,
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
        }

    @app.get("/scans/{scan_id}/findings")
    def get_findings(
        scan_id: str,
        request: Request,
        severity: Severity | None = None,
        type_: Annotated[FindingType | None, Query(alias="type")] = None,
    ) -> dict[str, Any]:
        """API-03."""
        finished(request, scan_id)
        found = request.app.state.store.findings(scan_id, severity=severity, type_=type_)
        return {"scan_id": scan_id, "findings": found}

    @app.get("/scans/{scan_id}/report")
    def get_report(
        scan_id: str,
        request: Request,
        fmt: Annotated[str, Query(alias="format", pattern="^(json|html|pdf)$")] = "json",
    ) -> FileResponse:
        """API-04."""
        finished(request, scan_id)
        path = request.app.state.store.scan_dir(scan_id) / f"report.{fmt}"
        if not path.is_file():
            raise HTTPException(404, {"code": "not_found", "message": "Rapor dosyası yok."})
        return FileResponse(path, media_type=_REPORT_TYPES[fmt], headers=_SAFE_HEADERS)

    @app.get("/scans/{scan_id}/evidence/{name}")
    def get_evidence(scan_id: str, name: str, request: Request) -> FileResponse:
        """UI-03: bulgu ekran görüntüsü."""
        scan_row(request, scan_id)
        path = request.app.state.store.scan_dir(scan_id) / "evidence" / name
        if not _EVIDENCE_NAME.fullmatch(name) or not path.is_file():
            raise HTTPException(404, {"code": "not_found", "message": "Kanıt bulunamadı."})
        return FileResponse(path, media_type="image/png", headers=_SAFE_HEADERS)

    @app.get("/health")
    def health(request: Request) -> dict[str, Any]:
        """API-05: model yüklemez, indirme yapmaz."""
        queued, running = request.app.state.store.counts()
        return {
            "status": "ok",
            "version": __version__,
            "models": {
                "available": models_available(config),
                "loaded": request.app.state.worker.models_loaded,
            },
            "queue": {"queued": queued, "running": running},
        }

    return app

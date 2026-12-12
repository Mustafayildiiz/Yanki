"""REST API istemcisi (stdlib). Adres ``YANKI_API_URL`` ile verilir."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

DEFAULT_URL = "http://127.0.0.1:8000"
# Yerel API'ye ortam proxy'si üzerinden gidilmez.
_OPENER = build_opener(ProxyHandler({}))


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base_url: str | None = None) -> None:
        self.base = (base_url or os.environ.get("YANKI_API_URL") or DEFAULT_URL).rstrip("/")
        if urlsplit(self.base).scheme not in ("http", "https"):
            raise ApiError("YANKI_API_URL http ya da https olmalı.")

    def _call(self, path: str, body: dict[str, Any] | None = None) -> bytes:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data else {}
        request = Request(self.base + path, data=data, headers=headers)  # noqa: S310
        try:
            with _OPENER.open(request, timeout=30) as response:
                return response.read()
        except HTTPError as exc:
            try:
                detail = json.loads(exc.read())["detail"]
                message = detail["message"] if isinstance(detail, dict) else "Geçersiz istek."
            except (ValueError, KeyError, TypeError):
                message = f"HTTP {exc.code}"
            raise ApiError(message) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ApiError(f"API'ye ulaşılamadı: {self.base}") from exc

    def create_scan(self, url: str) -> str:
        return json.loads(self._call("/scans", {"url": url}))["id"]

    def scan(self, scan_id: str) -> dict[str, Any]:
        return json.loads(self._call(f"/scans/{scan_id}"))

    def findings(self, scan_id: str) -> list[dict[str, Any]]:
        return json.loads(self._call(f"/scans/{scan_id}/findings"))["findings"]

    def report(self, scan_id: str, fmt: str) -> bytes:
        return self._call(f"/scans/{scan_id}/report?format={fmt}")

    def evidence(self, scan_id: str, path: str) -> bytes:
        return self._call(f"/scans/{scan_id}/evidence/{path.removeprefix('evidence/')}")

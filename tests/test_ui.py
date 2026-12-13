"""Streamlit arayüzü (UI-01, UI-03..06, NFR-07, NFR-10). API yerine taklit sunucu."""

from __future__ import annotations

import ast
import asyncio
import json
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.async_api import async_playwright, expect

from yanki.config import YankiConfig
from yanki.core.scan import run_scan

ROOT = Path(__file__).resolve().parents[1]
SCAN_ID = "a" * 32
EVIL_HOST = "kotu.example"
EVIL = f"![x](https://{EVIL_HOST}/izle.png) <img src=https://{EVIL_HOST}/b.png> [tıkla](https://{EVIL_HOST})"
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63fcffff3f030005fe02fea7351ba10000000049454e44ae426082"
)


def _finding(n: int, kind: str, severity: str, review: bool, **evidence: object) -> dict:
    return {
        "id": f"f-{n:04d}",
        "type": kind,
        "rule": {"rule": "image-alt", "alt_text": "ALT-06", "keyboard": "KLV-05"}[kind],
        "severity": severity,
        "wcag": ["1.1.1"],
        "selector": f"#oge-{n}",
        "evidence": evidence,
        "confidence": 0.62,
        "needs_review": review,
        "recommendation": f"Öneri {n}",
    }


FINDINGS = [
    _finding(1, "rule", "critical", False, html=EVIL),
    _finding(
        2, "alt_text", "important", False, method="model", alt=EVIL, caption=EVIL,
        similarity=0.21, screenshot="evidence/0123456789abcdef.png",
    ),
    _finding(
        3, "keyboard", "moderate", True,
        steps=[{"n": 1, "key": "Tab", "selector": "#a", "role": "link", "name": EVIL}],
    ),
]  # fmt: skip

DONE = {
    "id": SCAN_ID,
    "url": "https://ornek.gov.tr/",
    "status": "done",
    "progress": {"stage": "scoring", "done": None, "total": None},
    "error": None,
    "warnings": [EVIL],
    "score": {
        "overall": 60.0,
        "uncapped": 71.5,
        "capped": True,
        "critical_cap": 60.0,
        "module_weights": {"rule": 0.3, "alt_text": 0.3, "keyboard": 0.4},
        "modules": [
            {"module": "rule", "score": 95.0, "findings": 1, "needs_review": 0, "reason": None},
            {"module": "alt_text", "score": None, "findings": 1, "needs_review": 0,
             "reason": "models_unavailable"},
            {"module": "keyboard", "score": 100.0, "findings": 0, "needs_review": 1,
             "reason": None},
        ],
    },
}  # fmt: skip


class _Api(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def _send(self, status: int, body: object, ctype: str = "application/json") -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        self.server.polls = 0  # type: ignore[attr-defined]
        self._send(202, {"id": SCAN_ID, "status": "queued"})

    def do_GET(self) -> None:
        path = self.path.partition("?")[0]
        if path == f"/scans/{SCAN_ID}":
            polls = self.server.polls  # type: ignore[attr-defined]
            self.server.polls = polls + 1  # type: ignore[attr-defined]
            if polls < 3:
                progress = {"stage": "alt_text", "done": 2, "total": 5}
                self._send(200, {**DONE, "status": "running", "progress": progress, "score": None})
            else:
                self._send(200, DONE)
        elif path.endswith("/findings"):
            self._send(200, {"findings": FINDINGS})
        elif path.endswith("/report"):
            self._send(200, b"rapor", "text/plain")
        elif "/evidence/" in path:
            self._send(200, PNG, "image/png")
        else:
            self._send(404, {"detail": {"message": "yok"}})


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def ui() -> Iterator[str]:
    api = ThreadingHTTPServer(("127.0.0.1", 0), _Api)
    api.polls = 99  # type: ignore[attr-defined]
    threading.Thread(target=api.serve_forever, daemon=True).start()
    port = _free_port()
    env = {**os.environ, "YANKI_API_URL": f"http://127.0.0.1:{api.server_port}"}
    process = subprocess.Popen(  # noqa: S603 - sabit komut
        [sys.executable, "-m", "streamlit", "run", "yanki/ui/streamlit_app.py",
         "--server.address", "127.0.0.1", "--server.port", str(port),
         "--server.fileWatcherType", "none"],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                urlopen(f"{base}/_stcore/health", timeout=1)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.3)
        yield base
    finally:
        process.terminate()
        process.wait(timeout=10)
        api.shutdown()
        api.server_close()


@pytest.mark.browser
def test_scan_progress_score_findings_and_no_external_requests(ui: str) -> None:
    async def run() -> None:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page()
                hosts: set[str] = set()
                page.on("request", lambda r: hosts.add(r.url))
                await page.goto(ui)
                box = page.get_by_label("Sayfa adresi (http ya da https)")
                await box.fill("https://ornek.gov.tr/")
                await box.press("Tab")  # UI-05: klavyeyle gönderim
                await page.get_by_role("button", name="Tara").press("Enter")
                await expect(page.get_by_text("2/5 görsel")).to_be_visible(timeout=30_000)
                await expect(page.get_by_text("60,0 / 100")).to_be_visible(timeout=30_000)
                await expect(page.get_by_text("model ağırlıkları yok")).to_be_visible()
                await expect(page.get_by_text("Kesin bulgular (2)")).to_be_visible()
                await expect(page.get_by_text("Elle incelenecek bulgular (1)")).to_be_visible()
                await expect(page.get_by_text("Öneri 2")).to_be_visible()
                shot = page.get_by_role("img", name="f-0002 bulgusundaki öğenin ekran görüntüsü")
                await expect(shot).to_be_visible()
                assert await page.locator("html").get_attribute("lang") == "tr"
                # Görünmeyen başlık bağlantısı yok (klavye odağı görünür kalmalı).
                assert await page.locator("h1 a, h2 a, h3 a, h4 a").count() == 0

                await page.get_by_text("▲ Kritik", exact=True).click()
                await expect(page.get_by_text("Kesin bulgular (1)")).to_be_visible()
                # Sayfa kaynaklı metin bağlantı ya da uzak görsel olmaz (NFR-07).
                assert await page.locator(f'a[href*="{EVIL_HOST}"]').count() == 0
                assert await page.locator(f'img[src*="{EVIL_HOST}"]').count() == 0
                external = [u for u in hosts if not u.startswith((ui, "data:", "blob:", "ws://"))]
                assert external == []
            finally:
                await browser.close()

    asyncio.run(run())


@pytest.mark.browser
@pytest.mark.parametrize("path", ["/", f"/?scan={SCAN_ID}"])
def test_ui_has_no_serious_findings(ui: str, path: str) -> None:
    """NFR-10, UI-05: arayüz Yankı ile taranır."""
    config = YankiConfig.model_validate({"scan": {"allow_private_network": True}})
    report = asyncio.run(run_scan(ui + path, config))
    assert report.page.lang == "tr"
    names = {e.accessible_name for e in report.elements}
    assert "Tara" in names  # boş (henüz çizilmemiş) sayfa taranmadı
    if "scan=" in path:
        assert any("raporunu indir" in n for n in names)
    assert report.keyboard is not None and report.keyboard.tab_stops >= 2
    serious = [
        f"{f.rule} {f.evidence.check or ''} {f.selector}"
        for f in report.findings
        if f.severity in ("critical", "important") and not f.needs_review
    ]
    assert serious == []


def test_ui_talks_to_the_api_only() -> None:
    for file in (ROOT / "yanki" / "ui").glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert not [n for n in names if n.startswith(("yanki.core", "yanki.api"))], file.name

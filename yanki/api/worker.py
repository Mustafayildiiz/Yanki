"""Arka plan taraması: tek iş parçacığı, sırayla (NFR-02, NFR-06).

Taramalar aynı anda çalışmaz: klavye testinin zamanlama ve piksel ölçümleri
CPU yarışından etkilenmesin. Modeller ilk taramada yüklenir ve bellekte kalır.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import threading

from yanki.api.store import Store
from yanki.config import YankiConfig
from yanki.core.alttext.backend import AltTextBackend, BackendUnavailable, load_backend
from yanki.core.errors import ScanError, TargetError
from yanki.core.evidence import save_evidence
from yanki.core.netguard import NetworkPolicy
from yanki.core.progress import Progress
from yanki.core.report import render_html, render_pdf
from yanki.core.scan import run_scan
from yanki.core.schema import ScanReport

log = logging.getLogger("yanki.api")


class Worker:
    def __init__(
        self, store: Store, config: YankiConfig, policy: NetworkPolicy | None = None
    ) -> None:
        self.store = store
        self.config = config
        self.policy = policy
        self.models_loaded = False
        self._backend: AltTextBackend | None = None
        self._queue: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._thread = threading.Thread(target=self._run, name="yanki-scan", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._queue.put(None)
        self._thread.join(timeout=5)

    def submit(self, scan_id: str, url: str) -> None:
        self._queue.put((scan_id, url))

    def _run(self) -> None:
        while (job := self._queue.get()) is not None:
            scan_id, url = job
            try:
                self._scan(scan_id, url)
            except (TargetError, ScanError) as exc:
                self.store.fail(scan_id, exc.code, exc.message)
            except Exception as exc:  # iş parçacığı ölmemeli (NFR-16)
                log.exception("tarama %s beklenmeyen hatayla bitti", scan_id)
                self.store.fail(scan_id, "internal_error", type(exc).__name__)

    def _alt_backend(self) -> AltTextBackend | None:
        if self._backend is None and self.config.alt_text.enabled:
            try:
                self._backend = load_backend(
                    self.config.alt_text, device=self.config.device, seed=self.config.seed
                )
            except BackendUnavailable:
                return None  # tarama aynı durumu rapora yazar
        return self._backend

    def _scan(self, scan_id: str, url: str) -> None:
        self.store.start(scan_id)

        def progress(event: Progress) -> None:
            self.store.progress(scan_id, event.stage, event.done, event.total)

        report = asyncio.run(
            run_scan(
                url,
                self.config,
                policy=self.policy,
                progress=progress,
                backend=self._alt_backend(),
            )
        )
        if report.alt_text and any(i.status == "analyzed" for i in report.alt_text.images):
            self.models_loaded = self._backend is not None
        self.store.finish(scan_id, report, self._write(scan_id, report))

    def _write(self, scan_id: str, report: ScanReport) -> list[str]:
        """Raporları yazar; kanıt görüntüleri yalnızca bu anda bellektedir."""
        folder = self.store.scan_dir(scan_id)
        folder.mkdir(parents=True, exist_ok=True)
        warnings = list(report.warnings)
        (folder / "report.json").write_text(report.model_dump_json(indent=2) + "\n", "utf-8")
        save_evidence(report, folder)
        html = render_html(report)
        (folder / "report.html").write_text(html, "utf-8")
        try:
            (folder / "report.pdf").write_bytes(asyncio.run(render_pdf(html)))
        except Exception as exc:  # PDF hatası diğer biçimleri düşürmesin
            log.exception("tarama %s için PDF üretilemedi", scan_id)
            warnings.append(f"PDF üretilemedi: {type(exc).__name__}")
        return warnings

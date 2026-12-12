"""Yankı komut satırı (Typer). Yalnızca çekirdeği çağıran ince katmandır.

Çıkış kodları (CLI-03):

- 0: başarılı
- 1: eşik aşıldı (``--min-score`` / ``--fail-on``, RAP-04); rapor yine yazılır
- 2: kullanım hatası (geçersiz ya da politika gereği reddedilen hedef)
- 3: tarama yapılamadı (TAR-05)
"""

from __future__ import annotations

import asyncio
import sys
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Annotated

import typer
from playwright.async_api import Error as PlaywrightError
from pydantic import ValidationError

from yanki import __version__
from yanki.config import YankiConfig, load_config
from yanki.core.alttext import download_models
from yanki.core.alttext.backend import BackendUnavailable
from yanki.core.errors import ScanError, TargetError
from yanki.core.evidence import save_evidence
from yanki.core.report import render_html, render_pdf
from yanki.core.report.compare import compare_reports, render_comparison_html
from yanki.core.scan import run_scan
from yanki.core.schema import ScanReport
from yanki.core.scoring import threshold_failures


class ExitCode(IntEnum):
    OK = 0
    THRESHOLD = 1
    USAGE = 2
    SCAN_FAILED = 3


class Device(StrEnum):
    CPU = "cpu"
    CUDA = "cuda"


class FailOn(StrEnum):
    CRITICAL = "critical"
    IMPORTANT = "important"
    MODERATE = "moderate"
    LOW = "low"


FORMATS = ("json", "html", "pdf")  # RAP-01
_REPORT_SUFFIXES = {".json", ".html", ".htm", ".pdf"}

app = typer.Typer(
    name="yanki",
    help="Yankı: yapay zeka destekli web erişilebilirlik denetim ve puanlama aracı.",
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"yanki {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version_callback, is_eager=True, help="Sürümü yazdır."),
    ] = False,
) -> None:
    """Yankı komutları."""


def _fail(code: ExitCode, message: str) -> typer.Exit:
    typer.echo(f"Hata: {message}", err=True)
    return typer.Exit(int(code))


def _parse_formats(value: str, output: Path | None) -> list[str]:
    asked = {f.strip().lower() for f in value.split(",") if f.strip()}
    unknown = asked - set(FORMATS)
    if unknown or not asked:
        raise _fail(
            ExitCode.USAGE, f"Bilinmeyen rapor biçimi: {', '.join(sorted(unknown)) or value}"
        )
    if output is None and asked != {"json"}:
        raise _fail(
            ExitCode.USAGE,
            "Standart çıktıya yalnızca tek başına JSON yazılır; dosya için '-o' verin.",
        )
    return [f for f in FORMATS if f in asked]


def _report_paths(output: Path, formats: list[str]) -> dict[str, Path]:
    """Tek biçim verilen yola yazılır; birden çoksa uzantı biçime göre değişir."""
    if len(formats) == 1:
        return {formats[0]: output}
    stem = output.name
    if output.suffix.lower() in _REPORT_SUFFIXES:
        stem = output.stem
    return {fmt: output.with_name(f"{stem}.{fmt}") for fmt in formats}


def _write_reports(report: ScanReport, output: Path, formats: list[str]) -> list[Path]:
    paths = _report_paths(output, formats)
    output.parent.mkdir(parents=True, exist_ok=True)
    if "json" in paths:
        paths["json"].write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    html = render_html(report) if {"html", "pdf"} & set(paths) else ""
    if "html" in paths:
        paths["html"].write_text(html, encoding="utf-8")
    try:
        save_evidence(report, output.parent)
    except (OSError, ValueError) as exc:
        typer.echo(f"Uyarı: kanıt görüntüleri yazılamadı: {exc}", err=True)
    if "pdf" in paths:
        try:
            paths["pdf"].write_bytes(asyncio.run(render_pdf(html)))
        except PlaywrightError as exc:
            raise _fail(ExitCode.SCAN_FAILED, f"PDF üretilemedi: {exc}") from exc
    return list(paths.values())


def _parse_viewport(value: str) -> tuple[int, int]:
    try:
        width, height = (int(x) for x in value.lower().split("x", 1))
    except ValueError as exc:
        raise typer.BadParameter("Biçim GENİŞLİKxYÜKSEKLİK olmalı, ör. 1280x800.") from exc
    if width <= 0 or height <= 0:
        raise typer.BadParameter("Görünüm alanı boyutları pozitif olmalı.")
    return width, height


@app.command()
def scan(
    target: Annotated[
        str, typer.Argument(help="Taranacak URL (http/https) ya da yerel HTML dosyası.")
    ],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Raporun yazılacağı dosya. Verilmezse standart çıktı."),
    ] = None,
    fmt: Annotated[
        str,
        typer.Option(
            "--format",
            "-f",
            help="Rapor biçimleri, virgülle: json, html, pdf. html ve pdf için '-o' gerekir.",
        ),
    ] = "json",
    config_path: Annotated[
        Path | None, typer.Option("--config", "-c", help="TOML yapılandırma dosyası.")
    ] = None,
    timeout: Annotated[
        float | None,
        typer.Option("--timeout", min=0.1, help="Sayfa yükleme zaman aşımı (saniye)."),
    ] = None,
    viewport: Annotated[
        str | None, typer.Option("--viewport", help="Görünüm alanı, ör. 1280x800.")
    ] = None,
    locale: Annotated[
        str | None, typer.Option("--locale", help="Tarayıcı dili, ör. tr-TR.")
    ] = None,
    allow_private_network: Annotated[
        bool,
        typer.Option(
            "--allow-private-network",
            help="localhost ve yerel ağ adreslerinin taranmasına izin ver (NFR-08).",
        ),
    ] = False,
    device: Annotated[
        Device | None,
        typer.Option("--device", help="Model çıkarım aygıtı; GPU yoksa CPU kullanılır (CLI-04)."),
    ] = None,
    min_score: Annotated[
        float | None,
        typer.Option(
            "--min-score",
            min=0,
            max=100,
            help="Genel puan bunun altındaysa çıkış kodu 1 (CLI-03).",
        ),
    ] = None,
    fail_on: Annotated[
        FailOn | None,
        typer.Option(
            "--fail-on",
            help="Bu ciddiyette ya da daha ağır kesin bulgu varsa çıkış kodu 1 (CLI-03).",
        ),
    ] = None,
) -> None:
    """Bir sayfayı tarar ve bulguları ortak şemayla raporlar (TAR, KUR, KLV, RAP-01).

    Klavye bulgularının ekran görüntüleri raporun yanındaki ``evidence/``
    klasörüne yazılır (KLV-10).
    """
    formats = _parse_formats(fmt, output)

    try:
        config = load_config(config_path) if config_path else YankiConfig()
    except (OSError, ValueError, ValidationError) as exc:
        raise _fail(ExitCode.USAGE, f"Yapılandırma okunamadı: {exc}") from exc

    overrides: dict[str, object] = {}
    if timeout is not None:
        overrides["navigation_timeout_ms"] = int(timeout * 1000)
    if viewport is not None:
        overrides["viewport_width"], overrides["viewport_height"] = _parse_viewport(viewport)
    if locale is not None:
        overrides["locale"] = locale
    if allow_private_network:
        overrides["allow_private_network"] = True
    if overrides:
        config = config.model_copy(update={"scan": config.scan.model_copy(update=overrides)})
    if device is not None:
        config = config.model_copy(update={"device": device.value})

    try:
        report = asyncio.run(run_scan(target, config))
    except TargetError as exc:
        raise _fail(ExitCode.USAGE, f"{exc.message} [{exc.code}]") from exc
    except ScanError as exc:
        raise _fail(ExitCode.SCAN_FAILED, f"{exc.message} [{exc.code}]") from exc

    if output is None:
        sys.stdout.buffer.write((report.model_dump_json(indent=2) + "\n").encode("utf-8"))
        sys.stdout.flush()
        if report.artifacts:
            typer.echo(
                f"Uyarı: {len(report.artifacts)} kanıt görüntüsü yazılmadı; "
                "görüntüler için raporu '-o' ile bir dosyaya yazın.",
                err=True,
            )
    else:
        written = _write_reports(report, output, formats)
        keyboard = sum(1 for f in report.findings if f.type == "keyboard")
        alt = sum(1 for f in report.findings if f.type == "alt_text")
        typer.echo(
            f"{len(report.findings)} bulgu ({keyboard} klavye, {alt} alt metin), "
            f"{len(report.elements)} öğe. Rapor: {', '.join(str(p) for p in written)}",
            err=True,
        )

    if min_score is None and fail_on is None:
        return
    modules = report.score.modules if report.score else []
    missing = [m.module for m in modules if m.score is None]
    if min_score is not None and missing:
        typer.echo(
            f"Uyarı: genel puan şu modüller olmadan hesaplandı: {', '.join(missing)}.", err=True
        )
    failures = threshold_failures(
        report.findings,
        report.score,
        min_score=min_score,
        fail_on=fail_on.value if fail_on else None,
    )
    if failures:
        typer.echo(f"Eşik aşıldı: {'; '.join(failures)}.", err=True)
        raise typer.Exit(int(ExitCode.THRESHOLD))


@app.command()
def compare(
    before: Annotated[Path, typer.Argument(help="Önceki taramanın JSON raporu.")],
    after: Annotated[Path, typer.Argument(help="Sonraki taramanın JSON raporu.")],
    output: Annotated[Path, typer.Option("--output", "-o", help="Yazılacak HTML dosyası.")],
) -> None:
    """İki taramayı önce/sonra görünümünde karşılaştırır (RAP-06)."""
    reports = []
    for path in (before, after):
        try:
            reports.append(ScanReport.model_validate_json(path.read_bytes()))
        except (OSError, ValidationError) as exc:
            raise _fail(ExitCode.USAGE, f"Rapor okunamadı: {path}: {exc}") from exc
    result = compare_reports(*reports)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_comparison_html(result), encoding="utf-8")
    typer.echo(
        f"Giderilen {len(result.resolved)}, yeni {len(result.added)}, "
        f"süren {len(result.remaining)}, karşılaştırılamayan {len(result.unknown)}. "
        f"Rapor: {output}",
        err=True,
    )


models_app = typer.Typer(help="Alt metin modelleri (Faz 2).", no_args_is_help=True)
app.add_typer(models_app, name="models")


@models_app.command("download")
def models_download(
    config_path: Annotated[
        Path | None, typer.Option("--config", "-c", help="TOML yapılandırma dosyası.")
    ] = None,
    all_approaches: Annotated[
        bool,
        typer.Option("--all", help="Hem çeviri hem çok dilli yolun modellerini indir (ALT-04)."),
    ] = False,
) -> None:
    """Yapılandırmadaki modelleri sabit revizyonlarıyla indirir (NFR-07: yalnızca ağırlık).

    İndirme yeri ``YANKI_MODELS_DIR`` ya da ``HF_HOME`` (Docker'da ``/models``).
    """
    try:
        config = load_config(config_path) if config_path else YankiConfig()
    except (OSError, ValueError, ValidationError) as exc:
        raise _fail(ExitCode.USAGE, f"Yapılandırma okunamadı: {exc}") from exc
    try:
        done = download_models(config, all_approaches=all_approaches)
    except BackendUnavailable as exc:
        raise _fail(ExitCode.USAGE, str(exc)) from exc
    except Exception as exc:
        raise _fail(ExitCode.SCAN_FAILED, f"Model indirilemedi: {exc}") from exc
    for ref in done:
        typer.echo(ref)


if __name__ == "__main__":  # pragma: no cover
    app()

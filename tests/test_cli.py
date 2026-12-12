"""Komut satırı (``yanki scan``) testleri: JSON çıktısı (RAP-01) ve çıkış kodları
(TAR-05, CLI-03: 0 / 1 / 2 / 3), eşikler (RAP-04) ve aygıt seçimi (CLI-04)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from yanki.cli import ExitCode, app
from yanki.config import YankiConfig
from yanki.core.errors import TargetError
from yanki.core.schema import ScanReport

from conftest import PAGES, LocalServer

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.startswith("yanki ")


@pytest.mark.browser
def test_scan_writes_valid_json_report(tmp_path: Path) -> None:
    out = tmp_path / "rapor" / "sonuc.json"
    result = runner.invoke(app, ["scan", str(PAGES / "rules_violations.html"), "-o", str(out)])
    assert result.exit_code == ExitCode.OK, result.output
    report = ScanReport.model_validate_json(out.read_text(encoding="utf-8"))
    assert len([f for f in report.findings if f.type == "rule"]) == 5
    assert report.findings[0].id == "f-0001"
    # Sayfa kaynaklı Türkçe metin bozulmadan yazılır.
    assert "Öne çıkanlar" in out.read_text(encoding="utf-8")


@pytest.mark.browser
def test_scan_to_stdout_is_json() -> None:
    result = runner.invoke(app, ["scan", str(PAGES / "clean.html")])
    assert result.exit_code == ExitCode.OK
    data = json.loads(result.stdout)
    assert data["findings"] == []
    assert data["schema_version"]


@pytest.mark.parametrize(
    "args",
    [
        ["scan", "ftp://ornek.gov.tr"],
        ["scan", "yok-boyle-bir-dosya.html"],
        ["scan", "http://localhost/"],
        ["scan", "http://10.0.0.1/"],
        ["scan", "x.html", "--format", "docx"],
        ["scan", "x.html", "--viewport", "genis"],
        ["scan", "x.html", "--min-score", "101"],
        ["scan", "x.html", "--fail-on", "ciddi"],
        ["scan", "x.html", "--device", "tpu"],
    ],
)
def test_usage_errors_exit_2(args: list[str]) -> None:
    result = runner.invoke(app, args)
    assert result.exit_code == ExitCode.USAGE, result.output


def test_bad_config_file_exit_2(tmp_path: Path) -> None:
    cfg = tmp_path / "yanki.toml"
    cfg.write_text("[scan]\nbilinmeyen = 1\n", encoding="utf-8")
    result = runner.invoke(app, ["scan", str(PAGES / "clean.html"), "--config", str(cfg)])
    assert result.exit_code == ExitCode.USAGE


@pytest.mark.browser
def test_unreachable_page_exit_3(http_server: LocalServer) -> None:
    result = runner.invoke(
        app,
        ["scan", http_server.url("/status/404"), "--allow-private-network"],
    )
    assert result.exit_code == ExitCode.SCAN_FAILED
    assert "http_error" in result.output


@pytest.mark.browser
def test_timeout_option(http_server: LocalServer) -> None:
    result = runner.invoke(
        app,
        ["scan", http_server.url("/slow"), "--allow-private-network", "--timeout", "1"],
    )
    assert result.exit_code == ExitCode.SCAN_FAILED
    assert "navigation_timeout" in result.output


@pytest.mark.browser
@pytest.mark.parametrize(
    ("page", "args", "code"),
    [
        ("rules_violations.html", ["--min-score", "100"], ExitCode.THRESHOLD),
        ("rules_violations.html", ["--min-score", "0"], ExitCode.OK),
        ("rules_violations.html", ["--fail-on", "low"], ExitCode.THRESHOLD),
        ("clean.html", ["--fail-on", "low", "--min-score", "100"], ExitCode.OK),
    ],
)
def test_threshold_exit_codes(tmp_path: Path, page: str, args: list[str], code: ExitCode) -> None:
    out = tmp_path / "sonuc.json"
    result = runner.invoke(app, ["scan", str(PAGES / page), "-o", str(out), *args])
    assert result.exit_code == code, result.output
    # Rapor eşik aşılsa da yazılır (CI çıktıyı saklayabilsin).
    assert ScanReport.model_validate_json(out.read_text(encoding="utf-8")).score is not None


def test_device_option_reaches_the_scan(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    async def fake_run_scan(target: str, config: YankiConfig) -> ScanReport:
        seen.append(config.device)
        raise TargetError("x", "dur")

    monkeypatch.delenv("YANKI_DEVICE", raising=False)
    monkeypatch.setattr("yanki.cli.run_scan", fake_run_scan)
    runner.invoke(app, ["scan", "x.html", "--device", "cuda"])
    runner.invoke(app, ["scan", "x.html"])
    assert seen == ["cuda", "cpu"]


@pytest.mark.parametrize("formats", ["html", "pdf", "json,html"])
def test_formats_that_need_a_file_exit_2_without_output(formats: str) -> None:
    result = runner.invoke(app, ["scan", "x.html", "--format", formats])
    assert result.exit_code == ExitCode.USAGE, result.output
    assert "-o" in result.output


@pytest.mark.browser
@pytest.mark.parametrize("name", ["sonuc", "sonuc.json"])
def test_several_formats_are_written_side_by_side(tmp_path: Path, name: str) -> None:
    result = runner.invoke(
        app,
        ["scan", str(PAGES / "rules_violations.html"), "-f", "json,html,pdf", "-o",
         str(tmp_path / name)],
    )  # fmt: skip
    assert result.exit_code == ExitCode.OK, result.output
    assert ScanReport.model_validate_json((tmp_path / "sonuc.json").read_text(encoding="utf-8"))
    assert "Yankı erişilebilirlik raporu" in (tmp_path / "sonuc.html").read_text(encoding="utf-8")
    assert (tmp_path / "sonuc.pdf").read_bytes().startswith(b"%PDF-")


@pytest.mark.browser
def test_single_format_uses_the_given_path(tmp_path: Path) -> None:
    out = tmp_path / "rapor.htm"
    result = runner.invoke(app, ["scan", str(PAGES / "clean.html"), "-f", "html", "-o", str(out)])
    assert result.exit_code == ExitCode.OK, result.output
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")
    assert not (tmp_path / "rapor.json").exists()

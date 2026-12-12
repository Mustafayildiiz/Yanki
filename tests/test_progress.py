"""Tarama ilerlemesi (UI-04) ve çekirdeğin arayüzlerden bağımsızlığı."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from pathlib import Path

import pytest

from yanki.config import YankiConfig
from yanki.core.alttext.backend import load_backend
from yanki.core.progress import Progress
from yanki.core.scan import run_scan

PAGE = Path(__file__).resolve().parents[1] / "fixtures" / "known_issues" / "alt_missing.html"


@pytest.mark.browser
def test_stages_are_reported_in_order_with_image_counts(tmp_path: Path) -> None:
    config = YankiConfig.model_validate(
        {"alt_text": {"backend": "fake", "cache_dir": str(tmp_path)}}
    )
    events: list[Progress] = []
    report = asyncio.run(run_scan(str(PAGE), config, progress=events.append))
    stages = list(dict.fromkeys(e.stage for e in events))
    assert stages == ["loading", "rules", "images", "keyboard", "alt_text", "scoring"]
    images = [e for e in events if e.stage == "alt_text" and e.total is not None]
    total = len(report.alt_text.images)
    assert [e.done for e in images] == list(range(total + 1))
    assert {e.total for e in images} == {total}


@pytest.mark.browser
def test_failing_callback_does_not_stop_the_scan() -> None:
    def broken(event: Progress) -> None:
        raise RuntimeError("arayüz hatası")

    config = YankiConfig.model_validate({"keyboard": {"enabled": False}})
    assert asyncio.run(run_scan(str(PAGE), config, progress=broken)).score is not None


@pytest.mark.browser
def test_given_backend_is_used(tmp_path: Path) -> None:
    config = YankiConfig.model_validate(
        {
            "keyboard": {"enabled": False},
            "alt_text": {"backend": "fake", "cache_dir": str(tmp_path)},
        }
    )
    backend = load_backend(config.alt_text, device="cpu", seed=0)
    backend.warnings = ["verilen arka uç"]
    page = PAGE.with_name("alt_mismatch.html")
    report = asyncio.run(run_scan(str(page), config, backend=backend))
    assert "verilen arka uç" in report.warnings


def test_core_does_not_import_web_frameworks() -> None:
    code = (
        "import sys, yanki.core.scan, yanki.core.report, yanki.core.report.compare;"
        "bad = [m for m in ('fastapi', 'streamlit', 'uvicorn', 'typer') if m in sys.modules];"
        "sys.exit(','.join(bad) or 0)"
    )
    done = subprocess.run(  # noqa: S603 - sabit komut
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr

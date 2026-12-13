"""REST API (API-01..05, NFR-08, NFR-09, NFR-16)."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from yanki.api import ApiSettings, create_app
from yanki.api.store import Store
from yanki.config import YankiConfig

from conftest import FORBIDDEN_IP, LocalServer, make_policy


def _settings(tmp_path: Path, **kw: object) -> ApiSettings:
    return ApiSettings(data_dir=tmp_path / "data", allowed_hosts=["testserver"], **kw)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    config = YankiConfig.model_validate(
        {"alt_text": {"backend": "fake", "cache_dir": str(tmp_path / "cache")}}
    )
    app = create_app(_settings(tmp_path), config=config, policy=make_policy())
    with TestClient(app) as test_client:
        yield test_client


def _wait(client: TestClient, scan_id: str) -> dict:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        body = client.get(f"/scans/{scan_id}").json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.2)
    raise AssertionError("tarama bitmedi")


@pytest.mark.browser
def test_scan_lifecycle_findings_report_and_evidence(
    client: TestClient, http_server: LocalServer, tmp_path: Path
) -> None:
    url = http_server.url("/pages/rules_violations.html")
    created = client.post("/scans", json={"url": url})
    assert created.status_code == 202, created.text
    scan_id = created.json()["id"]
    assert created.headers["location"] == f"/scans/{scan_id}"

    status = _wait(client, scan_id)
    assert status["status"] == "done", status
    assert status["url"] == url
    assert 0 <= status["score"]["overall"] <= 100
    assert status["progress"]["stage"] == "scoring"

    findings = client.get(f"/scans/{scan_id}/findings").json()["findings"]
    assert findings
    rules = client.get(f"/scans/{scan_id}/findings", params={"type": "rule"}).json()["findings"]
    assert rules and {f["type"] for f in rules} == {"rule"}
    severity = rules[0]["severity"]
    same = client.get(f"/scans/{scan_id}/findings", params={"severity": severity}).json()
    assert {f["severity"] for f in same["findings"]} == {severity}

    for fmt, start, ctype in (
        ("json", b"{", "application/json"),
        ("html", b"<!doctype html>", "text/html"),
        ("pdf", b"%PDF-", "application/pdf"),
    ):
        report = client.get(f"/scans/{scan_id}/report", params={"format": fmt})
        assert report.status_code == 200, fmt
        assert report.content.startswith(start) and report.headers["content-type"].startswith(ctype)
        assert report.headers["x-content-type-options"] == "nosniff"

    shots = [f["evidence"]["screenshot"] for f in findings if f["evidence"]["screenshot"]]
    assert shots
    image = client.get(f"/scans/{scan_id}/evidence/{shots[0].removeprefix('evidence/')}")
    assert image.status_code == 200 and image.content.startswith(b"\x89PNG")


@pytest.mark.browser
def test_failed_scan_reports_the_error_code(client: TestClient, http_server: LocalServer) -> None:
    scan_id = client.post("/scans", json={"url": http_server.url("/status/404")}).json()["id"]
    status = _wait(client, scan_id)
    assert (status["status"], status["error"]["code"]) == ("failed", "http_error")
    assert client.get(f"/scans/{scan_id}/findings").status_code == 409
    assert client.get(f"/scans/{scan_id}/report").status_code == 409


@pytest.mark.browser
def test_private_address_is_blocked(client: TestClient, http_server: LocalServer) -> None:
    url = f"http://{FORBIDDEN_IP}:{http_server.port}/pages/clean.html"
    scan_id = client.post("/scans", json={"url": url}).json()["id"]
    assert _wait(client, scan_id)["error"]["code"] == "blocked_target"
    assert http_server.hits["/pages/clean.html"] == 0


@pytest.mark.parametrize(
    "body",
    [
        {"url": "file:///etc/passwd"},
        {"url": "/etc/passwd"},
        {"url": "ftp://ornek.gov.tr"},
        {"url": "http://kullanici:parola@ornek.gov.tr/"},
        {"url": ""},
        {"url": "https://ornek.gov.tr", "allow_private_network": True},
        {},
    ],
)
def test_bad_requests_are_rejected(client: TestClient, body: dict) -> None:
    response = client.post("/scans", json=body)
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("headers", [{"content-type": "text/plain"}, {}])
def test_post_without_json_content_type_creates_nothing(
    client: TestClient, headers: dict[str, str]
) -> None:
    # Başka bir sitenin ön denetimsiz (CORS "simple") gönderimi tarama başlatamasın.
    response = client.post("/scans", content=b'{"url":"https://ornek.gov.tr"}', headers=headers)
    assert response.status_code in (415, 422), response.text
    assert client.get("/health").json()["queue"] == {"queued": 0, "running": None}


def test_unknown_host_header_is_rejected(client: TestClient) -> None:
    assert client.get("/health", headers={"host": "kotu.example"}).status_code == 400


@pytest.mark.parametrize(
    "path",
    [
        "/scans/00000000000000000000000000000000",
        "/scans/yok",
        "/scans/00000000000000000000000000000000/findings",
        "/scans/00000000000000000000000000000000/report",
        "/scans/00000000000000000000000000000000/evidence/0123456789abcdef.png",
    ],
)
def test_unknown_scan_is_404(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("name", ["report.json", "..%2Freport.json", "0123456789abcdef.txt"])
def test_evidence_names_are_strict(client: TestClient, name: str) -> None:
    response = client.get(f"/scans/{'0' * 32}/evidence/{name}")
    assert response.status_code in (404, 422)


def test_health_does_not_load_models(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["version"]
    assert body["models"] == {"available": True, "loaded": False}  # sahte arka uç
    assert body["queue"] == {"queued": 0, "running": None}


def test_health_reports_missing_weights(tmp_path: Path) -> None:
    with TestClient(create_app(_settings(tmp_path), config=YankiConfig())) as client:
        assert client.get("/health").json()["models"]["available"] is False


def test_queue_limit(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path, max_queue=0), config=YankiConfig())
    with TestClient(app) as client:
        assert client.post("/scans", json={"url": "https://ornek.gov.tr"}).status_code == 429


def test_interrupted_scans_are_marked_failed_on_start(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    store = Store(settings.data_dir)
    store.create("a" * 32, "https://ornek.gov.tr")
    store.start("a" * 32)
    with TestClient(create_app(settings, config=YankiConfig())) as client:
        body = client.get(f"/scans/{'a' * 32}").json()
    assert (body["status"], body["error"]["code"]) == ("failed", "interrupted")
    with sqlite3.connect(settings.data_dir / "yanki.sqlite") as db:
        assert db.execute("select count(*) from scans").fetchone() == (1,)

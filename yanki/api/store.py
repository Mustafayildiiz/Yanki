"""Tarama kayıtları (SRS §7.1: Scan, Finding, Score) SQLite'ta tutulur.

Öğe, görsel analizi ve klavye adımı kayıtları tarama klasöründeki
``report.json`` içindedir; ayrı tabloları yoktur. Her çağrı kendi bağlantısını
açar; istek iş parçacıkları ve tarama iş parçacığı aynı nesneyi kullanabilir.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from yanki.core.schema import ScanReport

_SCHEMA = """
create table if not exists scans (
    id text primary key,
    url text not null,
    status text not null,
    stage text,
    done integer,
    total integer,
    score text,
    warnings text,
    error_code text,
    error_message text,
    created_at text not null,
    started_at text,
    finished_at text
);
create table if not exists findings (
    scan_id text not null references scans(id) on delete cascade,
    id text not null,
    type text not null,
    severity text not null,
    needs_review integer not null,
    data text not null,
    primary key (scan_id, id)
);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat()


class Store:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "yanki.sqlite"
        with self._db() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("pragma foreign_keys = on")
                yield db
        finally:
            db.close()

    def scan_dir(self, scan_id: str) -> Path:
        return self.data_dir / "scans" / scan_id

    def create(self, scan_id: str, url: str) -> None:
        with self._db() as db:
            db.execute(
                "insert into scans (id, url, status, created_at) values (?, ?, 'queued', ?)",
                (scan_id, url, _now()),
            )

    def start(self, scan_id: str) -> None:
        with self._db() as db:
            db.execute(
                "update scans set status = 'running', started_at = ? where id = ?",
                (_now(), scan_id),
            )

    def progress(self, scan_id: str, stage: str, done: int | None, total: int | None) -> None:
        with self._db() as db:
            db.execute(
                "update scans set stage = ?, done = ?, total = ? where id = ?",
                (stage, done, total, scan_id),
            )

    def fail(self, scan_id: str, code: str, message: str) -> None:
        with self._db() as db:
            db.execute(
                "update scans set status = 'failed', error_code = ?, error_message = ?, "
                "finished_at = ? where id = ?",
                (code, message, _now(), scan_id),
            )

    def finish(self, scan_id: str, report: ScanReport, warnings: list[str]) -> None:
        with self._db() as db:
            db.executemany(
                "insert into findings values (?, ?, ?, ?, ?, ?)",
                [
                    (scan_id, f.id, f.type, f.severity, int(f.needs_review), f.model_dump_json())
                    for f in report.findings
                ],
            )
            db.execute(
                "update scans set status = 'done', score = ?, warnings = ?, finished_at = ? "
                "where id = ?",
                (
                    report.score.model_dump_json() if report.score else None,
                    json.dumps(warnings, ensure_ascii=False),
                    _now(),
                    scan_id,
                ),
            )

    def interrupt_unfinished(self) -> None:
        """Sunucu kapanınca yarım kalan taramalar bir daha çalışmaz."""
        with self._db() as db:
            db.execute(
                "update scans set status = 'failed', error_code = 'interrupted', "
                "error_message = 'Sunucu tarama bitmeden kapandı.', finished_at = ? "
                "where status in ('queued', 'running')",
                (_now(),),
            )

    def get(self, scan_id: str) -> dict[str, Any] | None:
        with self._db() as db:
            row = db.execute("select * from scans where id = ?", (scan_id,)).fetchone()
        return dict(row) if row else None

    def counts(self) -> tuple[int, str | None]:
        """Bekleyen tarama sayısı ve çalışan taramanın kimliği."""
        with self._db() as db:
            queued = db.execute("select count(*) from scans where status = 'queued'").fetchone()[0]
            running = db.execute("select id from scans where status = 'running'").fetchone()
        return queued, running[0] if running else None

    def findings(
        self, scan_id: str, *, severity: str | None = None, type_: str | None = None
    ) -> list[dict[str, Any]]:
        query = "select data from findings where scan_id = ?"
        values: list[str] = [scan_id]
        if severity:
            query += " and severity = ?"
            values.append(severity)
        if type_:
            query += " and type = ?"
            values.append(type_)
        with self._db() as db:
            rows = db.execute(query + " order by id", values).fetchall()
        return [json.loads(row["data"]) for row in rows]

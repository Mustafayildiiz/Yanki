"""Set A veri bütünlüğü ve ölçüm yardımcıları (SRS §8.1, ALT-06, NFR-03).

Model çalıştırılmaz; doğruluk ``experiments/alt_eval.py`` ile ölçülür.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SET_A = ROOT / "fixtures" / "alt_text_labeled"


def _load_alt_eval():
    spec = importlib.util.spec_from_file_location("alt_eval", ROOT / "experiments" / "alt_eval.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass modülü sys.modules'ta arar
    spec.loader.exec_module(module)
    return module


alt_eval = _load_alt_eval()


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    with (SET_A / "labels.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_set_a_size_and_images(rows):
    assert 150 <= len(rows) <= 200  # SRS §8.1 hedefi
    assert len({r["image"] for r in rows}) == len(rows)
    digests = {hashlib.sha256((SET_A / r["image"]).read_bytes()).hexdigest() for r in rows}
    assert len(digests) == len(rows), "aynı görsel iki satırda (dev/test sızıntısı)"


def test_set_a_labels_match_alt(rows):
    for r in rows:
        assert r["label"] in alt_eval.LABELS and r["label_a"] in alt_eval.LABELS, r["image"]
        assert (r["label"] == "eksik") == (not r["alt"].strip()), r["image"]
        assert r["page_lang"] in ("tr", "en"), r["image"]


def test_set_a_reconciliation_only_touches_generic_rows(rows):
    # label_a yapım etiketidir; uzlaşmada yalnızca dosya adı / boş ifade satırları değişti.
    for r in rows:
        expected = "uyumsuz" if r["variant"] == "genel_ifade" else r["label_a"]
        assert r["label"] == expected, r["image"]


def test_set_a_split_is_stratified(rows):
    counts = Counter((r["label_a"], r["split"]) for r in rows)  # ayrım yapımda kuruldu
    assert {split for _, split in counts} == {"dev", "test"}
    for label in alt_eval.LABELS:
        assert counts[label, "dev"] == counts[label, "test"] > 0, label


def test_set_a_sources_cover_every_image(rows):
    lines = (SET_A / "SOURCES.md").read_text(encoding="utf-8").splitlines()
    for r in rows:
        line = next(x for x in lines if x.startswith(f"| `{r['image']}` |"))
        digest = hashlib.sha256((SET_A / r["image"]).read_bytes()).hexdigest()[:16]
        assert f"`{digest}`" in line
        assert "| CC0 |" in line or "| Public domain |" in line


def test_blind_page_matches_set_and_hides_labels(rows):
    page = (SET_A / "blind" / "index.html").read_text(encoding="utf-8")
    shown = [part.split('"')[0] for part in page.split('data-image="')[1:]]
    by_image = {r["image"]: r for r in rows}
    assert len(shown) == len(set(shown)) == 60
    assert Counter(by_image[i]["label_a"] for i in shown) == {
        "uygun": 20,
        "yetersiz": 20,
        "uyumsuz": 20,
    }
    assert "label_a" not in page and 'value="eksik"' not in page


def _write(path: Path, header: str, *lines: str) -> None:
    path.write_text("\n".join((header, *lines)) + "\n", encoding="utf-8")


def test_kappa_uses_only_second_labelled_rows(tmp_path):
    _write(
        tmp_path / "labels.csv",
        "image,alt,label_a,label_b,label,split",
        "a.jpg,x,uygun,,uygun,dev",
        "b.jpg,y,uyumsuz,,uyumsuz,test",
        "c.jpg,z,yetersiz,,yetersiz,dev",
    )
    rows = alt_eval.load_set_a(tmp_path)
    assert alt_eval.agreement(rows) == (None, 0)

    # Tarayıcıdan inen dosya BOM taşıyabilir.
    _write(tmp_path / "labels_b.csv", "﻿image,label_b", "a.jpg,uygun", "b.jpg,uyumsuz")
    rows = alt_eval.load_set_a(tmp_path)
    assert alt_eval.agreement(rows) == (1.0, 2)
    assert [r["image"] for r in alt_eval.select_split(rows, "dev")] == ["a.jpg", "c.jpg"]
    assert len(alt_eval.select_split(rows, "all")) == 3


def test_second_labels_with_unknown_image_are_rejected(tmp_path):
    _write(tmp_path / "labels.csv", "image,alt,label_a,label", "a.jpg,x,uygun,uygun")
    _write(tmp_path / "labels_b.csv", "image,label_b", "zzz.jpg,uygun")
    with pytest.raises(SystemExit):
        alt_eval.load_set_a(tmp_path)


def test_macro_f1_without_missing_class():
    gold = ["uygun", "uyumsuz", "eksik"]
    pred = ["uygun", "uygun", "eksik"]
    result = alt_eval.prf(gold, pred)
    assert result["macro_f1"] > result["macro_f1_model"]  # eksik sonucu yukarı çeker


def test_auc_is_threshold_free():
    assert alt_eval.auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert alt_eval.auc([0.5], [0.5]) == 0.5
    assert alt_eval.auc([], [0.1]) is None


def test_grid_can_skip_blip2():
    names = [name for name, _ in alt_eval.grid(("blip2-opt-2.7b",))]
    assert len(names) == 6 and not any("blip2" in n for n in names)


def test_failed_rows_count_as_wrong_and_are_reported(rows):
    # Ağırlık yok (conftest boş model dizinine yönlendirir): model satırları analiz edilemez.
    sample = [next(r for r in rows if r["label"] == lbl) for lbl in alt_eval.LABELS]
    res = alt_eval.classify_rows(sample, alt_eval.real_config())
    assert res["failed"] >= 2
    assert res["failures"] == {"models_unavailable": res["failed"]}
    assert res["macro_f1"] < 1.0
    assert "GEÇERSİZ" in alt_eval.summary_line("aday", res)


def test_clip_cut_is_midpoint_below_the_best_observed_value():
    gold = ["uygun", "yetersiz", "yetersiz", "uyumsuz", "uyumsuz"]
    clip = [0.30, 0.26, 0.22, 0.14, 0.10]
    rows = [{"label": g} for g in gold]
    predictions = [
        {"similarity": 0.9 if g == "uygun" else 0.2, "clip_raw": c, "pred": g}
        for g, c in zip(gold, clip, strict=True)
    ]
    cut, score = alt_eval.calibrate_clip_cut(rows, predictions, ok_threshold=0.55)
    assert score == 1.0
    assert cut == pytest.approx((0.22 + 0.14) / 2)

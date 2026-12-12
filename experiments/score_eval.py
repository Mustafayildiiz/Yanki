"""Puan sıralaması ile bilinen hata yükü arasındaki Spearman korelasyonu (SRS §7.2, §8.2).

Kullanım (konteynerde, gerçek modellerle):

    python experiments/score_eval.py
    python experiments/score_eval.py --json reports/score_eval.json

Tanımlar (ölçümden **önce** sabitlendi):

- Sayfalar: Set B ve Set C'nin tamamı.
- **Bilinen hata yükü (ana tanım):** sayfanın ``*.expected.json`` dosyasındaki
  klavye ve alt metin beklentilerinden açıkça ``needs_review: true`` denmeyenlerin
  varsayılan ciddiyet ağırlıkları toplamı (alan yazılmamışsa hata sayılır).
  Model gerektiren beklentiler dâhildir.
- **İkincil tanım:** aynı beklentilerin sayısı (ağırlıksız).
- Puan: varsayılan yapılandırmayla taramanın genel puanı; tavanlı ve tavansız.
- Beklenen yön negatiftir: yük arttıkça puan düşmeli. SRS bir eşik vermez.

Sınırlar: ana tanım puanla aynı ağırlıkları kullanır; fixture'lar küçük ve çoğu
tek hata türü içerir; aynı sayfalar dedektörlerin testinde de kullanılır; axe
ihlalleri beklenti dosyalarında yer almaz. Sonuç gerçek sitelerdeki sıralamayı
göstermez. Ağırlıklar bu sonuca göre ayarlanmaz.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from pathlib import Path

from yanki.config import YankiConfig
from yanki.core.scan import run_scan

ROOT = Path(__file__).resolve().parents[1]
SETS = {"B": ROOT / "fixtures" / "known_issues", "C": ROOT / "fixtures" / "clean"}


def known_issues(page: Path) -> list[str]:
    """Sayfanın bilinen hatalarının ciddiyetleri."""
    spec = json.loads(page.with_suffix(".expected.json").read_text(encoding="utf-8"))
    items = spec["expected"] + spec.get("alt_text", {}).get("expected", [])
    return [item["severity"] for item in items if not item.get("needs_review", False)]


def spearman(x: list[float], y: list[float]) -> float:
    return statistics.correlation(x, y, method="ranked")


async def collect() -> list[dict[str, object]]:
    config = YankiConfig()
    rows: list[dict[str, object]] = []
    for set_name, folder in SETS.items():
        for page in sorted(folder.glob("*.html")):
            severities = known_issues(page)
            report = await run_scan(str(page), config)
            score = report.score
            if score is None:
                raise RuntimeError(f"puan üretilmedi: {page.name}")
            rows.append(
                {
                    "set": set_name,
                    "page": page.name,
                    "load": round(sum(config.scoring.severity_weights[s] for s in severities), 2),
                    "count": len(severities),
                    "score": score.overall,
                    "uncapped": score.uncapped,
                    "modules": {m.module: m.score for m in score.modules},
                }
            )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, help="Sonuçları bu dosyaya da yaz.")
    args = parser.parse_args()

    rows = asyncio.run(collect())
    print(f"{'set':3} {'sayfa':32} {'yük':>5} {'adet':>4} {'puan':>6} {'tavansız':>8}  modüller")
    for row in sorted(rows, key=lambda r: (r["load"], r["page"])):
        modules = " ".join(f"{k}={v}" for k, v in row["modules"].items())
        print(
            f"{row['set']:3} {row['page']:32} {row['load']:>5} {row['count']:>4} "
            f"{row['score']!s:>6} {row['uncapped']!s:>8}  {modules}"
        )

    scored = [r for r in rows if r["score"] is not None]
    results = {
        f"{load}_vs_{score}": round(
            spearman([r[load] for r in scored], [r[score] for r in scored]), 3
        )
        for load in ("load", "count")
        for score in ("score", "uncapped")
    }
    distinct = {name: len({r[name] for r in scored}) for name in ("load", "score", "uncapped")}
    print(f"\nn = {len(scored)} sayfa; farklı değer sayısı: {distinct}")
    for name, rho in results.items():
        print(f"Spearman {name}: {rho}")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        data = {"n": len(scored), "spearman": results, "distinct": distinct, "pages": rows}
        args.json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Uji kesesuaian peringkat prioritas sistem dengan urutan pakar (RM3).

Langkah:
1. Jalankan alur sekali (latih + klasifikasi).
2. Hitung peringkat lima aspek untuk setiap restoran dengan modul keputusan.
3. Bandingkan dengan urutan gabungan dua pakar pada ``data/reference/urutan_pakar.csv``
   (kolom: restoran, pakar, aspek, peringkat_pakar; pakar = praktisi/akademisi;
   1 = paling mendesak). Nilai ``restoran`` harus sama dengan kolom ``restaurant``
   pada data ulasan.
4. Tulis ρ per restoran dan per pakar, Kendall W, uji tanda (dengan dan tanpa
   restoran bertanda), uji tanda berpasangan terhadap urutan volume keluhan saja,
   dan kesesuaian peringkat 1.

Contoh::

    python scripts/uji_pakar.py --pakar data/reference/urutan_pakar.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.analysis.expert import laporan_pakar  # noqa: E402
from rra.config import Config  # noqa: E402
from rra.decision.per_restoran import keputusan_per_restoran  # noqa: E402
from rra.pipeline import Pipeline  # noqa: E402


def baca_pakar(path: Path) -> dict[str, dict[str, list[str]]]:
    rows: dict[str, dict[str, list[tuple[int, str]]]] = defaultdict(lambda: defaultdict(list))
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not (row.get("peringkat_pakar") or "").strip():
                continue
            rows[row["restoran"].strip()][row["pakar"].strip().lower()].append(
                (int(row["peringkat_pakar"]), row["aspek"].strip().lower())
            )
    return {kode: {nama: [aspek for _, aspek in sorted(items)] for nama, items in per.items()}
            for kode, per in rows.items()}


def peringkat_sistem(pipeline: Pipeline) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Urutan aspek menurut skor komposit dan menurut volume keluhan saja."""
    output = pipeline.run()
    bersih = output.clean_reviews
    per_restoran = keputusan_per_restoran(
        pipeline.decision_module, pipeline.load_reviews(), output.predictions,
        clean_text={c.review_id: c.text_clean for c in bersih},
        clauses={c.review_id: c.clauses for c in bersih}, model_name=output.model_name)
    komposit = {nama: [p.aspect for p in k.priorities] for nama, k in per_restoran.items()}
    volume = {nama: [p.aspect for p in sorted(k.priorities, key=lambda p: (-p.volume, p.rank))]
              for nama, k in per_restoran.items()}
    return komposit, volume


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pakar", default="data/reference/urutan_pakar.csv")
    parser.add_argument("--out", default="reports/uji_pakar.json")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = Config.load(root=root)
    pakar_path = Path(args.pakar) if Path(args.pakar).is_absolute() else root / args.pakar
    if not pakar_path.exists():
        print(f"Berkas urutan pakar belum ada: {pakar_path}\n"
              "Salin data/reference/urutan_pakar_template.csv lalu isi peringkat pakar.",
              file=sys.stderr)
        return 1

    sistem, volume = peringkat_sistem(Pipeline(cfg))
    laporan = laporan_pakar(sistem, volume, baca_pakar(pakar_path))
    uji = laporan["uji_median"]

    target = Path(args.out) if Path(args.out).is_absolute() else root / args.out
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(laporan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Restoran dinilai: {uji['n']} · median ρ = {uji['median']} · p = {uji['p']}")
    print("Keputusan:", "H0 ditolak" if uji["tolak_h0"] else "H0 tidak ditolak")
    banding = laporan["uji_pembanding"]
    print(f"Pembanding volume saja: S = {banding['s']} dari {banding['n']} · p = {banding['p']}")
    if laporan["restoran_bertanda"]:
        print("Restoran bertanda (W < 0,70):", ", ".join(laporan["restoran_bertanda"]))
    for item in laporan["restoran_dilewati"]:
        print(f"Dilewati: {item['restoran']} — {item['alasan']}")
    print(f"Hasil ditulis: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Hitung kesepakatan antar-anotator (κ Cohen empat kategori, proposal 3.1.4).

Setiap pasangan (ulasan, aspek) pada ulasan yang dilabeli kedua anotator
diberi satu dari empat kategori — tidak dibahas, positif, netral, negatif —
lalu κ Cohen dihitung secara keseluruhan dan untuk setiap aspek. Ambang
prasyarat RM3 adalah κ keseluruhan ≥ 0,61 (kesepakatan substansial menurut
Landis & Koch, 1977).

Contoh::

    python scripts/compute_kappa.py \
        --first data/reference/anotator_1.csv \
        --second data/reference/anotator_2.csv \
        --out reports/kappa.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.analysis.agreement import ringkas_kappa  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", required=True, help="Berkas anotator pertama.")
    parser.add_argument("--second", required=True, help="Berkas anotator kedua.")
    parser.add_argument("--out", default=None, help="Berkas JSON keluaran.")
    args = parser.parse_args()

    first, second = Path(args.first), Path(args.second)
    for path in (first, second):
        if not path.exists():
            print(f"Berkas tidak ditemukan: {path}", file=sys.stderr)
            return 1

    results = ringkas_kappa(first, second)

    print("Kesepakatan antar-anotator (κ Cohen, empat kategori)")
    print("=" * 62)
    print(f"Ulasan yang dilabeli kedua anotator: {results['n_ulasan']}")
    for nama, hasil in [("keseluruhan", results["keseluruhan"]), *results["per_aspek"].items()]:
        print(f"{nama:12s} n={hasil['n']:5d}  kesepakatan={hasil['kesepakatan_teramati']:.4f}  "
              f"κ={hasil['kappa']:.4f}  ({hasil['tafsiran']})")
    print()

    if args.out:
        target = Path(args.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Hasil ditulis: {target}")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

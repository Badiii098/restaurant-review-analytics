#!/usr/bin/env python3
"""Periksa delapan restoran sampel terhadap kriteria purposive proposal (subbab 3.1.3).

Sampel ditetapkan peneliti pada kolom ``sampel`` di ``config/restaurants.csv``.
Kriterianya dibaca dari ``config/default.yaml`` (blok ``sampling``):

1. aktif dan terverifikasi di Google Maps (``aktif = 1``);
2. minimal ``min_ulasan`` ulasan di Google Maps (kolom ``ulasan_maps``);
3. paling banyak ``maks_per_kategori`` restoran per kategori.

Skrip ini hanya membaca dan tidak pernah mengubah ``restaurants.csv``. Kode
keluar 0 bila semua kriteria terpenuhi, 1 bila tidak.

Contoh::

    python scripts/pilih_restoran.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.config import Config  # noqa: E402
from rra.io_layer.scope import load_candidates, load_sample, periksa_sampel  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = Config.load(root=root)
    daftar = root / "config" / "restaurants.csv"
    sampel = load_sample(daftar)
    print(f"Sampel purposive: {len(sampel)} restoran dari {len(load_candidates(daftar))} kandidat")
    for row in sampel:
        print(f"  {row['kode']}  {row.get('nama', ''):34s} {row.get('kategori', ''):20s} "
              f"ulasan di Maps {row.get('ulasan_maps') or '-':>6s}  target {row.get('target_sampel') or '-':>4s}")
    masalah = periksa_sampel(sampel, n=int(cfg.get("sampling.n_restoran", 8)),
                             min_ulasan=int(cfg.get("sampling.min_ulasan", 300)),
                             maks_per_kategori=int(cfg.get("sampling.maks_per_kategori", 1)))
    if masalah:
        print("Kriteria belum terpenuhi:\n  - " + "\n  - ".join(masalah), file=sys.stderr)
        return 1
    print("Semua kriteria sampel terpenuhi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

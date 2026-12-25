#!/usr/bin/env python3
"""Siapkan bahan validasi pakar (proposal subbab 3.1.7).

Untuk setiap restoran sampel, ambil 20 ulasan acak berstrata proporsional
menurut kelompok rating bintang (1–2, 3, 4–5), minimal dua ulasan per
kelompok, sisa pembulatan ke kelompok terbesar. Ulasan diambil dari data yang
sama dengan yang dianalisis sistem.

Keluaran:
- ``data/reference/sampel_pakar.csv``: restoran, kelompok_rating, review_id, rating, teks
- ``data/reference/urutan_pakar_template.csv``: restoran × pakar × aspek untuk diisi

Contoh::

    python scripts/sampel_pakar.py --seed 42
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.analysis.expert import PAKAR  # noqa: E402
from rra.config import Config  # noqa: E402
from rra.contracts import ASPECTS  # noqa: E402
from rra.io_layer.scope import alokasi_strata  # noqa: E402
from rra.pipeline import Pipeline  # noqa: E402


def kelompok_rating(rating: float | None) -> str | None:
    if rating is None:
        return None
    if rating <= 2:
        return "1-2"
    return "3" if rating < 4 else "4-5"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    reviews = Pipeline(Config.load(root=root)).load_reviews()
    per_restoran: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for review in reviews:
        kelompok = kelompok_rating(review.rating)
        if review.restaurant and kelompok:
            per_restoran[review.restaurant][kelompok].append(review)

    rng = random.Random(args.seed)
    baris: list[dict] = []
    for restoran in sorted(per_restoran):
        grup = per_restoran[restoran]
        jatah = alokasi_strata({k: len(grup.get(k, [])) for k in ("1-2", "3", "4-5")}, args.n)
        for kelompok, k in jatah.items():
            for review in rng.sample(sorted(grup.get(kelompok, []), key=lambda r: r.review_id), k):
                baris.append({"restoran": restoran, "kelompok_rating": kelompok,
                              "review_id": review.review_id, "rating": review.rating,
                              "teks": review.text})
        print(f"{restoran}: {jatah}")

    ref = root / "data" / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    with (ref / "sampel_pakar.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["restoran", "kelompok_rating", "review_id",
                                                    "rating", "teks"])
        writer.writeheader()
        writer.writerows(baris)
    with (ref / "urutan_pakar_template.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["restoran", "pakar", "aspek", "peringkat_pakar"])
        for restoran in sorted(per_restoran):
            for pakar in PAKAR:
                for aspek in ASPECTS:
                    writer.writerow([restoran, pakar, aspek, ""])
    print(f"Ditulis: {ref / 'sampel_pakar.csv'} ({len(baris)} ulasan) dan urutan_pakar_template.csv")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

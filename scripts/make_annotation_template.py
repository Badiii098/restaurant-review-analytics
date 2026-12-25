#!/usr/bin/env python3
"""Siapkan berkas kerja anotasi sesuai proposal subbab 3.1.4.

* ``anotator_1.csv``: 500 ulasan acak berstrata proporsional menurut restoran
  (benih tetap) untuk dilabeli peneliti. Kolom ``pilot`` = 1 menandai 100
  ulasan pertama untuk pilot sebaran kelas (``scripts/pilot_sebaran.py``).
* ``anotator_2.csv``: 100 ulasan (20%) yang diambil acak berstrata dari 500
  ulasan tersebut untuk dilabeli terpisah oleh anotator kedua; kesepakatannya
  diukur dengan κ Cohen empat kategori (``scripts/compute_kappa.py``).

Berkas yang sudah ada tidak ditimpa. Contoh::

    python scripts/make_annotation_template.py

"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from rra.config import Config  # noqa: E402

COLUMNS = ["review_id", "text", "aspect", "sentiment"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=500, help="Ulasan berlabel peneliti (500).")
    parser.add_argument("--n-pilot", type=int, default=100, help="Ulasan pilot sebaran kelas (100).")
    parser.add_argument("--n-kedua", type=int, default=100,
                        help="Ulasan yang dilabeli ulang anotator kedua (100 = 20%%).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = Config.load(root=root)
    reviews_path = cfg.path("paths.reviews_file")
    if not reviews_path.exists():
        print(f"Data ulasan belum ada: {reviews_path}", file=sys.stderr)
        return 1

    frame = pd.read_csv(reviews_path)
    total = len(frame)
    needed = min(total, args.n)
    # Acak berstrata proporsional per restoran, dibatasi pada restoran sampel bila sudah ditetapkan.
    from rra.io_layer.scope import ambil_berstrata, load_sample  # noqa: PLC0415

    sampel = load_sample(root / "config" / "restaurants.csv") if (root / "config" / "restaurants.csv").exists() else []
    if sampel and "restaurant" in frame:
        nama = {r["nama"] for r in sampel}
        frame = frame[frame["restaurant"].isin(nama)]
        needed = min(needed, len(frame))
    if "restaurant" in frame:
        sampled = ambil_berstrata(frame, needed, "restaurant", seed=args.seed)
    else:
        sampled = frame.sample(n=needed, random_state=args.seed).reset_index(drop=True)

    out_dir = cfg.path("paths.reference")
    out_dir.mkdir(parents=True, exist_ok=True)
    pertama, kedua = out_dir / "anotator_1.csv", out_dir / "anotator_2.csv"
    for path in (pertama, kedua):
        if path.exists():
            print(f"{path} sudah ada dan tidak ditimpa. Pindahkan dulu bila memang ingin "
                  "membuat ulang.", file=sys.stderr)
            return 1

    strata = "restaurant" if "restaurant" in sampled else None
    def berstrata(frame: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
        if strata:
            return ambil_berstrata(frame, n, strata, seed=seed)
        return frame.sample(n=min(n, len(frame)), random_state=seed).reset_index(drop=True)

    pilot = berstrata(sampled, args.n_pilot, args.seed + 1)
    sisa = sampled[~sampled["review_id"].isin(pilot["review_id"])]
    urut = pd.concat([pilot.assign(pilot=1), sisa.assign(pilot=0)], ignore_index=True)
    ulang = berstrata(sampled, args.n_kedua, args.seed + 2)

    def templat(frame: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({
            "review_id": frame["review_id"].astype(str).values,
            "restaurant": frame["restaurant"].astype(str).values if strata else "",
            "text": frame["text"].astype(str).values, "aspect": "", "sentiment": ""})

    satu = templat(urut)
    satu.insert(2, "pilot", urut["pilot"].values)
    satu.to_csv(pertama, index=False)
    templat(ulang).to_csv(kedua, index=False)

    print(f"Ulasan tersedia      : {total}")
    print(f"anotator_1 (peneliti): {len(satu)} ulasan → {pertama} (pilot = {int(urut['pilot'].sum())})")
    print(f"anotator_2           : {len(ulang)} ulasan dari 500 di atas → {kedua}")
    print()
    print("Petunjuk pengisian (docs/ANOTASI.md):")
    print("  aspect    : makanan | pelayanan | harga | suasana | fasilitas")
    print("  sentiment : positif | negatif | netral")
    print("  Satu baris per aspek; salin baris bila ulasan membahas lebih dari satu aspek.")
    print("  Ulasan tanpa aspek dibiarkan kosong (dihitung 'tidak dibahas').")
    print()
    print("Urutan kerja:")
    print("  1. labeli 100 ulasan pilot = 1, lalu: python scripts/pilot_sebaran.py")
    print("  2. labeli sisa ulasan; anotator kedua melabeli anotator_2.csv secara terpisah")
    print("  3. python scripts/compute_kappa.py "
          f"--first {pertama} --second {kedua} --out reports/kappa.json")
    print("  4. python scripts/merge_labels.py")
    return 0

if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

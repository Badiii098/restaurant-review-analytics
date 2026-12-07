#!/usr/bin/env python3
"""Siapkan berkas kerja anotasi untuk dua pemberi label.

Menghasilkan dua berkas terpisah yang memuat **sebagian** ulasan yang sama
(bagian tumpang tindih) dan sisanya berbeda. Bagian tumpang tindih inilah
yang dipakai menghitung kesepakatan antar-pemberi label (Cohen's κ).

Contoh::

    python scripts/make_annotation_template.py --overlap 150

Mode pilot (iterasi prototipe 1) menyiapkan satu berkas untuk satu anotator,
acak berstrata per restoran, benih 42::

    python scripts/make_annotation_template.py --pilot 120
    # isi data/reference/pilot/anotasi_pilot.csv, lalu:
    python scripts/merge_labels.py --pilot
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from rra.config import Config  # noqa: E402

COLUMNS = ["review_id", "text", "aspect", "sentiment"]


def tulis_pilot(frame: pd.DataFrame, n: int, seed: int, folder: Path) -> int:
    """Satu berkas kerja pilot: ``n`` ulasan acak berstrata per restoran."""
    from rra.io_layer.scope import ambil_berstrata  # noqa: PLC0415

    if "restaurant" in frame:
        pilih = ambil_berstrata(frame, n, "restaurant", seed=seed)
    else:
        pilih = frame.sample(n=min(n, len(frame)), random_state=seed).reset_index(drop=True)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "anotasi_pilot.csv"
    if path.exists():
        print(f"Berkas pilot sudah ada dan tidak ditimpa: {path}", file=sys.stderr)
        return 1
    pd.DataFrame({
        "review_id": pilih["review_id"].astype(str).values,
        "restaurant": pilih["restaurant"].astype(str).values if "restaurant" in pilih else "",
        "text": pilih["text"].astype(str).values, "aspect": "", "sentiment": "",
    }).to_csv(path, index=False)
    print(f"Ulasan pilot  : {len(pilih)} → {path}")
    if "restaurant" in pilih:
        for nama, jumlah in pilih["restaurant"].value_counts().sort_index().items():
            print(f"  {nama}: {jumlah}")
    print("\nIsi aspect (makanan|pelayanan|harga|suasana|fasilitas) dan sentiment "
          "(positif|negatif|netral);\nsatu baris per aspek, salin baris bila ulasan "
          "membahas lebih dari satu aspek.\nSetelah selesai: python scripts/merge_labels.py --pilot")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlap", type=int, default=500,
                        help="Jumlah ulasan yang dilabeli oleh KEDUA pemberi label.")
    parser.add_argument("--each", type=int, default=500,
                        help="Jumlah ulasan per pemberi label (termasuk overlap).")
    parser.add_argument("--pilot", type=int, default=None, metavar="N",
                        help="Mode pilot: N ulasan untuk satu anotator (iterasi 1).")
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
    needed = min(total, min(args.each * 2 - args.overlap, total))
    rng = random.Random(args.seed)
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

    if args.pilot is not None:
        return tulis_pilot(frame, args.pilot, args.seed, cfg.path("paths.reference") / "pilot")

    overlap_count = min(args.overlap, needed)
    overlap = sampled.iloc[:overlap_count]
    remaining = sampled.iloc[overlap_count:]

    target_each = max(0, args.each - overlap_count)
    first_extra = remaining.iloc[:target_each]
    second_extra = remaining.iloc[target_each:target_each * 2]

    out_dir = cfg.path("paths.reference")
    out_dir.mkdir(parents=True, exist_ok=True)

    written = {}
    for name, part in (("anotator_1", pd.concat([overlap, first_extra])),
                       ("anotator_2", pd.concat([overlap, second_extra]))):
        blank = pd.DataFrame({
            "review_id": part["review_id"].astype(str).values,
            "text": part["text"].astype(str).values,
            "aspect": "",
            "sentiment": "",
        })
        path = out_dir / f"{name}.csv"
        blank.to_csv(path, index=False)
        written[name] = (path, len(blank))

    print(f"Ulasan tersedia     : {total}")
    print(f"Ulasan tumpang tindih: {overlap_count} (dipakai menghitung Cohen's κ)")
    for name, (path, count) in written.items():
        print(f"{name:12s}: {count} baris → {path}")
    print()
    print("Petunjuk pengisian:")
    print("  aspect    : makanan | pelayanan | harga | suasana | fasilitas")
    print("  sentiment : positif | negatif | netral")
    print("  Satu ulasan boleh memakai beberapa baris (satu baris per aspek).")
    print("  Baris dengan aspect kosong akan diabaikan saat penggabungan.")
    print()
    print("Setelah selesai:")
    print("  python scripts/compute_kappa.py "
          f"--first {out_dir / 'anotator_1.csv'} --second {out_dir / 'anotator_2.csv'}")
    print("  python scripts/merge_labels.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

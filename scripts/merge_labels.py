#!/usr/bin/env python3
"""Gabungkan berkas anotasi menjadi data berlabel (proposal subbab 3.1.4).

Aturan penggabungan:

* Label final adalah label peneliti pada ``anotator_1.csv`` (500 ulasan) dan,
  bila ada, ``tambahan_purposive.csv`` (paling banyak 100 ulasan tambahan
  purposive hasil pilot sebaran kelas). Baris dengan ``aspect`` kosong berarti
  aspek tidak dibahas.
* ``anotator_2.csv`` (100 ulasan) hanya dipakai untuk κ Cohen dan untuk
  mencatat pertentangan. Setiap pasangan (ulasan, aspek) yang kategorinya
  berbeda (tidak dibahas, positif, netral, negatif) ditulis ke
  ``pertentangan.csv`` untuk dibahas bersama; label yang disepakati, atau
  ditetapkan peneliti dengan alasan yang dicatat, diperbarui pada
  ``anotator_1.csv`` sebelum skrip ini dijalankan ulang.

Contoh::

    python scripts/merge_labels.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from rra.config import Config  # noqa: E402
from rra.contracts import ASPECTS, SENTIMENTS  # noqa: E402


def read_annotations(path: Path, annotator: str) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str).fillna("")
    for column in ("review_id", "text", "aspect", "sentiment"):
        if column not in frame.columns:
            raise ValueError(f"Kolom '{column}' tidak ada pada {path}")
    frame = frame[frame["aspect"].str.strip().ne("")]
    frame["aspect"] = frame["aspect"].str.strip().str.lower()
    frame["sentiment"] = frame["sentiment"].str.strip().str.lower()
    unknown = frame[~frame["aspect"].isin(ASPECTS)]
    if not unknown.empty:
        raise ValueError(
            f"Aspek tidak dikenal pada {path}: {sorted(set(unknown['aspect']))}. "
            f"Pilihan: {list(ASPECTS)}"
        )
    bad = frame[~frame["sentiment"].isin(SENTIMENTS)]
    if not bad.empty:
        raise ValueError(
            f"Sentimen tidak dikenal pada {path}: {sorted(set(bad['sentiment']))}. "
            f"Pilihan: {list(SENTIMENTS)}"
        )
    frame["annotator"] = annotator
    return frame


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = Config.load(root=root)
    reference = cfg.path("paths.reference")

    pertama = reference / "anotator_1.csv"
    if not pertama.exists():
        print(f"Tidak ada {pertama}. Jalankan scripts/make_annotation_template.py lebih dahulu.",
              file=sys.stderr)
        return 1
    sumber = [pertama] + [p for p in (reference / "tambahan_purposive.csv",) if p.exists()]
    combined = pd.concat([read_annotations(p, p.stem) for p in sumber], ignore_index=True)

    # Pertentangan dengan anotator kedua dicatat, tidak dibuang diam-diam.
    kedua = reference / "anotator_2.csv"
    if kedua.exists():
        from rra.analysis.agreement import TIDAK_DIBAHAS, kategori_anotator

        ulasan_1, kat_1 = kategori_anotator(pertama)
        ulasan_2, kat_2 = kategori_anotator(kedua)
        beda = [{"review_id": rid, "aspect": aspek,
                 "anotator_1": kat_1.get((rid, aspek), TIDAK_DIBAHAS),
                 "anotator_2": kat_2.get((rid, aspek), TIDAK_DIBAHAS)}
                for rid in sorted(ulasan_1 & ulasan_2) for aspek in ASPECTS
                if kat_1.get((rid, aspek), TIDAK_DIBAHAS) != kat_2.get((rid, aspek), TIDAK_DIBAHAS)]
        if beda:
            path = reference / "pertentangan.csv"
            pd.DataFrame(beda).to_csv(path, index=False)
            print(f"Pertentangan dicatat: {len(beda)} pasangan (ulasan, aspek) → {path}")

    tanda = combined.assign(tambahan_purposive=combined["annotator"].eq("tambahan_purposive"))
    merged = (
        tanda.drop_duplicates(subset=["review_id", "aspect"], keep="first")
        [["review_id", "text", "aspect", "sentiment", "tambahan_purposive"]]
        .reset_index(drop=True)
    )

    target = reference / "labels.csv"
    merged.to_csv(target, index=False)
    print(f"Data berlabel  : {target}")
    print(f"Baris label    : {len(merged)} (dari {combined['review_id'].nunique()} ulasan)")
    print(f"Aspek          : {sorted(set(merged['aspect']))}")
    print(f"Sentimen       : {sorted(set(merged['sentiment']))}")
    print()
    print("Langkah berikutnya: python -m rra.cli run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

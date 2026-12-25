#!/usr/bin/env python3
"""Gabungkan berkas anotasi menjadi data berlabel (proposal subbab 3.1.4).

Aturan penggabungan:

* Label final adalah label peneliti pada ``anotator_1.csv`` (500 ulasan) dan,
  bila ada, ``tambahan_purposive.csv`` (paling banyak 100 ulasan tambahan
  purposive hasil pilot sebaran kelas).
* Baris dengan ``aspect`` kosong berarti ulasan tidak membahas aspek mana pun,
  tetapi hanya bila seluruh anotasi sudah selesai. Karena itu ulasan kosong baru
  disimpan sebagai ulasan tanpa aspek dengan opsi ``--lengkap``; tanpa opsi itu
  ulasan kosong dianggap belum dilabeli dan tidak disertakan.
* ``anotator_2.csv`` (100 ulasan) hanya dipakai untuk κ Cohen dan untuk
  mencatat pertentangan. Setiap pasangan (ulasan, aspek) yang kategorinya
  berbeda (tidak dibahas, positif, netral, negatif) ditulis ke
  ``pertentangan.csv`` untuk dibahas bersama. Hasil diskusi diisi pada kolom
  ``label_final`` dan ``alasan`` di berkas itu, **bukan** dengan mengubah
  ``anotator_1.csv`` atau ``anotator_2.csv``, sehingga κ tetap dapat dihitung ulang
  dari label awal. ``label_final`` dipakai pada data berlabel.

Contoh::

    python scripts/merge_labels.py             # selagi anotasi berjalan
    python scripts/merge_labels.py --lengkap   # setelah seluruh ulasan dilabeli
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from rra.analysis.agreement import susun_pertentangan, terapkan_keputusan  # noqa: E402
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


def tanpa_aspek(path: Path) -> pd.DataFrame:
    """Ulasan pada berkas anotasi yang seluruh barisnya tidak memuat aspek."""
    frame = pd.read_csv(path, dtype=str).fillna("")
    beraspek = set(frame.loc[frame["aspect"].str.strip().ne(""), "review_id"])
    kosong = frame[~frame["review_id"].isin(beraspek)].drop_duplicates("review_id")
    return kosong[["review_id", "text"]].assign(aspect="", sentiment="", annotator=path.stem)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--lengkap", action="store_true",
                        help="Seluruh ulasan sudah dilabeli; ulasan kosong disimpan sebagai tanpa aspek.")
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
    kosong = pd.concat([tanpa_aspek(p) for p in sumber], ignore_index=True)
    kosong = kosong[~kosong["review_id"].isin(set(combined["review_id"]))]
    if args.lengkap:
        combined = pd.concat([combined, kosong], ignore_index=True)
        print(f"Ulasan tanpa aspek: {len(kosong)} (disimpan)")
    elif len(kosong):
        print(f"{len(kosong)} ulasan tanpa isian aspek tidak disertakan. Bila seluruh anotasi "
              "sudah selesai, jalankan lagi dengan --lengkap.")

    # Label awal kedua anotator tidak pernah diubah agar κ tetap mengukur kesepakatan
    # sebelum diskusi. Keputusan diskusi dan alasannya dicatat di pertentangan.csv.
    kedua = reference / "anotator_2.csv"
    if kedua.exists():
        path = reference / "pertentangan.csv"
        lama = pd.read_csv(path, dtype=str).fillna("") if path.exists() else None
        beda = susun_pertentangan(pertama, kedua, lama)
        if len(beda):
            beda.to_csv(path, index=False)
            belum = beda[beda["label_final"].eq("") | beda["alasan"].eq("")]
            print(f"Pertentangan: {len(beda)} pasangan (ulasan, aspek), {len(belum)} belum "
                  f"diputuskan → {path}")
            if args.lengkap and len(belum):
                print("Isi kolom label_final dan alasan pada semua baris pertentangan.csv, "
                      "lalu jalankan lagi dengan --lengkap.", file=sys.stderr)
                return 1
            combined = terapkan_keputusan(combined, beda, lengkap=args.lengkap)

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
    print(f"Aspek          : {sorted(set(merged['aspect']) - {''})}")
    print(f"Sentimen       : {sorted(set(merged['sentiment']) - {''})}")
    print()
    print("Langkah berikutnya: python -m rra.cli run")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

#!/usr/bin/env python3
"""Pilot sebaran kelas pada 100 ulasan pertama yang dilabeli peneliti (proposal 3.1.4).

Membaca baris ``pilot = 1`` pada ``data/reference/anotator_1.csv`` yang sudah
dilabeli, menghitung contoh setiap kelas sentimen per aspek, memproyeksikannya
ke 500 ulasan, dan menandai kelas yang diproyeksikan kurang dari 20 contoh.
Bila ada, ``--tulis-tambahan`` menyiapkan paling banyak 100 ulasan tambahan
purposive (bintang 1-3, memuat kata penanda aspek yang kurang) pada
``data/reference/tambahan_purposive.csv`` untuk dilabeli dengan prosedur sama.

    python scripts/pilot_sebaran.py
    python scripts/pilot_sebaran.py --tulis-tambahan
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from rra.analysis.pilot import N_PILOT, pilih_tambahan, ringkas_pilot  # noqa: E402
from rra.config import Config  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--tulis-tambahan", action="store_true",
                        help="Siapkan berkas ulasan tambahan purposive bila ada kelas yang kurang.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = Config.load(root=root)
    referensi = cfg.path("paths.reference")
    berkas = referensi / "anotator_1.csv"
    if not berkas.exists():
        print(f"Berkas anotasi belum ada: {berkas}. Jalankan scripts/make_annotation_template.py.",
              file=sys.stderr)
        return 1
    label = pd.read_csv(berkas, dtype=str).fillna("")
    if "pilot" not in label.columns:
        print("Kolom 'pilot' tidak ada pada anotator_1.csv.", file=sys.stderr)
        return 1
    pilot = label[label["pilot"].str.strip() == "1"]
    n_pilot = pilot["review_id"].nunique()
    berlabel = pilot[pilot["aspect"].str.strip() != ""]["review_id"].nunique()
    if n_pilot != N_PILOT:
        print(f"Peringatan: ulasan pilot berjumlah {n_pilot}, bukan {N_PILOT}.", file=sys.stderr)
    if berlabel == 0:
        print("Ulasan pilot belum dilabeli.", file=sys.stderr)
        return 1

    hasil = {**ringkas_pilot(pilot, n_pilot), "n_pilot_berlabel": berlabel}
    print(f"Pilot: {n_pilot} ulasan ({berlabel} memuat label aspek), proyeksi ke {hasil['n_total']}")
    print(f"{'aspek':10s} " + " ".join(f"{s:>14s}" for s in hasil["proyeksi"]["makanan"]))
    for aspek, kelas in hasil["proyeksi"].items():
        sel = []
        for sentimen, nilai in kelas.items():
            tanda = "*" if nilai < hasil["ambang"] else " "
            sel.append(f"{hasil['sebaran'][aspek][sentimen]:4d} → {nilai:6.1f}{tanda}")
        print(f"{aspek:10s} " + " ".join(f"{x:>14s}" for x in sel))
    print(f"* = proyeksi < {hasil['ambang']} contoh")

    laporan = cfg.path("paths.reports")
    laporan.mkdir(parents=True, exist_ok=True)
    (laporan / "pilot_sebaran.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False),
                                                encoding="utf-8")
    print(f"Ditulis: {laporan / 'pilot_sebaran.json'}")

    if hasil["perlu_tambahan"] and args.tulis_tambahan:
        keluaran = referensi / "tambahan_purposive.csv"
        if keluaran.exists():
            print(f"{keluaran} sudah ada dan tidak ditimpa.", file=sys.stderr)
            return 1
        ulasan = pd.read_csv(cfg.path("paths.reviews_file"), dtype={"review_id": str})
        aspek_kurang = sorted({k["aspek"] for k in hasil["kelas_kurang"]})
        tambahan = pilih_tambahan(ulasan, aspek_kurang, label["review_id"], seed=args.seed)
        tambahan.assign(tambahan_purposive=1, aspect="", sentiment="").to_csv(keluaran, index=False)
        print(f"Ditulis: {keluaran} ({len(tambahan)} ulasan tambahan purposive, "
              f"aspek sasaran: {', '.join(aspek_kurang)})")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

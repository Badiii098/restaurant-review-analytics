#!/usr/bin/env python3
"""Ubah hasil scraping menjadi berkas ulasan kontrak dan cetak rekap Tabel 3.1.

Membaca  : data/raw/maps/<kode>_hasil.jsonl, config/restaurants.csv, config/default.yaml
Menulis  : data/processed/scraping/ulasan_bertanda.csv  semua baris + tanda (bahan audit)
           reports/rekap_restoran.csv                    satu baris per kandidat aktif
           reports/tabel_3_1.md                          Tabel 3.1 (restoran sampel)
           data/raw/reviews.csv                          kontrak RawReview, 8 restoran sampel
           data/reference/dataset_meta.json              data_contoh = false

Ulasan ditandai, bukan dihapus: tanpa teks, simbol saja, duplikat, di luar
rentang tahun, terjemahan otomatis. Per restoran dipakai ulasan sah terbaru
sebanyak min(tersedia, 625). Nama penulis tidak ditulis ke berkas mana pun.

Urutan pemakaian::

    python scripts/scraping/siapkan_ulasan.py          # rekap semua kandidat
    python scripts/pilih_restoran.py                   # periksa 8 sampel (kolom sampel diisi manual)
    python scripts/scraping/siapkan_ulasan.py          # tulis reviews.csv + Tabel 3.1
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from rra.config import Config  # noqa: E402
from rra.io_layer.akuisisi import (  # noqa: E402
    TANDA,
    baca_jsonl,
    baca_meta,
    batasi,
    ke_kontrak,
    perlu_diulang,
    rekap,
    tabel_markdown,
    tandai,
)
from rra.io_layer.scope import load_active_restaurants, load_sample  # noqa: E402


def _tulis_csv(path: Path, baris: list[dict], kolom: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        penulis = csv.DictWriter(handle, fieldnames=kolom, extrasaction="ignore")
        penulis.writeheader()
        penulis.writerows(baris)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--maps", default=None, help="Folder JSONL (bawaan: data/raw/maps).")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = Config.load(root=root)
    rentang = tuple(int(t) for t in cfg.get("sampling.rentang_tahun", [2021, 2026]))
    batas = int(cfg.get("sampling.batas_target", 625))
    maps = Path(args.maps) if args.maps else root / "data" / "raw" / "maps"
    daftar = root / "config" / "restaurants.csv"

    mentah = baca_jsonl(maps)
    if not mentah:
        print(f"Tidak ada *_hasil.jsonl di {maps}. Jalankan scripts/scraping/scrape_maps.py dulu.",
              file=sys.stderr)
        return 1
    bertanda = tandai(mentah, rentang)
    kandidat = load_active_restaurants(daftar)
    sampel = [r["kode"] for r in load_sample(daftar)]
    dipakai = batasi(bertanda, batas, restoran=sampel) if sampel else []

    _tulis_csv(root / "data" / "processed" / "scraping" / "ulasan_bertanda.csv", bertanda,
               ["review_id", "kode", "rating", "date", "text", *TANDA, "sah", "tanggal_di_batas"])
    meta = baca_meta(maps)
    ringkas = rekap(kandidat, bertanda, dipakai, batas, sampel, meta)
    _tulis_csv(root / "reports" / "rekap_restoran.csv", ringkas, list(ringkas[0]) if ringkas else ["kode"])

    print(f"Ulasan mentah {len(mentah)} · sah {sum(r['sah'] for r in bertanda)} · rentang "
          f"{rentang[0]}–{rentang[1]} · batas {batas}")
    print(f"{'kode':5} {'restoran':34} {'mentah':>6} {'tnp teks':>8} {'duplikat':>8} "
          f"{'luar':>5} {'tersedia':>9} {'target':>6} {'berhenti':22} sampel")
    for r in ringkas:
        tersedia = ("≥" if r["tersedia_batas_bawah"] else "") + str(r["tersedia"])
        print(f"{r['kode']:5} {r['nama'][:34]:34} {r['mentah']:6} {r['tanpa_teks']:8} "
              f"{r['duplikat']:8} {r['luar_rentang']:5} {tersedia:>9} {r['target']:6} "
              f"{r['berhenti'] or '-':22} {'ya' if r['sampel'] else ''}")
    if any(r["tersedia_batas_bawah"] for r in ringkas):
        print("≥ = batas bawah (batas pengaman, macet, total Google tak terbaca, atau urutan gagal); "
              "ulasan dalam rentang mungkin lebih banyak.")
    ulang = perlu_diulang(kandidat, {r["kode"] for r in mentah}, meta)
    if ulang:
        print(f"Perlu diulang sebelum tahap 2 ({len(ulang)}): "
              + ", ".join(f"{k} ({a})" for k, a in ulang))

    if not sampel:
        print("\nSampel belum ditetapkan, jadi reviews.csv belum ditulis. Isi kolom sampel di\n"
              "config/restaurants.csv, periksa dengan python scripts/pilih_restoran.py, lalu ulangi skrip ini.", file=sys.stderr)
        return 2

    tabel = tabel_markdown([r for r in ringkas if r["sampel"]], rentang, batas)
    (root / "reports" / "tabel_3_1.md").write_text(tabel, encoding="utf-8")
    keluaran = cfg.path("paths.reviews_file")
    nama = {r["kode"]: r.get("nama") or r["kode"] for r in kandidat}
    _tulis_csv(keluaran, ke_kontrak(dipakai, nama), ["review_id", "text", "rating", "date", "restaurant"])
    meta = root / "data" / "reference" / "dataset_meta.json"
    meta.parent.mkdir(parents=True, exist_ok=True)
    meta.write_text(json.dumps({
        "data_contoh": False, "sumber": "google_maps", "n_ulasan": len(dipakai),
        "restoran": sampel, "rentang_tahun": list(rentang), "batas_target": batas,
        "dibuat": datetime.now(UTC).isoformat(timespec="seconds"),
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n" + tabel)
    print(f"Ditulis: {keluaran} ({len(dipakai)} ulasan, {len(sampel)} restoran)")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

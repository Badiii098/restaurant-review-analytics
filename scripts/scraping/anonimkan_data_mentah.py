#!/usr/bin/env python3
"""Anonimkan data hasil scraping lama agar sesuai proposal subbab 3.1.3.

Proposal: pengambil data hanya membaca teks ulasan, rating bintang, dan penanda
tanggal; nama penulis tidak disimpan sama sekali, dan setiap ulasan diberi kode
acak. Data yang diambil sebelum aturan itu diterapkan pada scraper masih memuat
nama penulis, ID ulasan Google, balasan pemilik, jumlah suka, dan penanda Local
Guide. Skrip ini:

1. membuang kolom tersebut dari setiap ``data/raw/maps/**/*_hasil.jsonl``;
2. mengganti setiap ID ulasan Google dengan kode acak, **konsisten** di seluruh
   berkas yang diproses dalam satu kali jalan (ID yang sama → kode yang sama),
   termasuk ``data/raw/reviews.csv``, ``data/processed/scraping/*.csv``, dan
   berkas kerja di ``data/reference`` (anotator, sampel pakar);
3. mengosongkan teks yang ternyata balasan pemilik restoran: pelanggannya hanya memberi
   bintang, dan balasan itu menyebut namanya;
4. tidak menyimpan pasangan ID Google ↔ kode acak di mana pun.

Kode yang sudah acak (awalan ``u`` + 16 heksadesimal) dibiarkan, sehingga skrip
aman dijalankan ulang. Cadangkan data lebih dulu; skrip menimpa berkas di tempat.

    python scripts/scraping/anonimkan_data_mentah.py
"""

from __future__ import annotations

import csv
import json
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from rra.io_layer.bahasa import balasan_pemilik  # noqa: E402

KOLOM_DIBUANG = ("penulis", "local_guide", "respons_pemilik", "suka_teks")
_KODE_ACAK = re.compile(r"^u[0-9a-f]{16}$")


class Pemeta:
    """Pemetaan ID lama → kode acak, hanya hidup di memori selama skrip berjalan."""

    def __init__(self) -> None:
        self._peta: dict[str, str] = {}
        self._terpakai: set[str] = set()

    def kode(self, lama: str | None) -> str:
        lama = (lama or "").strip()
        if _KODE_ACAK.match(lama):
            return lama
        if lama and lama in self._peta:
            return self._peta[lama]
        while True:
            baru = "u" + secrets.token_hex(8)
            if baru not in self._terpakai:
                break
        self._terpakai.add(baru)
        if lama:
            self._peta[lama] = baru
        return baru


def anonimkan_jsonl(berkas: Path, pemeta: Pemeta) -> int:
    baris = [json.loads(isi) for isi in berkas.read_text(encoding="utf-8").splitlines() if isi.strip()]
    for b in baris:
        for kolom in KOLOM_DIBUANG:
            b.pop(kolom, None)
        b["review_id"] = pemeta.kode(b.get("review_id"))
        if balasan_pemilik(b.get("teks")):
            b["teks"] = b["teks_normal"] = ""
    berkas.write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in baris),
                      encoding="utf-8")
    return len(baris)


def anonimkan_csv(berkas: Path, pemeta: Pemeta) -> int:
    with berkas.open(encoding="utf-8", newline="") as handle:
        pembaca = csv.DictReader(handle)
        kolom = [k for k in (pembaca.fieldnames or []) if k not in KOLOM_DIBUANG]
        baris = list(pembaca)
    if "review_id" not in kolom:
        return 0
    for b in baris:
        b["review_id"] = pemeta.kode(b.get("review_id"))
        for kolom_teks in ("text", "teks"):
            if balasan_pemilik(b.get(kolom_teks)):
                b[kolom_teks] = ""
    with berkas.open("w", encoding="utf-8", newline="") as handle:
        penulis_csv = csv.DictWriter(handle, fieldnames=kolom, extrasaction="ignore")
        penulis_csv.writeheader()
        penulis_csv.writerows(baris)
    return len(baris)


def main() -> int:
    pemeta = Pemeta()
    jsonl = sorted((ROOT / "data" / "raw" / "maps").rglob("*_hasil.jsonl"))
    csvs = [p for p in [ROOT / "data" / "raw" / "reviews.csv",
                        *sorted((ROOT / "data" / "processed" / "scraping").glob("*.csv")),
                        *sorted((ROOT / "data" / "raw" / "maps").rglob("*.csv")),
                        *sorted((ROOT / "data" / "reference").glob("anotator_*.csv")),
                        ROOT / "data" / "reference" / "sampel_pakar.csv"] if p.exists()]
    if not jsonl:
        print("Tidak ada data/raw/maps/**/*_hasil.jsonl.", file=sys.stderr)
        return 1
    for berkas in jsonl:
        print(f"{anonimkan_jsonl(berkas, pemeta):6d}  {berkas.relative_to(ROOT)}")
    for berkas in csvs:
        print(f"{anonimkan_csv(berkas, pemeta):6d}  {berkas.relative_to(ROOT)}")
    print("Selesai. Pasangan ID lama ↔ kode acak tidak disimpan.")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

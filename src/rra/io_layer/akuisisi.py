"""Jembatan hasil scraping Google Maps ke kontrak ulasan mentah (Lapis 1).

Masukan: ``data/raw/maps/<kode>_hasil.jsonl`` dari ``scripts/scraping/scrape_maps.py``.
Keluaran: baris berbentuk :class:`rra.contracts.RawReview`
(``review_id, text, rating, date, restaurant``).

Aturan mengikuti BAB III:

* ulasan **ditandai, bukan dihapus** — tanpa teks, berisi simbol saja,
  duplikat, di luar rentang tahun, atau terjemahan otomatis Google — agar
  jumlah sebelum dan sesudah penyaringan dapat dilaporkan;
* ulasan pendek **tidak** dibuang: "enak banget" tetap ulasan yang sah;
* ``Tersediaᵢ`` = jumlah ulasan sah dalam rentang tahun;
  ``Targetᵢ = min(Tersediaᵢ, 625)`` (persamaan 3.1) dan yang dipakai adalah
  ulasan sah **terbaru** (selaras dengan pengambilan berurut "Terbaru");
* nama penulis hanya dipakai di dalam kunci duplikat dan tidak pernah ditulis keluar.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

#: Urutan tanda; ulasan sah bila tidak memiliki satu pun.
TANDA = ("tanpa_teks", "hanya_simbol", "duplikat", "luar_rentang", "terjemahan_google")

_PENANDA_TERJEMAHAN = re.compile(r"\((diterjemahkan oleh google|translated by google)\)", re.IGNORECASE)
_HANYA_SIMBOL = re.compile(r"[\W\d_]+")
_BUKAN_KATA = re.compile(r"[^a-z0-9\s]")
_SPASI = re.compile(r"\s+")


def normalisasi(teks: str) -> str:
    """Bentuk teks untuk pencocokan duplikat saja; teks asli tidak diubah."""
    t = unicodedata.normalize("NFKC", teks or "").lower()
    return _SPASI.sub(" ", _BUKAN_KATA.sub(" ", t)).strip()


def baca_jsonl(maps_dir: Path) -> list[dict[str, Any]]:
    """Baca seluruh ``*_hasil.jsonl`` (urut nama berkas, lalu urut baris)."""
    folder = Path(maps_dir)
    if not folder.is_dir():
        return []
    baris: list[dict[str, Any]] = []
    for berkas in sorted(folder.glob("*_hasil.jsonl")):
        kode_berkas = berkas.name.removesuffix("_hasil.jsonl")
        with berkas.open(encoding="utf-8") as handle:
            for nomor, isi in enumerate(handle, start=1):
                if not isi.strip():
                    continue
                r = json.loads(isi)
                rating = r.get("rating")
                baris.append({
                    "review_id": str(r.get("review_id") or f"{kode_berkas}-{nomor}"),
                    "kode": str(r.get("kode_restoran") or kode_berkas),
                    "rating": float(rating) if isinstance(rating, (int, float)) else None,
                    "text": (r.get("teks") or "").strip(),
                    "date": r.get("tanggal") or None,
                    "_penulis": r.get("penulis") or "",
                })
    return baris


def tandai(baris: Sequence[Mapping[str, Any]], rentang: tuple[int, int]) -> list[dict[str, Any]]:
    """Salin setiap baris dan tambahkan kolom boolean untuk setiap :data:`TANDA` serta ``sah``.

    Duplikat: ``review_id`` yang sudah muncul, atau kombinasi
    (restoran, penulis, teks ternormalisasi) yang sudah muncul. Kemunculan
    pertama tetap sah; kemunculan berikutnya ditandai.
    """
    awal, akhir = rentang
    id_terlihat: set[str] = set()
    kunci_terlihat: set[tuple[str, str, str]] = set()
    hasil: list[dict[str, Any]] = []
    for asal in baris:
        r = dict(asal)
        teks = r.get("text") or ""
        normal = normalisasi(teks)
        r["tanpa_teks"] = not teks.strip()
        r["hanya_simbol"] = bool(teks.strip()) and bool(_HANYA_SIMBOL.fullmatch(teks.strip()))
        kunci = (r.get("kode") or "", r.get("_penulis") or "", normal)
        r["duplikat"] = r["review_id"] in id_terlihat or (bool(normal) and kunci in kunci_terlihat)
        id_terlihat.add(r["review_id"])
        if normal:
            kunci_terlihat.add(kunci)
        tahun = (r.get("date") or "")[:4]
        r["luar_rentang"] = not (tahun.isdigit() and awal <= int(tahun) <= akhir)
        r["terjemahan_google"] = bool(_PENANDA_TERJEMAHAN.search(teks))
        r["sah"] = not any(r[t] for t in TANDA)
        hasil.append(r)
    return hasil


def hitung_tersedia(bertanda: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Jumlah ulasan sah (berteks, unik, dalam rentang) per kode restoran."""
    return dict(Counter(r["kode"] for r in bertanda if r["sah"]))


def batasi(bertanda: Iterable[Mapping[str, Any]], batas: int,
           restoran: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """Ulasan sah terbaru per restoran, paling banyak ``batas`` (seri: ``review_id`` menaik)."""
    pilihan = set(restoran) if restoran is not None else None
    per: dict[str, list[dict[str, Any]]] = {}
    for r in bertanda:
        if r["sah"] and (pilihan is None or r["kode"] in pilihan):
            per.setdefault(r["kode"], []).append(dict(r))
    hasil: list[dict[str, Any]] = []
    for kode in sorted(per):
        urut = sorted(per[kode], key=lambda r: r["review_id"])
        urut.sort(key=lambda r: r["date"] or "", reverse=True)
        hasil.extend(urut[: int(batas)])
    return hasil


def ke_kontrak(baris: Iterable[Mapping[str, Any]],
               nama: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """Ambil kolom kontrak ``RawReview`` saja (tanpa penulis dan tanda).

    ``restaurant`` diisi nama restoran dari ``config/restaurants.csv`` (``nama``:
    kode → nama), sama dengan kolom ``restoran`` pada berkas urutan pakar.
    """
    nama = nama or {}
    return [{"review_id": r["review_id"], "text": r["text"], "rating": r["rating"],
             "date": r["date"], "restaurant": nama.get(r["kode"], r["kode"])} for r in baris]


def rekap(kandidat: Sequence[Mapping[str, str]], bertanda: Sequence[Mapping[str, Any]],
          dipakai: Sequence[Mapping[str, Any]], batas: int,
          sampel: Iterable[str] = ()) -> list[dict[str, Any]]:
    """Satu baris per kandidat: jumlah per tanda, tersedia, target, dan yang dipakai."""
    sampel = set(sampel)
    per_kode: dict[str, list[Mapping[str, Any]]] = {}
    for r in bertanda:
        per_kode.setdefault(r["kode"], []).append(r)
    n_dipakai = Counter(r["kode"] for r in dipakai)
    hasil = []
    for row in kandidat:
        kode = row["kode"]
        data = per_kode.get(kode, [])
        tersedia = sum(1 for r in data if r["sah"])
        hasil.append({
            "kode": kode, "nama": row.get("nama", ""), "kota": row.get("kota", ""),
            "kategori": row.get("kategori", ""), "mentah": len(data),
            **{t: sum(1 for r in data if r[t]) for t in TANDA},
            "tersedia": tersedia, "target": min(tersedia, int(batas)),
            "dipakai": int(n_dipakai.get(kode, 0)), "sampel": kode in sampel,
        })
    return hasil


def tabel_markdown(baris: Sequence[Mapping[str, Any]], rentang: tuple[int, int], batas: int) -> str:
    """Tabel 3.1: restoran sampel beserta ulasan dalam rentang dan target."""
    awal, akhir = rentang
    kepala = (f"| Kode | Restoran | Kota | Kategori | Ulasan {awal}–{akhir} | Target |\n"
              "|---|---|---|---|---|---|\n")
    isi = "".join(f"| {r['kode']} | {r['nama']} | {r['kota']} | {r['kategori']} | "
                  f"{r['tersedia']} | {r['target']} |\n" for r in baris)
    total = (f"| **Total** | {len(baris)} restoran | | | {sum(r['tersedia'] for r in baris)} | "
             f"{sum(r['target'] for r in baris)} |\n")
    return (f"**Tabel 3.1** Sampel purposive restoran dan target ulasan\n\n{kepala}{isi}{total}\n"
            f"*Target = min(tersedia, {batas}); ulasan sah = berteks, bukan simbol saja, unik, "
            f"tahun {awal}–{akhir}, bukan terjemahan otomatis.*\n")

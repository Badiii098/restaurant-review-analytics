"""Cakupan sampel penelitian: kandidat, restoran aktif, dan sampel.

Sebanyak 25 restoran ditelusuri dan dicatat di ``config/restaurants.csv``. Kolom
``aktif`` = 1 berarti tempatnya terverifikasi di Google Maps dan ulasannya sudah
diambil. Delapan restoran sampel (kolom ``sampel`` = 1) ditetapkan secara
*purposive* dengan kriteria tertulis pada proposal subbab 3.1.3 dan blok
``sampling`` di ``config/default.yaml``: aktif, minimal ``min_ulasan`` ulasan di
Google Maps, dan paling banyak ``maks_per_kategori`` (1) restoran per kategori.
Jumlah ulasan tidak dipakai untuk mengurutkan kandidat.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable, Mapping

_TIDAK_AKTIF = {"0", "false", "False", "tidak"}


def load_candidates(path: Path) -> list[dict]:
    """Seluruh restoran kandidat yang ditelusuri, aktif maupun tidak."""
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_active_restaurants(path: Path) -> list[dict]:
    """Baca daftar restoran dan kembalikan yang aktif saja, urut sesuai berkas."""
    return [row for row in load_candidates(path) if (row.get("aktif") or "1").strip() not in _TIDAK_AKTIF]


def shortfall(active: Iterable[Mapping[str, str]], counts: Mapping[str, int]) -> list[dict]:
    """Kekurangan ulasan per restoran terhadap targetnya.

    Kekurangan dilaporkan, bukan dianggap galat: restoran yang ulasannya
    di bawah target tetap dianalisis dan kekurangannya dicatat sebagai batasan.
    """
    hasil = []
    for row in active:
        target = int(row["target_ulasan"])
        terkumpul = int(counts.get(row["kode"], 0))
        hasil.append({"kode": row["kode"], "target": target, "terkumpul": terkumpul,
                      "kurang": max(target - terkumpul, 0)})
    return hasil


def load_sample(path: Path) -> list[dict]:
    """Restoran yang sudah ditetapkan sebagai sampel (kolom ``sampel`` = 1).

    Kosong bila kolom ``sampel`` belum ada, artinya pemilihan belum dijalankan.
    """
    with Path(path).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if (row.get("sampel") or "").strip() == "1"]


def hitung_ulasan_dalam_rentang(maps_dir: Path, rentang: tuple[int, int]) -> dict[str, int]:
    """Jumlah ulasan **sah** per kode restoran dalam ``rentang`` tahun (inklusif).

    Sah = berteks, bukan simbol saja, bukan duplikat, bukan terjemahan otomatis
    (lihat :mod:`rra.io_layer.akuisisi`), sehingga angkanya
    sama dengan kolom "Ulasan 2021–2026" pada Tabel 3.1.
    """
    from rra.io_layer.akuisisi import baca_jsonl, hitung_tersedia, tandai  # noqa: PLC0415

    baris = baca_jsonl(Path(maps_dir))
    if not baris:
        return {}
    kode = {r["kode"] for r in baris}
    jumlah = hitung_tersedia(tandai(baris, rentang))
    return {k: int(jumlah.get(k, 0)) for k in sorted(kode)}


def periksa_sampel(sampel: Iterable[Mapping[str, str]], *, n: int, min_ulasan: int,
                   maks_per_kategori: int) -> list[str]:
    """Pelanggaran kriteria sampel (proposal subbab 3.1.3); kosong bila semua terpenuhi."""
    baris = list(sampel)
    masalah = [] if len(baris) == n else [f"jumlah sampel {len(baris)}, seharusnya {n}"]
    per_kategori: dict[str, list[str]] = {}
    for row in baris:
        kode = row["kode"]
        per_kategori.setdefault(row.get("kategori", ""), []).append(kode)
        if (row.get("aktif") or "1").strip() in _TIDAK_AKTIF:
            masalah.append(f"{kode}: tidak aktif")
        total = (row.get("ulasan_maps") or "").strip()
        if not total.isdigit():
            masalah.append(f"{kode}: ulasan_maps belum diisi")
        elif int(total) < min_ulasan:
            masalah.append(f"{kode}: {total} ulasan, minimal {min_ulasan}")
    for kategori, kode in per_kategori.items():
        if len(kode) > maks_per_kategori:
            masalah.append(f"kategori {kategori}: {', '.join(kode)} (maksimal {maks_per_kategori})")
    return masalah


def target_per_restoran(tersedia: int, batas: int) -> int:
    """Target ulasan per restoran: data yang tersedia, dibatasi ``batas``."""
    return min(int(tersedia), int(batas))


def ringkas_sampel(daftar: Path, maps_dir: Path, *, n: int, rentang: tuple[int, int],
                   maks_per_kategori: int, batas: int) -> dict:
    """Sampel yang dipakai sistem dan naskah: tetapan di ``restaurants.csv`` bila ada,
    selain itu kosong (sampel tidak pernah dipilih otomatis).

    Bila sampel sudah ditetapkan tetapi data mentah tidak ada (klon baru, CI),
    target dibaca dari kolom ``target_sampel`` dan ``tersedia`` bernilai ``None``
    — tidak pernah dihitung ulang menjadi nol.
    """
    jumlah = hitung_ulasan_dalam_rentang(maps_dir, rentang)
    daftar = Path(daftar)
    ditetapkan = load_sample(daftar) if daftar.exists() else []
    restoran = []
    for r in ditetapkan:
        tersedia = jumlah.get(r["kode"]) if jumlah else None
        tersimpan = (r.get("target_sampel") or "").strip()
        if tersimpan.isdigit():
            target: int | None = int(tersimpan)
        elif tersedia is not None:
            target = target_per_restoran(tersedia, batas)
        else:
            target = None
        restoran.append({"kode": r["kode"], "nama": r.get("nama", ""), "kota": r.get("kota", ""),
                         "kategori": r.get("kategori", ""), "tersedia": tersedia, "target": target})
    return {"n": n, "rentang": list(rentang), "maks_per_kategori": maks_per_kategori,
            "batas_target": batas, "ditetapkan": bool(ditetapkan), "restoran": restoran,
            "target_total": sum(r["target"] or 0 for r in restoran)}


def ambil_berstrata(frame, n: int, kolom: str, seed: int):  # noqa: ANN001, ANN201
    """Sampel acak berstrata proporsional (pembulatan sisa terbesar) menurut ``kolom``."""
    import pandas as pd

    n = min(int(n), len(frame))
    ukuran = frame[kolom].fillna("").value_counts().sort_index()
    kuota = ukuran * n / ukuran.sum()
    jatah = kuota.astype(int)
    sisa = n - int(jatah.sum())
    for kunci in (kuota - jatah).sort_values(ascending=False, kind="stable").index[:sisa]:
        jatah[kunci] += 1
    bagian = [frame[frame[kolom].fillna("") == kunci].sample(n=int(k), random_state=seed)
              for kunci, k in jatah.items() if k > 0]
    return pd.concat(bagian).sample(frac=1, random_state=seed).reset_index(drop=True)


def alokasi_strata(jumlah: Mapping[str, int], total: int = 20, minimum: int = 2) -> dict[str, int]:
    """Jatah sampel per kelompok rating untuk pakar (proposal 3.1.7).

    Proporsional menurut ``jumlah``, minimal ``minimum`` per kelompok (dibatasi
    yang tersedia), sisa atau kelebihan pembulatan ditanggung kelompok terbesar.
    """
    n = sum(jumlah.values())
    total = min(int(total), n)
    if not n:
        return {k: 0 for k in jumlah}
    jatah = {k: min(v, max(minimum, int(total * v / n))) for k, v in jumlah.items()}
    terbesar = max(jumlah, key=lambda k: jumlah[k])
    jatah[terbesar] = min(jumlah[terbesar], max(0, jatah[terbesar] + total - sum(jatah.values())))
    return jatah

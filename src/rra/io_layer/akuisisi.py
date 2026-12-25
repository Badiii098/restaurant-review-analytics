"""Jembatan hasil scraping Google Maps ke kontrak ulasan mentah (Lapis 1).

Masukan: ``data/raw/maps/<kode>_hasil.jsonl`` dari ``scripts/scraping/scrape_maps.py``.
Keluaran: baris berbentuk :class:`rra.contracts.RawReview`
(``review_id, text, rating, date, restaurant``).

Aturan mengikuti BAB III:

* ulasan **ditandai, bukan dihapus** — tanpa teks, berisi simbol saja,
  duplikat, di luar rentang tahun, terjemahan otomatis Google, balasan pemilik
  restoran, atau bukan berbahasa Indonesia — agar jumlah sebelum dan sesudah penyaringan dapat dilaporkan;
* ulasan pendek **tidak** dibuang: "enak banget" tetap ulasan yang sah;
* ``Tersediaᵢ`` = jumlah ulasan sah dalam rentang tahun;
  ``Targetᵢ = min(Tersediaᵢ, 625)`` (persamaan 3.1) dan yang dipakai adalah
  ulasan sah **terbaru** (selaras dengan pengambilan berurut "Terbaru");
* nama penulis tidak dibaca maupun disimpan (proposal subbab 3.1.3); setiap ulasan
  berkode acak, sehingga duplikat dikenali dari isinya;
* pengambilan per restoran berhenti ketika ulasan sudah melewati awal rentang
  tahun (:func:`lewat_batas_tahun`) atau ulasan habis, dengan batas pengaman
  jumlah kartu; bila batas pengaman yang menghentikan, ``Tersedia`` adalah
  batas bawah dan ditulis ``≥N`` pada Tabel 3.1.
"""

from __future__ import annotations

import difflib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from rra.io_layer.bahasa import balasan_pemilik, bukan_indonesia

#: Urutan tanda; ulasan sah bila tidak memiliki satu pun.
TANDA = ("tanpa_teks", "hanya_simbol", "duplikat", "luar_rentang", "terjemahan_google",
         "balasan_pemilik", "bukan_indonesia")

_PENANDA_TERJEMAHAN = re.compile(r"\((diterjemahkan oleh google|translated by google)\)", re.IGNORECASE)
_HANYA_SIMBOL = re.compile(r"[\W\d_]+")
_BUKAN_KATA = re.compile(r"[^a-z0-9\s]")
_SPASI = re.compile(r"\s+")


#: Alasan berhenti yang membuat ``Tersedia`` hanya batas bawah: batas pengaman
#: jumlah kartu, daftar berhenti memuat jauh sebelum total yang ditampilkan Google,
#: atau daftar berhenti sementara total Google tidak terbaca sehingga tak dapat diperiksa.
BERHENTI_BATAS_BAWAH = ("batas_pengaman", "macet", "habis_tanpa_total")

#: Status meta yang berarti pengambilan sah dan lengkap untuk tahap 2 purposive
#: (``batas_pengaman`` diterima sebagai batas bawah yang dilaporkan).
STATUS_SAH = ("ok", "batas_pengaman")

#: Skor minimum kecocokan nama tempat di Google Maps dengan nama di daftar kandidat.
AMBANG_COCOK = 0.80


def _nama_normal(teks: str) -> str:
    t = unicodedata.normalize("NFKD", (teks or "").lower())
    return _SPASI.sub(" ", re.sub(r"[^a-z0-9 ]+", " ", t)).strip()


def kecocokan_nama(a: str | None, b: str | None) -> float:
    """Kemiripan dua nama tempat (0-1), tanpa memedulikan huruf besar, tanda baca, dan aksen.

    Nama kosong selalu 0. Skor ini hanya menyaring tempat yang jelas salah; identitas
    tempat tetap diverifikasi manual (nama + alamat) sebelum URL disematkan.
    """
    x, y = _nama_normal(a or ""), _nama_normal(b or "")
    if not x or not y:
        return 0.0
    return round(difflib.SequenceMatcher(None, x, y).ratio(), 3)


def jumlah_dari_teks(teks: str | None) -> int | None:
    """Angka total ulasan dari label Google Maps, mis. ``"(1.234)"`` atau ``"1,234 ulasan"``."""
    angka = re.sub(r"[.,\s\u00a0]", "", re.sub(r"[^\d.,\s\u00a0]", " ", teks or "").strip())
    return int(angka) if angka.isdigit() else None


def alasan_berhenti_habis(kartu: int, jumlah_google: int | None, ambang: float = 0.9) -> str:
    """Alasan berhenti saat tidak ada kartu baru lagi.

    ``habis`` bila mendekati total Google, ``macet`` bila jauh di bawahnya, dan
    ``habis_tanpa_total`` bila total Google tidak terbaca sehingga tidak dapat dipastikan.
    """
    if not jumlah_google:
        return "habis_tanpa_total"
    if kartu < ambang * jumlah_google:
        return "macet"
    return "habis"


def lewat_batas_tahun(tanggal: Sequence[date | None], tahun_awal: int, beruntun: int = 20) -> bool:
    """Benar bila ``beruntun`` tanggal terbaca terakhir semuanya sebelum 1 Januari ``tahun_awal``.

    Dipakai sebagai aturan berhenti pengambilan yang diurutkan "Terbaru".
    Satu ulasan "Diperbarui" yang tidak urut tidak cukup untuk berhenti;
    tanggal yang tak terbaca (``None``) diabaikan.
    """
    terbaca = [t for t in tanggal if t is not None]
    if beruntun < 1 or len(terbaca) < beruntun:
        return False
    awal = date(int(tahun_awal), 1, 1)
    return all(t < awal for t in terbaca[-beruntun:])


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
                    "_terjemahan": bool(r.get("terjemahan")),
                    "_tanggal_teks": str(r.get("tanggal_teks") or ""),
                    "_presisi": str(r.get("tanggal_presisi") or ""),
                })
    return baris


#: Lebar ketidakpastian (hari) tanggal perkiraan menurut satuan penanda relatif Google Maps.
_SATUAN_RELATIF: tuple[tuple[tuple[str, ...], int], ...] = (
    (("tahun", "year"), 365), (("bulan", "month"), 30), (("minggu", "week"), 7),
    (("hari", "day", "kemarin", "yesterday"), 1),
)


def satuan_relatif(tanggal_teks: str) -> int:
    """Lebar satuan (hari) penanda tanggal relatif; 0 bila tanggal pasti atau tak dikenal."""
    teks = (tanggal_teks or "").lower()
    for kata, hari in _SATUAN_RELATIF:
        if any(k in teks for k in kata):
            return hari
    return 0


def di_batas_rentang(tanggal: str | None, tanggal_teks: str, presisi: str,
                     rentang: tuple[int, int]) -> bool:
    """Benar bila tanggal perkiraan bisa jatuh di kedua sisi batas rentang tahun.

    Proposal subbab 3.1.3: tanggal ulasan dikonversi dari penanda relatif Google
    Maps ("3 bulan lalu") dan ulasan yang perkiraan tanggalnya berada di batas
    rentang tahun ditandai. Tanggal perkiraan memiliki ketidakpastian selebar satu
    satuan penandanya; bila jendela [tanggal - satuan, tanggal + satuan] melintasi
    1 Januari tahun awal atau 31 Desember tahun akhir, ulasan ditandai. Tanda ini
    tidak mengeluarkan ulasan; ia dilaporkan sebagai batasan.
    """
    if not tanggal or presisi == "exact":
        return False
    satuan = satuan_relatif(tanggal_teks)
    if satuan <= 0:
        return False
    try:
        hari = date.fromisoformat(str(tanggal)[:10])
    except ValueError:
        return False
    awal, akhir = date(rentang[0], 1, 1), date(rentang[1], 12, 31)
    bawah, atas = hari - timedelta(days=satuan), hari + timedelta(days=satuan)
    return (bawah < awal <= atas) or (bawah <= akhir < atas)


def tandai(baris: Sequence[Mapping[str, Any]], rentang: tuple[int, int]) -> list[dict[str, Any]]:
    """Salin setiap baris dan tambahkan kolom boolean untuk setiap :data:`TANDA` serta ``sah``.

    Duplikat: ``review_id`` yang sudah muncul, atau kombinasi
    (restoran, rating, tanggal, teks ternormalisasi) yang sudah muncul. Kemunculan
    pertama tetap sah; kemunculan berikutnya ditandai.
    """
    awal, akhir = rentang
    id_terlihat: set[str] = set()
    kunci_terlihat: set[tuple] = set()
    hasil: list[dict[str, Any]] = []
    for asal in baris:
        r = dict(asal)
        teks = r.get("text") or ""
        normal = normalisasi(teks)
        r["tanpa_teks"] = not teks.strip()
        r["hanya_simbol"] = bool(teks.strip()) and bool(_HANYA_SIMBOL.fullmatch(teks.strip()))
        kunci = (r.get("kode") or "", r.get("rating"), r.get("date") or "", normal)
        r["duplikat"] = r["review_id"] in id_terlihat or (bool(normal) and kunci in kunci_terlihat)
        id_terlihat.add(r["review_id"])
        if normal:
            kunci_terlihat.add(kunci)
        tahun = (r.get("date") or "")[:4]
        r["luar_rentang"] = not (tahun.isdigit() and awal <= int(tahun) <= akhir)
        r["terjemahan_google"] = bool(r.get("_terjemahan")) or bool(_PENANDA_TERJEMAHAN.search(teks))
        r["balasan_pemilik"] = balasan_pemilik(teks)
        r["bukan_indonesia"] = bukan_indonesia(teks)
        r["tanggal_di_batas"] = di_batas_rentang(r.get("date"), r.get("_tanggal_teks", ""),
                                                 r.get("_presisi", ""), rentang)
        r["sah"] = not any(r[t] for t in TANDA)
        hasil.append(r)
    return hasil


def _batas_bawah(meta: Mapping[str, Any]) -> bool:
    """Batas pengaman/macet, atau urutan "Terbaru" gagal sehingga aturan tahun tidak sah."""
    return meta.get("berhenti") in BERHENTI_BATAS_BAWAH or meta.get("status") == "tidak_terurut"


def perlu_diulang(kandidat: Iterable[Mapping[str, str]], ada_data: Iterable[str],
                  meta: Mapping[str, Mapping[str, Any]]) -> list[tuple[str, str]]:
    """Kandidat aktif yang pengambilannya belum sah untuk tahap 2: (kode, alasan).

    Sah = status meta di :data:`STATUS_SAH`. Data tanpa meta (impor lama) diterima;
    tanpa data dan tanpa meta berarti belum di-scrape.
    """
    ada = set(ada_data)
    hasil = []
    for row in kandidat:
        kode = row["kode"]
        status = (meta.get(kode) or {}).get("status")
        if status is None:
            if kode not in ada:
                hasil.append((kode, "belum_di_scrape"))
        elif status not in STATUS_SAH:
            hasil.append((kode, str(status)))
    return hasil


def baca_meta(maps_dir: Path) -> dict[str, dict[str, Any]]:
    """Isi ``<kode>_hasil.meta.json`` per kode (alasan berhenti, jumlah kartu, aturan)."""
    folder = Path(maps_dir)
    if not folder.is_dir():
        return {}
    hasil: dict[str, dict[str, Any]] = {}
    for berkas in sorted(folder.glob("*_hasil.meta.json")):
        try:
            isi = json.loads(berkas.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        hasil[str(isi.get("kode") or berkas.name.removesuffix("_hasil.meta.json"))] = isi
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
    """Ambil kolom kontrak ``RawReview`` saja (tanpa tanda).

    ``restaurant`` diisi nama restoran dari ``config/restaurants.csv`` (``nama``:
    kode → nama), sama dengan kolom ``restoran`` pada berkas urutan pakar.
    """
    nama = nama or {}
    return [{"review_id": r["review_id"], "text": r["text"], "rating": r["rating"],
             "date": r["date"], "restaurant": nama.get(r["kode"], r["kode"])} for r in baris]


def rekap(kandidat: Sequence[Mapping[str, str]], bertanda: Sequence[Mapping[str, Any]],
          dipakai: Sequence[Mapping[str, Any]], batas: int,
          sampel: Iterable[str] = (),
          meta: Mapping[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Satu baris per kandidat: jumlah per tanda, tersedia, target, dan yang dipakai.

    ``meta`` (dari :func:`baca_meta`) mengisi ``berhenti``; ``tersedia_batas_bawah``
    benar bila pengambilan dihentikan batas pengaman atau macet (lihat
    :data:`BERHENTI_BATAS_BAWAH`), sehingga ulasan dalam rentang mungkin lebih
    banyak daripada yang terambil.
    """
    sampel = set(sampel)
    meta = meta or {}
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
            "tanggal_di_batas": sum(1 for r in data if r.get("tanggal_di_batas")),
            "tersedia": tersedia, "target": min(tersedia, int(batas)),
            "dipakai": int(n_dipakai.get(kode, 0)), "sampel": kode in sampel,
            "status": str(meta.get(kode, {}).get("status") or ""),
            "berhenti": str(meta.get(kode, {}).get("berhenti") or meta.get(kode, {}).get("status") or ""),
            "tersedia_batas_bawah": _batas_bawah(meta.get(kode, {})),
        })
    return hasil


def tabel_markdown(baris: Sequence[Mapping[str, Any]], rentang: tuple[int, int], batas: int) -> str:
    """Tabel 3.1: restoran sampel beserta ulasan dalam rentang dan target.

    Tersedia yang merupakan batas bawah (pengambilan dihentikan batas pengaman)
    ditulis ``≥N``, dan totalnya pun ditulis ``≥``.
    """
    awal, akhir = rentang

    def _bawah(r: Mapping[str, Any]) -> bool:
        return bool(r.get("tersedia_batas_bawah"))

    kepala = (f"| Kode | Restoran | Kota | Kategori | Ulasan {awal}–{akhir} | Target |\n"
              "|---|---|---|---|---|---|\n")
    isi = "".join(f"| {r['kode']} | {r['nama']} | {r['kota']} | {r['kategori']} | "
                  f"{'≥' if _bawah(r) else ''}{r['tersedia']} | {r['target']} |\n" for r in baris)
    ada_bawah = any(_bawah(r) for r in baris)
    total = (f"| **Total** | {len(baris)} restoran | | | {'≥' if ada_bawah else ''}"
             f"{sum(r['tersedia'] for r in baris)} | {sum(r['target'] for r in baris)} |\n")
    catatan = (f"*Target = min(tersedia, {batas}); ulasan sah = berteks, bukan simbol saja, unik, "
               f"tahun {awal}–{akhir}, bukan terjemahan otomatis, bukan balasan pemilik, berbahasa Indonesia. Pengambilan berurut \"Terbaru\" "
               f"dan berhenti saat ulasan sebelum {awal} muncul atau ulasan habis.*\n")
    if ada_bawah:
        catatan += ("*≥ = pengambilan dihentikan batas pengaman jumlah ulasan atau daftar berhenti "
                    "memuat sebelum habis, sehingga angka adalah batas bawah ulasan yang tersedia.*\n")
    return f"**Tabel 3.1** Sampel purposive restoran dan target ulasan\n\n{kepala}{isi}{total}\n{catatan}"

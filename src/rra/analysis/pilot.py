"""Pilot sebaran kelas pada 100 ulasan pertama (proposal subbab 3.1.4).

Sebelum seluruh 500 ulasan dilabeli, peneliti melabeli 100 ulasan pertama.
Dari pilot dihitung banyaknya contoh setiap kelas sentimen pada setiap aspek,
lalu diproyeksikan ke 500 ulasan. Bila suatu kelas pada suatu aspek
diproyeksikan kurang dari 20 contoh, peneliti menambah paling banyak 100
ulasan secara *purposive* dari ulasan bintang 1-3 yang memuat kata penanda
aspek tersebut. Ulasan tambahan ditandai sebagai tambahan purposive.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import pandas as pd

from rra.contracts import ASPECTS, SENTIMENTS
from rra.preprocess.cleaner import TextCleaner
from rra.preprocess.resources import aspek_klausa

N_PILOT = 100
N_TOTAL = 500
AMBANG_KELAS = 20
MAKS_TAMBAHAN = 100
RATING_MAKS_TAMBAHAN = 3


def sebaran_pilot(label: pd.DataFrame) -> dict[str, dict[str, int]]:
    """Banyaknya contoh setiap kelas sentimen per aspek pada baris label pilot."""
    hasil = {aspek: {sentimen: 0 for sentimen in SENTIMENTS} for aspek in ASPECTS}
    for baris in label.itertuples(index=False):
        aspek = str(baris.aspect).strip().lower()
        sentimen = str(baris.sentiment).strip().lower()
        if aspek in hasil and sentimen in hasil[aspek]:
            hasil[aspek][sentimen] += 1
    return hasil


def proyeksi(sebaran: Mapping[str, Mapping[str, int]], n_pilot: int,
             n_total: int = N_TOTAL) -> dict[str, dict[str, float]]:
    """Proyeksikan jumlah contoh dari ``n_pilot`` ulasan ke ``n_total`` ulasan."""
    if n_pilot <= 0:
        raise ValueError("Jumlah ulasan pilot harus positif.")
    faktor = n_total / n_pilot
    return {a: {s: round(n * faktor, 1) for s, n in kelas.items()} for a, kelas in sebaran.items()}


def kelas_kurang(proyeksi_kelas: Mapping[str, Mapping[str, float]],
                 ambang: int = AMBANG_KELAS) -> list[tuple[str, str]]:
    """Pasangan (aspek, sentimen) yang proyeksinya kurang dari ``ambang`` contoh."""
    return [(a, s) for a in ASPECTS for s in SENTIMENTS
            if float(proyeksi_kelas.get(a, {}).get(s, 0)) < ambang]


def _aspek_ulasan(teks: str, pembersih: TextCleaner) -> set[str]:
    """Aspek yang ditandai ulasan, dibaca per klausa seperti pada model (subbab 2.6)."""
    return set().union(*(aspek_klausa(k) for k in pembersih.clean_clauses(teks)))


def pilih_tambahan(ulasan: pd.DataFrame, aspek_kurang: Iterable[str], sudah: Iterable[str],
                   *, maks: int = MAKS_TAMBAHAN, seed: int = 42) -> pd.DataFrame:
    """Pilih paling banyak ``maks`` ulasan tambahan secara purposive.

    Kandidat: ulasan bintang 1-3 yang belum termasuk data berlabel dan memuat
    kata penanda aspek yang kelasnya kurang. Jatah dibagi rata antaraspek
    (sisa pembagian ke aspek pertama), acak dengan benih tetap, dan setiap
    ulasan hanya dipilih sekali.
    """
    aspek_kurang = [a for a in ASPECTS if a in set(aspek_kurang)]
    kolom = ["review_id", "restaurant", "text", "aspek_sasaran"]
    if not aspek_kurang or maks <= 0:
        return pd.DataFrame(columns=kolom)
    sudah = {str(r) for r in sudah}
    rating = pd.to_numeric(ulasan["rating"], errors="coerce")
    kandidat = ulasan[(rating <= RATING_MAKS_TAMBAHAN) & ~ulasan["review_id"].astype(str).isin(sudah)]
    jatah = {a: maks // len(aspek_kurang) for a in aspek_kurang}
    jatah[aspek_kurang[0]] += maks - sum(jatah.values())
    pembersih = TextCleaner()
    penanda = kandidat["text"].astype(str).map(lambda teks: _aspek_ulasan(teks, pembersih))
    terpilih: list[dict] = []
    dipakai: set[str] = set()
    for aspek in aspek_kurang:
        cocok = kandidat[penanda.map(lambda ada, a=aspek: a in ada).astype(bool)]
        cocok = cocok[~cocok["review_id"].astype(str).isin(dipakai)]
        ambil = cocok.sample(n=min(jatah[aspek], len(cocok)), random_state=seed)
        for baris in ambil.itertuples(index=False):
            dipakai.add(str(baris.review_id))
            terpilih.append({"review_id": str(baris.review_id),
                             "restaurant": str(getattr(baris, "restaurant", "")),
                             "text": str(baris.text), "aspek_sasaran": aspek})
    return pd.DataFrame(terpilih, columns=kolom)


def ringkas_pilot(label: pd.DataFrame, n_pilot: int) -> dict:
    """Sebaran, proyeksi, dan kelas yang kurang dari ambang (bahan laporan Bab IV)."""
    sebaran = sebaran_pilot(label)
    proy = proyeksi(sebaran, n_pilot)
    kurang = kelas_kurang(proy)
    return {"n_pilot": n_pilot, "n_total": N_TOTAL, "ambang": AMBANG_KELAS,
            "sebaran": sebaran, "proyeksi": proy,
            "kelas_kurang": [{"aspek": a, "sentimen": s} for a, s in kurang],
            "perlu_tambahan": bool(kurang)}

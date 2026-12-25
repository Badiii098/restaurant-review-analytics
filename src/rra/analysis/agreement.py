"""Kesepakatan antar-anotator: κ Cohen empat kategori (proposal subbab 3.1.4).

Setiap pasangan (ulasan, aspek) pada ulasan yang dilabeli kedua anotator diberi
satu dari empat kategori — tidak dibahas, positif, netral, atau negatif — lalu
kesepakatannya diukur dengan κ Cohen (persamaan 2.7), dilaporkan secara
keseluruhan dan untuk setiap aspek. Rumus ditulis tanpa pustaka luar agar dapat
diperiksa langsung. Tafsiran mengikuti Landis & Koch (1977).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from rra.contracts import ASPECTS, SENTIMENTS

#: Kategori untuk aspek yang tidak dibahas sebuah ulasan.
TIDAK_DIBAHAS = "tidak dibahas"
KATEGORI = (TIDAK_DIBAHAS, *SENTIMENTS)


def interpret(value: float) -> str:
    """Tafsiran κ menurut Landis & Koch (1977)."""
    if value < 0:
        return "buruk"
    if value > 0.80:
        return "hampir sempurna"
    if value > 0.60:
        return "substansial"
    if value > 0.40:
        return "sedang"
    if value > 0.20:
        return "cukup"
    return "sedikit"


def cohen_kappa(first: pd.Series, second: pd.Series) -> float:
    """Hitung κ tanpa pustaka luar agar rumusnya dapat diperiksa langsung.

    κ = (Po - Pe) / (1 - Pe)

    dengan Po adalah kesepakatan yang teramati dan Pe adalah kesepakatan
    yang diharapkan terjadi karena kebetulan semata.
    """
    n = len(first)
    if n == 0:
        return 0.0
    labels = sorted(set(first) | set(second))
    observed = float((first.values == second.values).sum()) / n

    expected = 0.0
    for label in labels:
        p_first = float((first.values == label).sum()) / n
        p_second = float((second.values == label).sum()) / n
        expected += p_first * p_second

    if expected >= 1.0:
        # Seluruh pengamatan sepakat pada satu nilai yang sama.
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)


def kategori_anotator(path: Path) -> tuple[set[str], dict[tuple[str, str], str]]:
    """Baca berkas anotator: himpunan ulasan dan kategori setiap (ulasan, aspek)."""
    frame = pd.read_csv(path, dtype=str).fillna("")
    hilang = {"review_id", "aspect", "sentiment"} - set(frame.columns)
    if hilang:
        raise ValueError(f"Kolom {sorted(hilang)} tidak ada pada {path}")
    ulasan = {rid.strip() for rid in frame["review_id"] if rid.strip()}
    kategori: dict[tuple[str, str], str] = {}
    for baris in frame.itertuples(index=False):
        rid = str(baris.review_id).strip()
        aspek = str(baris.aspect).strip().lower()
        sentimen = str(baris.sentiment).strip().lower()
        if not aspek:
            continue
        if aspek not in ASPECTS:
            raise ValueError(f"Aspek '{aspek}' ({rid}) di luar taksonomi pada {path}")
        if sentimen not in SENTIMENTS:
            raise ValueError(f"Sentimen '{sentimen}' ({rid}, {aspek}) tidak sah pada {path}")
        lama = kategori.get((rid, aspek))
        if lama is not None and lama != sentimen:
            raise ValueError(f"Ulasan {rid} aspek {aspek} berlabel ganda berbeda pada {path}")
        kategori[(rid, aspek)] = sentimen
    return ulasan, kategori


def _ringkas(pertama: list[str], kedua: list[str]) -> dict:
    seri_1, seri_2 = pd.Series(pertama, dtype=str), pd.Series(kedua, dtype=str)
    kappa = cohen_kappa(seri_1, seri_2)
    teramati = float((seri_1.values == seri_2.values).mean()) if len(seri_1) else 0.0
    return {"n": len(seri_1), "kesepakatan_teramati": round(teramati, 4),
            "kappa": round(kappa, 4), "tafsiran": interpret(kappa)}


def ringkas_kappa(first_path: Path, second_path: Path) -> dict:
    """κ Cohen empat kategori, keseluruhan dan per aspek (proposal subbab 3.1.4).

    Satuan pengamatan adalah pasangan (ulasan, aspek) untuk **seluruh** lima
    aspek pada ulasan yang ada di kedua berkas; aspek tanpa baris label
    bernilai "tidak dibahas". Dengan begitu ulasan yang oleh satu anotator
    dinilai tanpa aspek tetap ikut dihitung.
    """
    ulasan_1, kategori_1 = kategori_anotator(Path(first_path))
    ulasan_2, kategori_2 = kategori_anotator(Path(second_path))
    bersama = sorted(ulasan_1 & ulasan_2)
    per_aspek: dict[str, dict] = {}
    semua_1: list[str] = []
    semua_2: list[str] = []
    for aspek in ASPECTS:
        nilai_1 = [kategori_1.get((rid, aspek), TIDAK_DIBAHAS) for rid in bersama]
        nilai_2 = [kategori_2.get((rid, aspek), TIDAK_DIBAHAS) for rid in bersama]
        per_aspek[aspek] = _ringkas(nilai_1, nilai_2)
        semua_1.extend(nilai_1)
        semua_2.extend(nilai_2)
    return {"metode": "κ Cohen empat kategori (tidak dibahas, positif, netral, negatif) "
                      "per pasangan (ulasan, aspek)",
            "kategori": list(KATEGORI), "n_ulasan": len(bersama),
            "keseluruhan": _ringkas(semua_1, semua_2), "per_aspek": per_aspek}


KOLOM_PERTENTANGAN = ("review_id", "aspect", "anotator_1", "anotator_2", "label_final", "alasan")


def susun_pertentangan(pertama: Path, kedua: Path, lama: pd.DataFrame | None = None) -> pd.DataFrame:
    """Pasangan (ulasan, aspek) yang kategorinya berbeda antara kedua anotator.

    ``label_final`` dan ``alasan`` yang sudah diisi pada berkas ``lama`` dipertahankan.
    """
    ulasan_1, kat_1 = kategori_anotator(pertama)
    ulasan_2, kat_2 = kategori_anotator(kedua)
    keputusan: dict[tuple[str, str], tuple[str, str]] = {}
    if lama is not None and {"label_final", "alasan"} <= set(lama.columns):
        for baris in lama.itertuples(index=False):
            final = str(baris.label_final).strip().lower()
            if final and final not in KATEGORI:
                raise ValueError(f"label_final '{final}' ({baris.review_id}, {baris.aspect}) tidak "
                                 f"sah. Pilihan: {list(KATEGORI)}")
            keputusan[(str(baris.review_id), str(baris.aspect))] = (final, str(baris.alasan).strip())
    baris_beda = []
    for rid in sorted(ulasan_1 & ulasan_2):
        for aspek in ASPECTS:
            satu = kat_1.get((rid, aspek), TIDAK_DIBAHAS)
            dua = kat_2.get((rid, aspek), TIDAK_DIBAHAS)
            if satu != dua:
                baris_beda.append((rid, aspek, satu, dua, *keputusan.get((rid, aspek), ("", ""))))
    return pd.DataFrame(baris_beda, columns=list(KOLOM_PERTENTANGAN))


def terapkan_keputusan(label: pd.DataFrame, pertentangan: pd.DataFrame, *,
                       lengkap: bool) -> pd.DataFrame:
    """Ganti label peneliti dengan ``label_final`` pada pasangan yang sudah diputuskan.

    Bila seluruh aspek sebuah ulasan diputuskan "tidak dibahas", ulasan itu disimpan
    sebagai ulasan tanpa aspek ketika anotasi ``lengkap``.
    """
    hasil = label.copy()
    teks = hasil.drop_duplicates("review_id").set_index("review_id")["text"]
    for baris in pertentangan[pertentangan["label_final"].ne("")].itertuples(index=False):
        if baris.review_id not in teks.index:
            continue
        sama = hasil["review_id"].eq(baris.review_id)
        hasil = hasil[~(sama & hasil["aspect"].isin([baris.aspect, ""]))]
        if baris.label_final != TIDAK_DIBAHAS:
            hasil = pd.concat([hasil, pd.DataFrame([{
                "review_id": baris.review_id, "text": teks[baris.review_id], "aspect": baris.aspect,
                "sentiment": baris.label_final, "annotator": "diskusi"}])], ignore_index=True)
    if lengkap:
        hilang = [rid for rid in teks.index if rid not in set(hasil["review_id"])]
        hasil = pd.concat([hasil, pd.DataFrame(
            [{"review_id": r, "text": teks[r], "aspect": "", "sentiment": "", "annotator": "diskusi"}
             for r in hilang], columns=list(hasil.columns))], ignore_index=True)
    return hasil.reset_index(drop=True)

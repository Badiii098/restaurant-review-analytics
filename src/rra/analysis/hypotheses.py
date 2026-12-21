"""Keputusan hipotesis RM1–RM3 (Tabel 3.3) dari bukti yang benar-benar ada.

Bila bukti belum ada, status ``belum_tersedia`` beserta perintah pembuatnya
dikembalikan; keputusan tidak pernah ditebak.
"""

from __future__ import annotations

from statistics import mean, stdev

from rra.analysis.expert import uji_tanda, uji_tanda_berpasangan
from rra.analysis.mutu_uji import AMBANG_CAKUPAN, AMBANG_MUTASI
from rra.requirements import Katalog, persen_terlacak

ALPHA = 0.05
BATAS_DETIK = 60.0
ULANGAN_MIN = 5
AMBANG_RHO = 0.60
AMBANG_KAPPA = 0.61
AMBANG_F1 = 0.70

_TEKS = {
    1: ("Ada kontrak antar-lapis yang gagal validasi atau kebutuhan yang tidak terlacak ke kasus uji",
        "100% kontrak lolos validasi dan 100% kebutuhan terlacak ke minimal satu kasus uji",
        "Perbaiki kontrak atau tambah kasus uji pada iterasi prototipe berikutnya"),
    2: ("Ada uji kritis yang gagal, cakupan baris suatu lapis < 80%, skor mutasi < 70%, "
        "atau rata-rata maupun maksimum waktu proses > 60 detik per 1.000 ulasan",
        "Seluruh uji kritis lulus, cakupan baris setiap lapis ≥ 80%, skor mutasi ≥ 70%, "
        "serta rata-rata dan maksimum waktu ≤ 60 detik per 1.000 ulasan",
        "Tambah atau perkuat kasus uji pada lapis yang lemah, telusuri tahap terlambat, lalu ukur ulang"),
    3: ("Median ρ Spearman antar-restoran ≤ 0,60", "Median ρ Spearman antar-restoran > 0,60",
        "Laporkan sebagai temuan; peninjauan bobot, definisi komponen, atau cakupan frasa bersifat "
        "eksploratif dan tidak dipakai untuk menguji ulang hipotesis"),
}

_TEKS_PEMBANDING = (
    "Median selisih ρ komposit − ρ volume saja ≤ 0", "Median selisih ρ komposit − ρ volume saja > 0",
    "Laporkan bahwa skor komposit belum terbukti memberi nilai tambah dibandingkan urutan volume saja")
_LANGKAH_PAKAR = ("isi data/reference/urutan_pakar.csv, lalu jalankan "
                  "python scripts/uji_pakar.py --pakar data/reference/urutan_pakar.csv")


def _dasar(rm: int) -> dict:
    h0, h1, rekomendasi = _TEKS[rm]
    return {"rm": rm, "h0": h0, "h1": h1, "rekomendasi": rekomendasi,
            "statistik": None, "p": None, "tolak_h0": None, "status": "selesai"}


def _belum(rm: int, langkah: str) -> dict:
    return {**_dasar(rm), "status": "belum_tersedia", "langkah": langkah}


def uji_h1(katalog: Katalog, junit: dict | None) -> dict:
    if junit is None:
        return _belum(1, "python -m pytest tests --junitxml=reports/pytest.xml")
    kontrak = junit["per_kasus"].get("U-01")
    persen_kontrak = 100.0 if kontrak == "lulus" else 0.0
    # Katalog konsisten DAN uji keterlacakan (penanda kasus pada berkas uji) lulus.
    terlacak = persen_terlacak(katalog) if junit["per_kasus"].get("U-13", "lulus") == "lulus" else 0.0
    return {**_dasar(1),
            "statistik": {"persen_kontrak_lolos": persen_kontrak, "persen_terlacak": terlacak},
            "tolak_h0": persen_kontrak == 100.0 and terlacak == 100.0}


def uji_h2(benchmark: dict | None, junit: dict | None, katalog: Katalog,
           cakupan: dict | None = None, mutasi: dict | None = None) -> dict:
    """RM2 diputuskan langsung terhadap ambang (Tabel 3.5); tidak ada uji statistik."""
    langkah = []
    if benchmark is None:
        langkah.append(f"python -m rra.cli benchmark --repeat {ULANGAN_MIN}")
    if junit is None or cakupan is None:
        langkah.append("python scripts/ukur_cakupan.py --junitxml=reports/pytest.xml")
    if mutasi is None or mutasi.get("skor") is None:
        langkah.append("python scripts/ukur_mutasi.py")
    if cakupan is not None and not cakupan.get("per_lapis") and junit is not None:
        langkah.append("python scripts/ukur_cakupan.py --junitxml=reports/pytest.xml")
    if langkah:
        return _belum(2, " ; ".join(langkah))
    n_ulasan = max(int(benchmark["summary"]["n_ulasan"]), 1)
    per_1000 = [float(u["total_dinding"]) * 1000.0 / n_ulasan for u in benchmark["perulangan"]]
    if len(per_1000) < ULANGAN_MIN:
        return _belum(2, f"python -m rra.cli benchmark --repeat {ULANGAN_MIN}")
    gagal = sorted(k for k in katalog.kasus_kritis() if junit["per_kasus"].get(k) != "lulus")
    per_lapis = cakupan.get("per_lapis", {})
    lemah = sorted(k for k, v in per_lapis.items() if v is None or float(v) < AMBANG_CAKUPAN)
    skor = mutasi.get("skor")
    waktu_lulus = mean(per_1000) <= BATAS_DETIK and max(per_1000) <= BATAS_DETIK
    mutasi_lulus = skor is not None and float(skor) >= AMBANG_MUTASI
    return {**_dasar(2),
            "statistik": {"n": len(per_1000),
                          "rata_rata_detik_per_1000": round(mean(per_1000), 4),
                          "sd_detik_per_1000": round(stdev(per_1000), 4),
                          "maks_detik_per_1000": round(max(per_1000), 4),
                          "kasus_kritis": len(katalog.kasus_kritis()), "kasus_kritis_gagal": gagal,
                          "cakupan_per_lapis": per_lapis, "lapis_di_bawah_ambang": lemah,
                          "skor_mutasi": skor},
            "tolak_h0": waktu_lulus and not gagal and bool(per_lapis) and not lemah and mutasi_lulus}


def prasyarat_rm3(kappa: dict | None, iterasi: list[dict]) -> dict:
    """Prasyarat RM3: κ terkecil (aspek, sentimen) dan Macro-F1 iterasi terakhir."""
    nilai = [v.get("kappa") for v in (kappa or {}).values()
             if isinstance(v, dict) and v.get("kappa") is not None]
    ringkasan = iterasi[-1].get("ringkasan", {}) if iterasi else {}
    return {"kappa": min(nilai) if nilai else None,
            "aspek_macro_f1": ringkasan.get("aspect_macro_f1_mean"),
            "sentimen_macro_f1": ringkasan.get("sentiment_macro_f1_mean")}


def _catatan_prasyarat(prasyarat: dict | None) -> str | None:
    if not prasyarat:
        return None
    kurang = []
    if prasyarat.get("kappa") is None or prasyarat["kappa"] < AMBANG_KAPPA:
        kurang.append(f"κ = {prasyarat.get('kappa')} (ambang {AMBANG_KAPPA})")
    for kunci, nama in (("aspek_macro_f1", "Macro-F1 aspek"), ("sentimen_macro_f1", "Macro-F1 sentimen")):
        if prasyarat.get(kunci) is None or prasyarat[kunci] < AMBANG_F1:
            kurang.append(f"{nama} = {prasyarat.get(kunci)} (ambang {AMBANG_F1})")
    return ("Hasil dilaporkan dengan catatan: prasyarat belum terpenuhi — " + "; ".join(kurang)
            if kurang else None)


def uji_h3(laporan_pakar: dict | None, prasyarat: dict | None = None) -> list[dict]:
    """RM3: uji tanda median ρ (utama) dan uji tanda berpasangan terhadap urutan volume."""
    h0, h1, rekomendasi = _TEKS_PEMBANDING
    dasar_banding = {**_dasar(3), "h0": h0, "h1": h1, "rekomendasi": rekomendasi,
                     "jenis": "pembanding"}
    if laporan_pakar is None:
        return [{**_belum(3, _LANGKAH_PAKAR), "jenis": "utama", "catatan": None},
                {**dasar_banding, "status": "belum_tersedia", "langkah": _LANGKAH_PAKAR,
                 "catatan": None}]
    catatan = _catatan_prasyarat(prasyarat)
    rho = laporan_pakar["rho_per_restoran"]
    uji = uji_tanda(rho.values(), threshold=AMBANG_RHO, alpha=ALPHA)
    utama = {**_dasar(3), "jenis": "utama", "catatan": catatan, "p": uji["p"],
             "statistik": {"n": uji["n"], "s": uji["s"], "median_rho": uji["median"],
                           "kesesuaian_peringkat_1": laporan_pakar.get("kesesuaian_peringkat_1"),
                           "restoran_bertanda": laporan_pakar.get("restoran_bertanda", [])},
             "tolak_h0": bool(uji["tolak_h0"])}
    rho_volume = laporan_pakar.get("rho_volume_per_restoran")
    if rho_volume is None:
        banding = {**dasar_banding, "status": "belum_tersedia", "catatan": None,
                   "langkah": "jalankan ulang python scripts/uji_pakar.py untuk urutan volume"}
    else:
        b = uji_tanda_berpasangan(rho, rho_volume, alpha=ALPHA)
        banding = {**dasar_banding, "catatan": catatan, "p": b["p"],
                   "statistik": {"n": b["n"], "s": b["s"], "median_selisih": b["median_selisih"]},
                   "tolak_h0": bool(b["tolak_h0"])}
    return [utama, banding]

"""Kesesuaian peringkat prioritas sistem dengan urutan pakar (RM3).

Per restoran, urutan lima aspek dari sistem dibandingkan dengan urutan dari
pakar memakai korelasi peringkat Spearman. Dengan hanya lima aspek, uji per
restoran hampir tidak bermakna: pada uji dua sisi α = 0,05 hanya ρ = 1,0 yang
signifikan (p = 0,017), sedangkan ρ = 0,9 belum (p = 0,083). Karena itu keputusan
diambil pada tingkat seluruh restoran: median ρ diuji terhadap ambang 0,60
dengan uji tanda satu sampel satu sisi (proposal subbab 2.14). Uji peringkat
bertanda Wilcoxon tidak dipakai karena menguji pseudo-median dan
mengandaikan sebaran selisih yang simetris; uji tanda menguji median langsung.

H0: median ρ ≤ 0,60. H1: median ρ > 0,60.

Statistik S = banyaknya restoran dengan ρᵢ > 0,60; ρᵢ tepat 0,60 dikeluarkan.
p = Σₖ₌ₛⁿ C(n, k)·(1/2)ⁿ. Uji yang sama dipakai berpasangan untuk menilai nilai
tambah skor komposit terhadap urutan volume keluhan saja.

Dua pakar (praktisi dan akademisi) digabung dengan rata-rata peringkat per
aspek; seri dipecah dengan urutan pakar praktisi. Kesepakatan antarpakar diukur
dengan Kendall W, yang untuk dua penilai sama dengan (1 + ρ)/2.
"""

from __future__ import annotations

import math
from statistics import median
from typing import Iterable, Mapping, Sequence

from scipy.stats import binom, spearmanr


def _rho(sistem: Sequence[str], pakar: Sequence[str]) -> float | None:
    aspek = [a for a in sistem if a in pakar]
    if len(aspek) < 3 or len(set(pakar)) != len(pakar):
        return None
    nilai = spearmanr([sistem.index(a) for a in aspek], [pakar.index(a) for a in aspek])[0]
    return None if nilai is None or math.isnan(nilai) else float(nilai)


def spearman_per_restaurant(
    system: Mapping[str, Sequence[str]], expert: Mapping[str, Sequence[str]]
) -> dict[str, float | None]:
    """ρ per restoran; ``None`` bila urutan pakar tidak ada, kurang dari tiga aspek, atau seri."""
    return {kode: (_rho(urut, expert[kode]) if kode in expert else None)
            for kode, urut in system.items()}


def _p_tanda(s: int, n: int) -> float:
    """p satu sisi uji tanda: P(S ≥ s) dengan S ~ Binomial(n, 0,5)."""
    return float(binom.sf(s - 1, n, 0.5))


def uji_tanda(rhos: Iterable[float | None], threshold: float = 0.60,
              alpha: float = 0.05) -> dict:
    """Uji tanda satu sampel satu sisi: apakah median ρ melebihi ``threshold``."""
    semua = list(rhos)
    nilai = [float(r) for r in semua if r is not None]
    dipakai = [r for r in nilai if r != threshold]
    n = len(dipakai)
    s = sum(r > threshold for r in dipakai)
    p = _p_tanda(s, n) if n else None
    return {"n": n, "s": s, "median": round(median(nilai), 4) if nilai else None,
            "p": round(p, 8) if p is not None else None,
            "tolak_h0": p is not None and p < alpha,
            "dikeluarkan": len(semua) - n}


def uji_tanda_berpasangan(rho_a: Mapping[str, float | None],
                          rho_b: Mapping[str, float | None],
                          alpha: float = 0.05) -> dict:
    """Uji tanda berpasangan satu sisi: apakah median (ρ_a − ρ_b) > 0.

    Hanya restoran yang punya kedua nilai ρ yang dipakai; selisih nol dikeluarkan.
    """
    selisih = [float(rho_a[k]) - float(rho_b[k]) for k in rho_a
               if rho_a.get(k) is not None and rho_b.get(k) is not None]
    dipakai = [d for d in selisih if d != 0]
    n = len(dipakai)
    s = sum(d > 0 for d in dipakai)
    p = _p_tanda(s, n) if n else None
    return {"n": n, "s": s,
            "median_selisih": round(median(selisih), 4) if selisih else None,
            "p": round(p, 8) if p is not None else None,
            "tolak_h0": p is not None and p < alpha}


def kendall_w_dua(urut_1: Sequence[str], urut_2: Sequence[str]) -> float | None:
    """Kendall W untuk dua penilai: W = (1 + ρ)/2; ``None`` bila ρ tak terdefinisi."""
    rho = _rho(list(urut_1), list(urut_2))
    return None if rho is None else (1.0 + rho) / 2.0


def urutan_gabungan(praktisi: Sequence[str], akademisi: Sequence[str]) -> list[str]:
    """Urutkan aspek menurut rata-rata peringkat kedua pakar; seri dipecah praktisi."""
    praktisi, akademisi = list(praktisi), list(akademisi)
    return sorted(praktisi, key=lambda a: ((praktisi.index(a) + akademisi.index(a)) / 2,
                                           praktisi.index(a)))


def top1_agreement(system: Mapping[str, Sequence[str]],
                   expert: Mapping[str, Sequence[str]]) -> float:
    """Proporsi restoran yang aspek peringkat pertamanya sama antara sistem dan pakar."""
    kode = [k for k in system if k in expert and system[k] and expert[k]]
    if not kode:
        return 0.0
    return sum(system[k][0] == expert[k][0] for k in kode) / len(kode)


AMBANG_W = 0.70
PAKAR = ("praktisi", "akademisi")


def _alasan_dilewati(sistem: Sequence[str], pakar: Mapping[str, Sequence[str]]) -> str | None:
    hilang = [nama for nama in PAKAR if nama not in pakar]
    if hilang:
        return f"urutan pakar {', '.join(hilang)} tidak ada"
    for nama in PAKAR:
        urut = list(pakar[nama])
        if len(set(urut)) != len(urut) or set(urut) != set(sistem):
            return f"urutan pakar {nama} tidak memuat kelima aspek tepat satu kali"
    return None


def laporan_pakar(sistem: Mapping[str, Sequence[str]], volume: Mapping[str, Sequence[str]],
                  pakar: Mapping[str, Mapping[str, Sequence[str]]],
                  threshold: float = 0.60, alpha: float = 0.05) -> dict:
    """Bandingkan urutan sistem dengan urutan gabungan dua pakar (proposal 3.1.7).

    ``volume`` adalah urutan aspek menurut volume keluhan saja (pembanding).
    Restoran tanpa dua urutan pakar yang lengkap dilewati beserta alasannya.
    """
    dilewati: list[dict] = []
    gabungan: dict[str, list[str]] = {}
    rho_per_pakar: dict[str, dict[str, float | None]] = {}
    w_per_restoran: dict[str, float | None] = {}
    for kode, urut in sistem.items():
        if kode not in pakar:
            dilewati.append({"restoran": kode, "alasan": "urutan pakar tidak ada"})
            continue
        alasan = _alasan_dilewati(urut, pakar[kode])
        if alasan:
            dilewati.append({"restoran": kode, "alasan": alasan})
            continue
        praktisi, akademisi = list(pakar[kode]["praktisi"]), list(pakar[kode]["akademisi"])
        gabungan[kode] = urutan_gabungan(praktisi, akademisi)
        rho_per_pakar[kode] = {"praktisi": _rho(list(urut), praktisi),
                               "akademisi": _rho(list(urut), akademisi)}
        w_per_restoran[kode] = kendall_w_dua(praktisi, akademisi)
    for kode in pakar:
        if kode not in sistem:
            dilewati.append({"restoran": kode, "alasan": "restoran tidak ada pada hasil sistem"})

    dinilai = {k: sistem[k] for k in gabungan}
    rho = spearman_per_restaurant(dinilai, gabungan)
    rho_volume = spearman_per_restaurant({k: volume[k] for k in gabungan if k in volume},
                                         gabungan)
    bertanda = sorted(k for k, w in w_per_restoran.items() if w is not None and w < AMBANG_W)
    return {
        "rho_per_restoran": rho,
        "rho_per_pakar": rho_per_pakar,
        "w_per_restoran": w_per_restoran,
        "restoran_bertanda": bertanda,
        "urutan_gabungan": gabungan,
        "uji_median": uji_tanda(rho.values(), threshold, alpha),
        "uji_median_tanpa_bertanda": uji_tanda(
            [r for k, r in rho.items() if k not in bertanda], threshold, alpha),
        "rho_volume_per_restoran": rho_volume,
        "uji_pembanding": uji_tanda_berpasangan(rho, rho_volume, alpha),
        "kesesuaian_peringkat_1": top1_agreement(dinilai, gabungan),
        "peringkat_sistem": {k: list(v) for k, v in sistem.items()},
        "restoran_dilewati": dilewati,
    }

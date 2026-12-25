"""Mutu pengujian: cakupan baris per lapis dan skor mutasi (KNF-03, KNF-04).

Ambang ditetapkan sebelum pengukuran (proposal subbab 3.1.6): cakupan baris
≥ 80% pada setiap lapis Python (lapis 1–4 dan API 5a), dan skor mutasi ≥ 70%
pada lapis praproses dan modul keputusan, dengan mutan ekuivalen dikeluarkan.
"""

from __future__ import annotations

from collections.abc import Mapping

AMBANG_CAKUPAN = 80.0
AMBANG_MUTASI = 70.0

LAPIS: dict[str, str] = {
    "L1": "rra/io_layer/",
    "L2": "rra/preprocess/",
    "L3": "rra/models/",
    "L4": "rra/decision/",
    "5a": "rra/api/",
}

#: Status mutmut yang berarti mutan terdeteksi oleh pengujian.
_TERBUNUH = frozenset({"killed", "timeout", "segfault", "suspicious"})
#: Status mutmut yang berarti mutan lolos dari pengujian.
_BERTAHAN = frozenset({"survived", "no tests"})


def ringkas_cakupan(coverage_json: Mapping) -> dict:
    """Ringkas keluaran ``coverage json`` menjadi persen baris per lapis."""
    hitung = {kode: [0, 0] for kode in LAPIS}
    for path, data in coverage_json.get("files", {}).items():
        path = str(path).replace("\\", "/")
        for kode, prefiks in LAPIS.items():
            if prefiks in path:
                hitung[kode][0] += int(data["summary"]["covered_lines"])
                hitung[kode][1] += int(data["summary"]["num_statements"])
    per_lapis = {kode: (round(100.0 * c / t, 2) if t else None) for kode, (c, t) in hitung.items()}
    lulus = all(v is not None and v >= AMBANG_CAKUPAN for v in per_lapis.values())
    return {"per_lapis": per_lapis, "ambang": AMBANG_CAKUPAN, "lulus": lulus,
            "hasil": "lulus" if lulus else "gagal"}


def skor_mutasi(status: Mapping[str, str], ekuivalen: set[str]) -> dict:
    """Skor mutasi = terbunuh / (terbunuh + bertahan bukan ekuivalen) × 100.

    Mutan yang belum diperiksa atau dilewati tidak masuk penyebut.
    """
    terbunuh = sorted(k for k, v in status.items() if v in _TERBUNUH)
    lolos = sorted(k for k, v in status.items() if v in _BERTAHAN)
    eq = [k for k in lolos if k in ekuivalen]
    bertahan = [k for k in lolos if k not in ekuivalen]
    total = len(terbunuh) + len(bertahan)
    skor = round(100.0 * len(terbunuh) / total, 2) if total else None
    lulus = skor is not None and skor >= AMBANG_MUTASI
    return {"skor": skor, "terbunuh": len(terbunuh), "total": total, "ekuivalen": len(eq),
            "bertahan": bertahan, "ambang": AMBANG_MUTASI, "lulus": lulus,
            "hasil": "lulus" if lulus else "gagal"}

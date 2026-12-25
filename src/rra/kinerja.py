"""Bantuan pengukuran kinerja non-fungsional (N-01, proposal Tabel 3.4).

Tabel 3.4 menetapkan benchmark lima ulangan dengan **cache dibersihkan
antar-ulangan**, agar ulangan berikutnya tidak lebih cepat hanya karena
memakai sisa hasil ulangan sebelumnya. Setiap ulangan sudah membangun ulang
``Pipeline`` dan komponen model; fungsi di sini menambah pembersihan cache
di dalam proses: seluruh cache ``functools`` pada modul ``rra`` dan
pengumpulan sampah Python.
"""

from __future__ import annotations

import gc
import os
import platform
import sqlite3
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

CARA_PEMBERSIHAN = ("Pipeline dan model dibangun ulang; cache functools modul rra "
                    "dikosongkan dan gc.collect() dijalankan sebelum setiap ulangan")


def bersihkan_cache() -> int:
    """Kosongkan cache ``functools`` pada modul ``rra`` lalu jalankan ``gc.collect()``.

    Mengembalikan banyaknya fungsi bercache yang dikosongkan.
    """
    dikosongkan = 0
    for nama, modul in list(sys.modules.items()):
        if not (nama == "rra" or nama.startswith("rra.")) or modul is None:
            continue
        for objek in list(vars(modul).values()):
            kosongkan = getattr(objek, "cache_clear", None)
            if callable(kosongkan):
                kosongkan()
                dikosongkan += 1
    gc.collect()
    return dikosongkan


#: Pustaka pada Tabel 3.6 yang versinya dicatat bersama hasil pengukuran.
PUSTAKA = ("numpy", "pandas", "scipy", "scikit-learn", "fastapi", "uvicorn", "pytest",
           "pytest-cov", "mutmut", "playwright")


def _versi(paket: str) -> str | None:
    try:
        return metadata.version(paket)
    except metadata.PackageNotFoundError:
        return None


def _baris_berawalan(berkas: str, awalan: str) -> str | None:
    path = Path(berkas)
    if not path.exists():
        return None
    for baris in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if baris.startswith(awalan):
            return baris.split(":", 1)[1].strip()
    return None


def lingkungan() -> dict[str, Any]:
    """Spesifikasi perangkat dan versi yang terpasang (proposal subbab 3.1.6 dan 3.3).

    Nilai yang tidak dapat dibaca pada suatu sistem operasi ditulis ``None``.
    """
    memori = _baris_berawalan("/proc/meminfo", "MemTotal")
    try:
        sistem = platform.freedesktop_os_release().get("PRETTY_NAME")
    except OSError:
        sistem = None
    return {
        "prosesor": _baris_berawalan("/proc/cpuinfo", "model name") or platform.processor() or None,
        "thread": os.cpu_count(),
        "memori_gb": round(int(memori.split()[0]) / 1024 ** 2, 1) if memori else None,
        "sistem_operasi": sistem or platform.platform(),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "pustaka": {paket: _versi(paket) for paket in PUSTAKA},
    }

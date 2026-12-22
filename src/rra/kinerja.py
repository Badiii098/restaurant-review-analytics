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
import sys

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

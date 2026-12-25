"""Keluaran teks yang aman di semua sistem operasi.

Di Windows, keluaran yang dialihkan ke berkas atau dibaca proses lain memakai
pengodean cp1252, yang tidak mengenal simbol seperti "→", "κ", dan "ρ". Skrip dan
CLI memanggil :func:`pakai_utf8` lebih dahulu agar tidak berhenti karena simbol itu.
"""

from __future__ import annotations

import sys


def pakai_utf8() -> None:
    """Atur ``stdout`` dan ``stderr`` ke UTF-8 bila belum."""
    for aliran in (sys.stdout, sys.stderr):
        atur = getattr(aliran, "reconfigure", None)
        if atur is not None and (aliran.encoding or "").lower().replace("-", "") != "utf8":
            atur(encoding="utf-8")

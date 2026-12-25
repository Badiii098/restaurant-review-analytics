"""Tabel aturan rekomendasi tindakan.

Aturan disusun peneliti dari cakupan aspek pada proposal subbab 2.2 dan
disimpan sebagai berkas aturan yang dapat dibaca manusia
(``config/aturan_rekomendasi.yaml``), sehingga pengelola restoran maupun
penguji dapat memeriksa dasar setiap rekomendasi tanpa membaca kode.

Tabel ini sengaja **tidak** dihasilkan oleh model. Rekomendasi tindakan
adalah pengetahuan domain, bukan pola statistik; menyerahkannya kepada
model akan membuat sistem sulit dipertanggungjawabkan.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import yaml

#: Berkas aturan yang dapat dibaca (proposal subbab 2.7).
BERKAS_ATURAN = Path(__file__).resolve().parents[3] / "config" / "aturan_rekomendasi.yaml"


def muat_aturan(path: Path = BERKAS_ATURAN) -> tuple[
        dict[str, list[tuple[tuple[str, ...], str]]], dict[str, str]]:
    """Baca aturan rekomendasi dan tindakan cadangan dari berkas YAML."""
    isi = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    aturan = {
        str(aspek): [(tuple(str(k) for k in r["kata_kunci"]), str(r["tindakan"])) for r in daftar]
        for aspek, daftar in (isi.get("aturan") or {}).items()
    }
    return aturan, {str(k): str(v) for k, v in (isi.get("cadangan") or {}).items()}


#: Untuk setiap aspek: daftar (kata kunci, tindakan) yang diperiksa berurutan.
#: Tindakan cadangan bila tidak ada kata kunci yang cocok.
RULES, FALLBACK = muat_aturan()


def recommend_action(aspect: str, phrase: str) -> str:
    """Tentukan tindakan perbaikan untuk sebuah aspek dan frasa keluhan."""
    # Frasa ditampilkan dengan spasi ("tidak enak"), sedangkan kata kunci pada berkas
    # aturan memakai garis bawah ("tidak_enak"); keduanya disamakan sebelum dicocokkan.
    text = f" {phrase.lower().replace('_', ' ')} "
    for keywords, action in RULES.get(aspect, []):
        for keyword in (k.replace("_", " ") for k in keywords):
            if f" {keyword} " in text or keyword in text:
                return action
    return FALLBACK.get(
        aspect, "Meninjau aspek ini bersama pengelola dan menyusun rencana perbaikan."
    )


def rules_for(aspect: str) -> Sequence[tuple[tuple[str, ...], str]]:
    """Kembalikan seluruh aturan pada satu aspek (untuk ditampilkan/diaudit)."""
    return RULES.get(aspect, [])

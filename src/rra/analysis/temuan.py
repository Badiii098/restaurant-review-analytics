"""Angka data yang dijanjikan proposal untuk dilaporkan pada Bab IV.

* Subbab 1.1: proporsi keluhan per aspek pada ulasan berbintang 3-5, dihitung
  dari data berlabel.
* Subbab 2.7: korelasi komponen Volume dan Keragaman (nilai mentah), karena
  keduanya cenderung berkorelasi.
* Subbab 3.1.3: ulasan tanpa aspek dicatat pada tahap anotasi dan klasifikasi.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import pandas as pd
from scipy.stats import spearmanr

from rra.contracts import ASPECTS


def _spearman(x: Sequence[float], y: Sequence[float]) -> float | None:
    if len(x) < 3 or len(set(x)) < 2 or len(set(y)) < 2:
        return None
    rho = float(spearmanr(x, y).statistic)
    return None if rho != rho else round(rho, 4)


def korelasi_volume_keragaman(baris: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Korelasi Spearman (rho) antara Volume mentah (jumlah ulasan negatif) dan Keragaman mentah
    (jumlah frasa unik), gabungan seluruh pasangan restoran-aspek dan per restoran."""
    baris = list(baris)
    per: dict[str, list[Mapping[str, Any]]] = {}
    for b in baris:
        per.setdefault(str(b.get("restaurant", "")), []).append(b)

    def rho(isi: list[Mapping[str, Any]]) -> float | None:
        return _spearman([float(b["n_negative"]) for b in isi], [float(b["n_phrases"]) for b in isi])

    return {"metode": "rho Spearman, nilai mentah: n_negative (Volume) vs n_phrases (Keragaman)",
            "n_pasangan": len(baris), "gabungan": rho(baris),
            "per_restoran": {nama: rho(isi) for nama, isi in sorted(per.items())}}


def tanpa_aspek_klasifikasi(prediksi: Sequence[Any]) -> dict[str, Any]:
    """Ulasan yang tidak memperoleh aspek apa pun dari komponen model."""
    n = len(prediksi)
    kosong = sum(1 for p in prediksi if not list(p.items))
    return {"n_ulasan": n, "tanpa_aspek": kosong, "proporsi": round(kosong / n, 4) if n else None}


def tanpa_aspek_anotasi(anotasi: pd.DataFrame) -> dict[str, Any]:
    """Ulasan pada berkas anotasi peneliti yang tidak diberi baris aspek mana pun."""
    aspek = anotasi["aspect"].fillna("").astype(str).str.strip()
    semua = set(anotasi["review_id"].astype(str))
    beraspek = set(anotasi.loc[aspek != "", "review_id"].astype(str))
    n = len(semua)
    kosong = len(semua - beraspek)
    return {"n_ulasan": n, "tanpa_aspek": kosong, "proporsi": round(kosong / n, 4) if n else None}


def keluhan_bintang_3_5(label: pd.DataFrame, ulasan: pd.DataFrame) -> dict[str, Any]:
    """Keluhan per aspek pada ulasan berbintang 3-5 (data berlabel, subbab 1.1)."""
    rating = dict(zip(ulasan["review_id"].astype(str), pd.to_numeric(ulasan["rating"], errors="coerce"), strict=True))
    data = label.assign(review_id=label["review_id"].astype(str),
                        aspect=label["aspect"].astype(str).str.strip().str.lower(),
                        sentiment=label["sentiment"].astype(str).str.strip().str.lower())
    data = data[data["review_id"].map(lambda r: rating.get(r) == rating.get(r))]   # rating diketahui
    data = data.assign(rating=data["review_id"].map(rating))
    tinggi = data[data["rating"] >= 3]
    negatif = data[data["sentiment"] == "negatif"]
    ulasan_tinggi = tinggi["review_id"].nunique()
    berkeluhan = tinggi.loc[tinggi["sentiment"] == "negatif", "review_id"].nunique()
    per_aspek = {}
    for aspek in ASPECTS:
        neg = negatif[negatif["aspect"] == aspek]
        dari_tinggi = int((neg["rating"] >= 3).sum())
        per_aspek[aspek] = {"label_negatif": len(neg), "dari_bintang_3_5": dari_tinggi,
                            "proporsi": round(dari_tinggi / len(neg), 4) if len(neg) else None}
    return {"ulasan_berlabel_bintang_3_5": ulasan_tinggi,
            "yang_memuat_keluhan": berkeluhan,
            "proporsi": round(berkeluhan / ulasan_tinggi, 4) if ulasan_tinggi else None,
            "per_aspek": per_aspek}

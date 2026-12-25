"""Pemeriksaan leksikon keluhan terhadap data berlabel (proposal subbab 2.4).

Leksikon hanya menyaring klausa bernada keluhan sebagai bahan frasa keluhan.
Untuk setiap pasangan (ulasan, aspek) berlabel, modul ini memeriksa apakah
klausa yang membahas aspek itu dinilai sebagai keluhan. Hasilnya dilaporkan apa
adanya; leksikon tidak diuji sebagai hipotesis.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from rra.contracts import TrainingExample
from rra.decision.polarity import is_complaint_clause
from rra.preprocess.resources import aspek_klausa


def periksa_leksikon(contoh: Sequence[TrainingExample], klausa: Mapping[str, Sequence[str]],
                     *, n_terlewat: int = 20) -> dict[str, Any]:
    """Proporsi label negatif yang tertangkap dan label positif yang salah tertangkap.

    Pasangan yang tidak memiliki klausa penanda aspek dihitung terpisah karena
    leksikon memang tidak mendapat bahan dari pasangan itu.
    """
    hitung = {"negatif": [0, 0], "positif": [0, 0]}
    tanpa_klausa = 0
    terlewat: Counter[str] = Counter()
    for e in contoh:
        for aspek, sentimen in e.sentiments.items():
            if sentimen not in hitung:
                continue
            bahan = [k for k in klausa.get(e.review_id, ()) if aspek in aspek_klausa(k)]
            if not bahan:
                tanpa_klausa += 1
                continue
            keluhan = any(is_complaint_clause(k) for k in bahan)
            hitung[sentimen][0] += keluhan
            hitung[sentimen][1] += 1
            if sentimen == "negatif" and not keluhan:
                terlewat.update(bahan)

    def proporsi(kunci: str) -> float | None:
        kena, total = hitung[kunci]
        return round(kena / total, 4) if total else None

    return {"label_negatif": hitung["negatif"][1], "negatif_tertangkap": proporsi("negatif"),
            "label_positif": hitung["positif"][1], "positif_salah_tertangkap": proporsi("positif"),
            "tanpa_klausa_penanda": tanpa_klausa,
            "klausa_terlewat": [k for k, _ in terlewat.most_common(n_terlewat)]}

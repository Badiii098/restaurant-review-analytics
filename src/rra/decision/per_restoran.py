"""Keputusan per restoran: modul keputusan yang sama dijalankan pada ulasan setiap restoran.

Validasi pakar (RM3) membandingkan urutan lima aspek **per restoran**, dan
pemilik restoran hanya membutuhkan urutan restorannya sendiri. Karena itu
skor prioritas dihitung ulang pada subset ulasan setiap restoran memakai
:class:`~rra.decision.module.DecisionModule` yang sama dengan hasil gabungan:
Volume dan Keragaman dinormalisasi min–max di dalam restoran itu, Keparahan
tetap rata-rata keparahan ulasan negatif, dan bobot tidak berubah.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from rra.contracts import Prediction, RawReview
from rra.decision.module import DecisionModule, DecisionOutput


def keputusan_per_restoran(
    module: DecisionModule,
    reviews: Sequence[RawReview],
    predictions: Sequence[Prediction],
    *,
    clean_text: Mapping[str, str],
    clauses: Mapping[str, Sequence[str]] | None = None,
    model_name: str = "",
) -> dict[str, DecisionOutput]:
    """Satu :class:`DecisionOutput` per nilai ``restaurant`` (urut nama).

    Ulasan tanpa ``restaurant`` hanya ikut pada hasil gabungan.
    """
    prediksi = {p.review_id: p for p in predictions}
    kelompok: dict[str, list[RawReview]] = {}
    for review in reviews:
        if review.restaurant and review.review_id in prediksi:
            kelompok.setdefault(review.restaurant, []).append(review)
    hasil: dict[str, DecisionOutput] = {}
    for nama in sorted(kelompok):
        ulasan = kelompok[nama]
        ids = [r.review_id for r in ulasan]
        hasil[nama] = module.run(
            ulasan, [prediksi[i] for i in ids],
            clean_text={i: clean_text.get(i, "") for i in ids},
            clauses={i: clauses[i] for i in ids if i in clauses} if clauses else None,
            model_name=model_name,
        )
    return hasil

#!/usr/bin/env python3
"""Gambar pengganti untuk ralat proposal final (docs/proposal/RALAT-PROPOSAL.md).

Gambar 3.2 dan 3.3 dihitung dari data yang benar-benar terkumpul. Gambar 3.10
digambar ulang dengan label uji kesesuaian pakar yang benar (uji tanda).

Angka dibaca dari ``data/raw/reviews.csv`` (keluaran ``siapkan_ulasan.py``,
yaitu target = min(tersedia, 625) per restoran) dan ``config/restaurants.csv``,
sehingga gambar, Tabel 3.1, dan data proyek tidak dapat berbeda angka.

Contoh::

    python scripts/proposal/gambar_ralat.py --out docs/proposal/gambar
"""

# ruff: noqa: RUF001  -- tanda khusus (en dash, minus, kali, rho) memang harus tampil pada gambar naskah
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
BATAS = 625
URUTAN_KOTA = ("Jakarta Pusat", "Jakarta Selatan", "Jakarta Utara", "Bekasi")
GELAP, TERANG = "#595959", "#A6A6A6"

plt.rcParams.update({"font.family": "serif",
                     "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
                     "font.size": 10})


def angka(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def data_sampel(root: Path) -> list[dict]:
    """Restoran sampel=1 beserta jumlah ulasan terkumpul, urut kode."""
    with (root / "config" / "restaurants.csv").open(encoding="utf-8", newline="") as h:
        sampel = [r for r in csv.DictReader(h) if r.get("sampel") == "1"]
    jumlah = pd.read_csv(root / "data" / "raw" / "reviews.csv")["restaurant"].value_counts()
    return [{"kode": r["kode"], "nama": r["nama"], "kota": r["kota"],
             "terkumpul": int(jumlah.get(r["nama"], 0))} for r in sorted(sampel, key=lambda r: r["kode"])]


def gambar_3_2(data: list[dict], target: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.3, 3.0))
    kode = [d["kode"] for d in data]
    nilai = [d["terkumpul"] for d in data]
    ax.bar(kode, nilai, color=GELAP, width=0.8)
    for i, v in enumerate(nilai):
        ax.text(i, v + 8, angka(v), ha="center", va="bottom", fontsize=8)
    ax.axhline(BATAS, color="#333333", ls="--", lw=0.9)
    ax.text(len(kode) - 0.5, BATAS + 10, f"batas atas {BATAS}", ha="right", va="bottom", fontsize=8)
    ax.set_ylim(0, 700)
    ax.set_xlabel("Kode restoran")
    ax.set_ylabel("Ulasan berteks terkumpul")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(target, dpi=300)
    plt.close(fig)


def gambar_3_3(data: list[dict], target: Path) -> None:
    kota = [k for k in URUTAN_KOTA if any(d["kota"] == k for d in data)]
    kota += sorted({d["kota"] for d in data} - set(kota))
    n_resto = [sum(1 for d in data if d["kota"] == k) for k in kota]
    n_ulasan = [sum(d["terkumpul"] for d in data if d["kota"] == k) for k in kota]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.3, 2.4), sharey=True)
    for ax, nilai, warna, label in ((a1, n_resto, GELAP, "Jumlah restoran"),
                                    (a2, n_ulasan, TERANG, "Ulasan terkumpul")):
        y = list(range(len(kota)))
        ax.barh(y, nilai, color=warna, height=0.6)
        geser = max(nilai) * 0.015
        for i, v in enumerate(nilai):
            ax.text(v + geser, i, angka(v), va="center", fontsize=8)
        ax.set_xlim(0, max(nilai) * 1.18)
        ax.set_xlabel(label, fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    a1.set_yticks(range(len(kota)), kota)
    a1.invert_yaxis()
    fig.tight_layout()
    fig.savefig(target, dpi=300)
    plt.close(fig)


def _kotak(ax, x: float, y: float, w: float, h: float, teks: str, isi: str = "#FFFFFF") -> None:
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=isi, ec="#333333", lw=0.8))
    ax.text(x, y, teks, ha="center", va="center", fontsize=8.5, linespacing=1.25)


def _panah(ax, x1: float, y1: float, x2: float, y2: float) -> None:
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops={"arrowstyle": "-|>", "color": "#333333", "lw": 0.8, "mutation_scale": 9})


def gambar_3_10(_data: list[dict], target: Path) -> None:
    """Komponen skor prioritas aspek; uji pakar memakai uji tanda (bukan Wilcoxon)."""
    fig, ax = plt.subplots(figsize=(6.3, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    atas = 5.2
    komponen = ((1.7, "Volume\njumlah ulasan negatif per aspek\n(min–max)"),
                (5.0, "Keparahan\nrerata (5 − rating) / 4\npada ulasan negatif"),
                (8.3, "Keragaman\njumlah frasa keluhan unik\n(min–max)"))
    for x, teks in komponen:
        _kotak(ax, x, atas, 3.0, 1.0, teks)
        _panah(ax, x, atas - 0.5, 5.0 + (x - 5.0) * 0.35, 3.85)
    _kotak(ax, 5.0, 3.45, 6.2, 0.8,
           "Prioritas = 0,4·Volume + 0,4·Keparahan + 0,2·Keragaman\nditampilkan × 100 (skala 0–100)", "#E8EFEB")
    _panah(ax, 5.0, 3.05, 5.0, 2.45)
    _kotak(ax, 5.0, 2.1, 3.6, 0.7, "Peringkat aspek per restoran\n+ komponen tersimpan untuk audit")
    _kotak(ax, 3.2, 0.6, 2.4, 0.7, "Uji sensitivitas\nbobot ±10%")
    _kotak(ax, 6.8, 0.6, 2.8, 0.7, "Uji kesesuaian pakar\n(ρ Spearman, uji tanda)")
    _panah(ax, 4.4, 1.75, 3.4, 0.95)
    _panah(ax, 5.6, 1.75, 6.6, 0.95)
    fig.tight_layout()
    fig.savefig(target, dpi=300)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "docs" / "proposal" / "gambar"))
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    data = data_sampel(Path(args.root))
    for nama, fungsi in (("Gambar 3.2 - Ulasan terkumpul per restoran sampel.png", gambar_3_2),
                         ("Gambar 3.3 - Sebaran restoran sampel per kota.png", gambar_3_3),
                         ("Gambar 3.10 - Komponen skor prioritas aspek.png", gambar_3_10)):
        fungsi(data, out / nama)
        print("Ditulis:", out / nama)
    total = sum(d["terkumpul"] for d in data)
    print(f"Total {len(data)} restoran: {angka(total)} ulasan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

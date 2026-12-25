"""Catatan iterasi prototipe (SDLC Prototipe, iterasi 1–2) dan selisih Macro-F1."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rra.iterations import bandingkan, muat_iterasi, simpan_iterasi

pytestmark = pytest.mark.kasus("U-11")

LAPORAN = {
    "summary": {"aspect_macro_f1_mean": 0.71, "aspect_macro_f1_std": 0.02,
                "sentiment_macro_f1_mean": 0.64, "sentiment_macro_f1_std": 0.03},
    "per_fold": [{"fold": 1, "aspect": {"macro_f1": 0.7, "per_aspect": {"makanan": {"f1": 0.8}}},
                  "sentiment": {"macro_f1": 0.63}}],
}


def test_simpan_lalu_muat(tmp_path: Path) -> None:
    berkas = simpan_iterasi(LAPORAN, 1, "awal", tmp_path, data_contoh=True, commit="abc1234")
    assert berkas.name == "iterasi-1.json"
    isi = json.loads(berkas.read_text(encoding="utf-8"))
    assert isi["nomor"] == 1 and isi["data_contoh"] is True and isi["commit"] == "abc1234"
    assert isi["catatan"] == "awal"
    assert isi["sumber_label"] == "final" and isi["n_label"] is None
    assert isi["ringkasan"]["aspect_macro_f1_mean"] == 0.71
    assert [i["nomor"] for i in muat_iterasi(tmp_path)] == [1]


def test_muat_urut_nomor_dan_folder_kosong(tmp_path: Path) -> None:
    assert muat_iterasi(tmp_path / "tidak-ada") == []
    simpan_iterasi(LAPORAN, 2, "perbaikan", tmp_path, data_contoh=False, commit=None)
    simpan_iterasi(LAPORAN, 1, "awal", tmp_path, data_contoh=False, commit=None)
    assert [i["nomor"] for i in muat_iterasi(tmp_path)] == [1, 2]


def test_bandingkan_selisih_empat_desimal() -> None:
    a = {"ringkasan": {"aspect_macro_f1_mean": 0.71, "sentiment_macro_f1_mean": 0.64}}
    b = {"ringkasan": {"aspect_macro_f1_mean": 0.7456, "sentiment_macro_f1_mean": 0.6}}
    assert bandingkan(a, b) == {"aspek_macro_f1": 0.0356, "sentimen_macro_f1": -0.04}


def test_nomor_iterasi_harus_positif(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        simpan_iterasi(LAPORAN, 0, "", tmp_path, data_contoh=True, commit=None)


def test_cli_evaluate_menulis_iterasi(tmp_path: Path) -> None:
    import os
    import shutil
    import subprocess
    import sys

    root_repo = Path(__file__).resolve().parents[1]
    shutil.copytree(root_repo / "config", tmp_path / "config")
    env = dict(os.environ, PYTHONPATH=str(root_repo / "src"))
    perintah = [sys.executable, "-m", "rra.cli", "--root", str(tmp_path)]
    subprocess.run([*perintah, "sample-data", "--n", "200"], env=env, check=True,
                   capture_output=True, timeout=600)
    hasil = subprocess.run([*perintah, "evaluate", "--folds", "2", "--iterasi", "1",
                            "--catatan", "prototipe awal"],
                           env=env, capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert hasil.returncode == 0, hasil.stderr
    isi = json.loads((tmp_path / "reports" / "iterasi" / "iterasi-1.json").read_text(encoding="utf-8"))
    assert isi["data_contoh"] is True
    assert isi["catatan"] == "prototipe awal"
    assert set(isi["per_aspek_f1"]) == {"makanan", "pelayanan", "harga", "suasana", "fasilitas"}


def test_alur_anotasi_proposal_dari_templat_sampai_label(tmp_path: Path) -> None:
    """Proposal 3.1.4: 500 ulasan peneliti (100 pilot) + 100 anotator kedua → κ → labels.csv."""
    import os
    import subprocess
    import sys

    import pandas as pd

    from conftest import make_project

    root_repo = Path(__file__).resolve().parents[1]
    root = make_project(tmp_path, n_reviews=700)
    env = dict(os.environ, PYTHONPATH=str(root_repo / "src"))
    skrip = root_repo / "scripts"
    referensi = root / "data" / "reference"

    def jalankan(*perintah: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, *perintah], env=env, capture_output=True,
                              text=True, encoding="utf-8", timeout=900)

    hasil = jalankan(str(skrip / "make_annotation_template.py"), "--root", str(root))
    assert hasil.returncode == 0, hasil.stderr
    satu = pd.read_csv(referensi / "anotator_1.csv", dtype=str)
    dua = pd.read_csv(referensi / "anotator_2.csv", dtype=str)
    assert len(satu) == 500 and satu["review_id"].is_unique
    assert (satu["pilot"] == "1").sum() == 100
    assert len(dua) == 100 and set(dua["review_id"]) <= set(satu["review_id"])
    ulasan = pd.read_csv(root / "data" / "raw" / "reviews.csv", dtype=str)
    proporsi = ulasan["restaurant"].value_counts(normalize=True)
    assert (satu["restaurant"].value_counts() - proporsi * 500).abs().max() <= 1
    # berkas kerja yang sudah ada tidak boleh tertimpa
    assert jalankan(str(skrip / "make_annotation_template.py"), "--root", str(root)).returncode == 1

    # isi dengan label sintetis; anotator kedua berbeda pada satu pasangan
    sintetis = pd.read_csv(referensi / "labels.csv", dtype=str)
    isi_1 = satu[["review_id", "pilot", "text"]].merge(
        sintetis[["review_id", "aspect", "sentiment"]], on="review_id", how="left").fillna("")
    isi_2 = dua[["review_id", "text"]].merge(
        sintetis[["review_id", "aspect", "sentiment"]], on="review_id", how="left").fillna("")
    ubah = isi_2.index[isi_2["aspect"] != ""][0]
    isi_2.loc[ubah, "sentiment"] = "netral" if isi_2.loc[ubah, "sentiment"] != "netral" else "positif"
    isi_1.to_csv(referensi / "anotator_1.csv", index=False)
    isi_2.to_csv(referensi / "anotator_2.csv", index=False)

    hasil = jalankan(str(skrip / "compute_kappa.py"), "--first", str(referensi / "anotator_1.csv"),
                     "--second", str(referensi / "anotator_2.csv"),
                     "--out", str(root / "reports" / "kappa.json"))
    assert hasil.returncode == 0, hasil.stderr
    kappa = json.loads((root / "reports" / "kappa.json").read_text(encoding="utf-8"))
    assert kappa["n_ulasan"] == 100 and kappa["keseluruhan"]["n"] == 500

    hasil = jalankan(str(skrip / "pilot_sebaran.py"), "--root", str(root))
    assert hasil.returncode == 0, hasil.stderr
    pilot = json.loads((root / "reports" / "pilot_sebaran.json").read_text(encoding="utf-8"))
    assert pilot["n_pilot"] == 100 and pilot["n_total"] == 500

    hasil = jalankan(str(skrip / "merge_labels.py"), "--root", str(root))
    assert hasil.returncode == 0, hasil.stderr
    label = pd.read_csv(referensi / "labels.csv", dtype=str)
    assert set(label["review_id"]) <= set(satu["review_id"])          # hanya label peneliti
    pertentangan = pd.read_csv(referensi / "pertentangan.csv", dtype=str)
    assert len(pertentangan) == 1

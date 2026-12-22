"""Kesepakatan antar-anotator (κ Cohen) sebagai modul inti."""

from __future__ import annotations

import pytest

import importlib.util
from pathlib import Path

import pandas as pd

from rra.analysis import agreement

pytestmark = pytest.mark.kasus("U-10")

ROOT = Path(__file__).resolve().parents[1]


def test_kappa_sempurna() -> None:
    seri = pd.Series(["positif", "negatif", "netral", "negatif"])
    assert agreement.cohen_kappa(seri, seri.copy()) == 1.0


def test_kappa_kebetulan() -> None:
    a = pd.Series(["a", "a", "b", "b"])
    b = pd.Series(["a", "b", "a", "b"])
    assert agreement.cohen_kappa(a, b) == 0.0


def _tulis(path: Path, baris: list[tuple[str, str, str]]) -> Path:
    pd.DataFrame(baris, columns=["review_id", "aspect", "sentiment"]).to_csv(path, index=False)
    return path


def test_kappa_empat_kategori_keseluruhan_dan_per_aspek(tmp_path: Path) -> None:
    """Proposal 3.1.4: empat kategori per (ulasan, aspek), keseluruhan dan per aspek."""
    satu = _tulis(tmp_path / "a1.csv", [("r1", "makanan", "positif"), ("r2", "harga", "negatif"),
                                         ("r3", "pelayanan", "negatif"), ("r5", "", "")])
    dua = _tulis(tmp_path / "a2.csv", [("r1", "makanan", "positif"), ("r2", "harga", "netral"),
                                        ("r4", "suasana", "netral"), ("r5", "fasilitas", "negatif")])
    hasil = agreement.ringkas_kappa(satu, dua)
    # r1, r2, r5 ada di kedua berkas; r5 tanpa aspek pada anotator 1 tetap dihitung
    assert hasil["n_ulasan"] == 3
    assert hasil["keseluruhan"]["n"] == 15
    assert set(hasil["per_aspek"]) == {"makanan", "pelayanan", "harga", "suasana", "fasilitas"}
    assert hasil["per_aspek"]["makanan"]["kappa"] == 1.0
    assert hasil["per_aspek"]["harga"]["kesepakatan_teramati"] == pytest.approx(2 / 3, abs=1e-4)
    assert hasil["keseluruhan"]["kesepakatan_teramati"] == pytest.approx(13 / 15, abs=1e-4)
    assert hasil["kategori"] == ["tidak dibahas", "positif", "negatif", "netral"]


def test_label_tidak_sah_ditolak(tmp_path: Path) -> None:
    satu = _tulis(tmp_path / "a1.csv", [("r1", "makanan", "bagus")])
    dua = _tulis(tmp_path / "a2.csv", [("r1", "makanan", "positif")])
    with pytest.raises(ValueError):
        agreement.ringkas_kappa(satu, dua)


def test_tafsiran_landis_koch() -> None:
    assert agreement.interpret(0.61) == "substansial"
    assert agreement.interpret(0.60) == "sedang"
    assert agreement.interpret(0.85) == "hampir sempurna"
    assert agreement.interpret(-0.1) == "buruk"


def test_skrip_dan_modul_sama() -> None:
    spec = importlib.util.spec_from_file_location("compute_kappa", ROOT / "scripts" / "compute_kappa.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    assert modul.ringkas_kappa is agreement.ringkas_kappa


# --- Pilot sebaran kelas (proposal 3.1.4) -------------------------------------
from rra.analysis import pilot  # noqa: E402


def test_pilot_proyeksi_dan_kelas_kurang() -> None:
    label = pd.DataFrame(
        [("r1", "makanan", "positif")] * 30 + [("r2", "makanan", "negatif")] * 3
        + [("r3", "fasilitas", "negatif")] * 5, columns=["review_id", "aspect", "sentiment"])
    hasil = pilot.ringkas_pilot(label, n_pilot=100)
    assert hasil["proyeksi"]["makanan"]["positif"] == 150.0
    assert hasil["proyeksi"]["makanan"]["negatif"] == 15.0      # 3 x 5 < 20
    assert hasil["proyeksi"]["fasilitas"]["negatif"] == 25.0
    kurang = {(k["aspek"], k["sentimen"]) for k in hasil["kelas_kurang"]}
    assert ("makanan", "negatif") in kurang and ("fasilitas", "negatif") not in kurang
    assert hasil["perlu_tambahan"] is True


def test_tambahan_purposive_bintang_1_3_berpenanda_aspek_maks_100() -> None:
    ulasan = pd.DataFrame(
        [(f"a{i}", "R", "parkirnya susah banget", 2) for i in range(80)]
        + [(f"b{i}", "R", "makanannya hambar", 1) for i in range(80)]
        + [(f"c{i}", "R", "parkirnya susah", 5) for i in range(30)]          # bintang 5: bukan kandidat
        + [("sudah", "R", "parkir sempit", 1)],                               # sudah berlabel
        columns=["review_id", "restaurant", "text", "rating"])
    hasil = pilot.pilih_tambahan(ulasan, ["fasilitas", "makanan"], ["sudah"], seed=42)
    assert len(hasil) == 100 and hasil["review_id"].is_unique
    assert not hasil["review_id"].str.startswith("c").any() and "sudah" not in set(hasil["review_id"])
    assert hasil.groupby("aspek_sasaran").size().to_dict() == {"fasilitas": 50, "makanan": 50}

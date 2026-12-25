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
import subprocess
import sys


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


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
AKAR = Path(__file__).resolve().parents[1]


def _tulis_anotasi(akar: Path) -> Path:
    ref = akar / "data" / "reference"
    ref.mkdir(parents=True)
    (akar / "config").mkdir()
    (akar / "config" / "default.yaml").write_text(
        (AKAR / "config" / "default.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    pd.DataFrame([
        {"review_id": "u1", "text": "makanan enak", "aspect": "makanan", "sentiment": "positif"},
        {"review_id": "u2", "text": "pertama kali ke sini", "aspect": "", "sentiment": ""},
    ]).to_csv(ref / "anotator_1.csv", index=False)
    return ref / "labels.csv"


def _gabung(akar: Path, *opsi: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(AKAR / "scripts" / "merge_labels.py"),
                           "--root", str(akar), *opsi], capture_output=True, text=True,
                          encoding="utf-8", check=False)


@pytest.mark.kasus("U-10")
def test_merge_labels_lengkap_menyimpan_ulasan_tanpa_aspek(tmp_path: Path) -> None:
    from rra.io_layer.loader import load_training_examples

    label = _tulis_anotasi(tmp_path)
    assert _gabung(tmp_path, "--lengkap").returncode == 0
    contoh = {e.review_id: e for e in load_training_examples(label)}
    assert contoh["u2"].aspects == () and contoh["u2"].sentiments == {}
    assert contoh["u1"].aspects == ("makanan",)


@pytest.mark.kasus("U-10")
def test_merge_labels_belum_lengkap_tidak_menganggap_baris_kosong_tanpa_aspek(tmp_path: Path) -> None:
    label = _tulis_anotasi(tmp_path)
    proses = _gabung(tmp_path)
    assert proses.returncode == 0 and "--lengkap" in proses.stdout
    assert set(pd.read_csv(label)["review_id"]) == {"u1"}


def _dua_anotator(akar: Path) -> Path:
    label = _tulis_anotasi(akar)
    pd.DataFrame([
        {"review_id": "u1", "text": "makanan enak", "aspect": "makanan", "sentiment": "netral"},
        {"review_id": "u2", "text": "pertama kali ke sini", "aspect": "suasana", "sentiment": "netral"},
    ]).to_csv(label.parent / "anotator_2.csv", index=False)
    return label


def test_hasil_diskusi_dicatat_terpisah_dan_kappa_tetap(tmp_path: Path) -> None:
    label = _dua_anotator(tmp_path)
    satu, dua = label.parent / "anotator_1.csv", label.parent / "anotator_2.csv"
    awal = agreement.ringkas_kappa(satu, dua)
    assert _gabung(tmp_path, "--lengkap").returncode == 1        # belum diputuskan

    berkas = label.parent / "pertentangan.csv"
    beda = pd.read_csv(berkas, dtype=str).fillna("")
    assert list(beda.columns) == list(agreement.KOLOM_PERTENTANGAN) and len(beda) == 2
    beda["label_final"] = ["tidak dibahas", "netral"]
    beda["alasan"] = ["hanya nama menu", "disepakati bersama"]
    beda.to_csv(berkas, index=False)

    assert _gabung(tmp_path, "--lengkap").returncode == 0
    final = pd.read_csv(label, dtype=str).fillna("").set_index("review_id")
    assert final.loc["u1", "aspect"] == ""
    assert tuple(final.loc["u2", ["aspect", "sentiment"]]) == ("suasana", "netral")
    assert agreement.ringkas_kappa(satu, dua) == awal
    assert list(pd.read_csv(berkas)["alasan"]) == ["hanya nama menu", "disepakati bersama"]


def test_label_final_tidak_sah_ditolak(tmp_path: Path) -> None:
    label = _dua_anotator(tmp_path)
    lama = pd.DataFrame([{"review_id": "u1", "aspect": "makanan", "label_final": "bagus", "alasan": "x"}])
    with pytest.raises(ValueError, match="label_final"):
        agreement.susun_pertentangan(label.parent / "anotator_1.csv", label.parent / "anotator_2.csv", lama)

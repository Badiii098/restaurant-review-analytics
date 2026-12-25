"""Keputusan hipotesis RM1–RM3 dari bukti yang benar-benar ada."""

from __future__ import annotations

from pathlib import Path

import pytest

from rra.analysis.hypotheses import prasyarat_rm3, uji_h1, uji_h2, uji_h3
from rra.junit import ringkas_junit
from rra.requirements import Katalog
from rra.analysis.mutu_uji import ringkas_cakupan, skor_mutasi

pytestmark = pytest.mark.kasus("U-12")

KATALOG = Katalog(
    kebutuhan=[{"kode": "FR-01", "kasus": ["U-01"]}, {"kode": "KNF-01", "kasus": ["N-01"]}],
    kasus=[{"kode": "U-01", "jenis": "otomatis", "kritis": True},
           {"kode": "N-01", "jenis": "manual", "kritis": False, "bukti": "reports/benchmark.json"}],
)

JUNIT = """<?xml version="1.0"?><testsuites><testsuite name="pytest" tests="4">
<testcase classname="t" name="a"><properties><property name="kasus" value="U-01"/></properties></testcase>
<testcase classname="t" name="b"><properties><property name="kasus" value="U-01,U-02"/></properties></testcase>
<testcase classname="t" name="c"><properties><property name="kasus" value="U-02"/></properties><failure message="x"/></testcase>
<testcase classname="t" name="d"><properties><property name="kasus" value="U-03"/></properties><skipped/></testcase>
</testsuite></testsuites>"""


CAKUPAN = {"per_lapis": {"L1": 90.0, "L2": 90.0, "L3": 85.0, "L4": 90.0, "5a": 95.0}}
MUTASI = {"skor": 75.0, "terbunuh": 75, "total": 100, "ekuivalen": 0}
LULUS = {"per_kasus": {"U-01": "lulus"}}


def _benchmark(detik: list[float], n_ulasan: int = 1000) -> dict:
    return {"summary": {"n_ulasan": n_ulasan},
            "perulangan": [{"ulangan": i + 1, "total_dinding": d} for i, d in enumerate(detik)]}


def test_ringkas_junit_per_kasus(tmp_path: Path) -> None:
    berkas = tmp_path / "pytest.xml"
    berkas.write_text(JUNIT, encoding="utf-8")
    hasil = ringkas_junit(berkas)
    assert (hasil["total"], hasil["lulus"], hasil["gagal"], hasil["dilewati"]) == (4, 2, 1, 1)
    assert hasil["per_kasus"] == {"U-01": "lulus", "U-02": "gagal", "U-03": "dilewati"}


def test_ringkas_junit_tanpa_berkas(tmp_path: Path) -> None:
    assert ringkas_junit(tmp_path / "tidak-ada.xml") is None


def test_h1_tolak_h0_bila_kontrak_lolos_dan_terlacak() -> None:
    hasil = uji_h1(KATALOG, {"per_kasus": {"U-01": "lulus", "U-13": "lulus"}})
    assert hasil["status"] == "selesai" and hasil["tolak_h0"] is True
    assert hasil["statistik"] == {"persen_kontrak_lolos": 100.0, "persen_terlacak": 100.0}


def test_h1_tidak_tolak_bila_kontrak_gagal() -> None:
    assert uji_h1(KATALOG, {"per_kasus": {"U-01": "gagal"}})["tolak_h0"] is False


def test_h2_tolak_h0_bila_semua_ambang_terpenuhi() -> None:
    hasil = uji_h2(_benchmark([10.0, 11.0, 9.5, 10.2, 10.4]), LULUS, KATALOG, CAKUPAN, MUTASI)
    assert hasil["tolak_h0"] is True
    assert hasil["statistik"]["rata_rata_detik_per_1000"] == pytest.approx(10.22)
    assert hasil["statistik"]["maks_detik_per_1000"] == pytest.approx(11.0)
    assert hasil["p"] is None


def test_h2_tanpa_uji_t_maksimum_melebihi_60_tidak_tolak() -> None:
    hasil = uji_h2(_benchmark([50.0, 45.0, 47.0, 47.0, 61.0]), LULUS, KATALOG, CAKUPAN, MUTASI)
    assert hasil["statistik"]["rata_rata_detik_per_1000"] == pytest.approx(50.0)
    assert hasil["tolak_h0"] is False
    assert hasil["p"] is None


def test_h2_cakupan_satu_lapis_79_tidak_tolak() -> None:
    cakupan = {"per_lapis": {**CAKUPAN["per_lapis"], "L3": 79.0}}
    hasil = uji_h2(_benchmark([10.0] * 5), LULUS, KATALOG, cakupan, MUTASI)
    assert hasil["tolak_h0"] is False
    assert hasil["statistik"]["lapis_di_bawah_ambang"] == ["L3"]


def test_h2_mutasi_69_tidak_tolak() -> None:
    hasil = uji_h2(_benchmark([10.0] * 5), LULUS, KATALOG, CAKUPAN, {**MUTASI, "skor": 69.0})
    assert hasil["tolak_h0"] is False
    assert hasil["statistik"]["skor_mutasi"] == pytest.approx(69.0)


def test_h2_tanpa_cakupan_belum_tersedia() -> None:
    hasil = uji_h2(_benchmark([10.0] * 5), LULUS, KATALOG, None, MUTASI)
    assert hasil["status"] == "belum_tersedia" and hasil["tolak_h0"] is None
    assert "ukur_cakupan" in hasil["langkah"]


def test_h2_dinormalisasi_per_seribu_ulasan() -> None:
    hasil = uji_h2(_benchmark([5.0, 5.0, 5.1, 4.9, 5.0], n_ulasan=2000), LULUS, KATALOG, CAKUPAN, MUTASI)
    assert hasil["statistik"]["rata_rata_detik_per_1000"] == pytest.approx(2.5)


def test_h2_tidak_tolak_bila_satu_uji_kritis_gagal() -> None:
    hasil = uji_h2(_benchmark([10.0, 11.0, 9.5, 10.2, 10.4]), {"per_kasus": {"U-01": "gagal"}}, KATALOG,
                   CAKUPAN, MUTASI)
    assert hasil["tolak_h0"] is False
    assert hasil["statistik"]["kasus_kritis_gagal"] == ["U-01"]


def test_h3_tolak_h0_dengan_delapan_restoran() -> None:
    rho = [1, 0.9, 0.9, 0.8, 1, 0.9, 0.7, 0.9]
    laporan = {"rho_per_restoran": {f"r{i}": r for i, r in enumerate(rho)},
               "kesesuaian_peringkat_1": 0.75}
    utama = uji_h3(laporan)[0]
    assert utama["jenis"] == "utama"
    assert utama["tolak_h0"] is True and utama["statistik"]["n"] == 8
    assert utama["p"] == pytest.approx(0.00390625)


def test_h3_mengembalikan_utama_dan_pembanding() -> None:
    rho = {f"r{i}": 0.9 for i in range(8)}
    laporan = {"rho_per_restoran": rho, "rho_volume_per_restoran": {k: 0.1 for k in rho},
               "kesesuaian_peringkat_1": 1.0}
    utama, pembanding = uji_h3(laporan)
    assert pembanding["jenis"] == "pembanding" and pembanding["rm"] == 3
    assert pembanding["tolak_h0"] is True
    assert pembanding["statistik"]["s"] == 8


def test_h3_pembanding_belum_tersedia_tanpa_urutan_volume() -> None:
    laporan = {"rho_per_restoran": {f"r{i}": 0.9 for i in range(8)}}
    assert uji_h3(laporan)[1]["status"] == "belum_tersedia"


def test_h3_prasyarat_tidak_terpenuhi_dicatat() -> None:
    laporan = {"rho_per_restoran": {f"r{i}": 0.9 for i in range(8)}}
    prasyarat = {"kappa": 0.55, "aspek_macro_f1": 0.8, "sentimen_macro_f1": 0.75}
    utama = uji_h3(laporan, prasyarat)[0]
    assert "prasyarat" in utama["catatan"] and "κ" in utama["catatan"]
    assert uji_h3(laporan, {"kappa": 0.7, "aspek_macro_f1": 0.8, "sentimen_macro_f1": 0.75})[0]["catatan"] is None


@pytest.mark.parametrize("fungsi", ["h1", "h2", "h3"])
def test_tanpa_bukti_belum_tersedia(fungsi: str) -> None:
    hasil = {"h1": lambda: uji_h1(KATALOG, None), "h2": lambda: uji_h2(None, None, KATALOG),
             "h3": lambda: uji_h3(None)[0]}[fungsi]()
    assert hasil["status"] == "belum_tersedia" and hasil["tolak_h0"] is None
    assert hasil["langkah"]


def test_h2_kurang_dari_lima_ulangan_belum_tersedia() -> None:
    hasil = uji_h2(_benchmark([59.0]), LULUS, KATALOG, CAKUPAN, MUTASI)
    assert hasil["status"] == "belum_tersedia" and hasil["tolak_h0"] is None


def test_h2_melaporkan_simpangan_baku() -> None:
    hasil = uji_h2(_benchmark([10.0, 11.0, 9.5, 10.2, 10.4]), LULUS, KATALOG, CAKUPAN, MUTASI)
    assert hasil["statistik"]["sd_detik_per_1000"] == pytest.approx(0.5495, abs=1e-4)


def test_h1_tidak_tolak_bila_uji_keterlacakan_gagal() -> None:
    hasil = uji_h1(KATALOG, {"per_kasus": {"U-01": "lulus", "U-13": "gagal"}})
    assert hasil["tolak_h0"] is False


def test_langkah_tanpa_sintaks_khusus_bash() -> None:
    for h in (uji_h1(KATALOG, None), uji_h2(None, None, KATALOG), *uji_h3(None)):
        assert "PYTHONPATH=" not in h["langkah"] and "&&" not in h["langkah"]


def test_prasyarat_rm3_membaca_kappa_keseluruhan_empat_kategori() -> None:
    kappa = {"keseluruhan": {"kappa": 0.72},
             "per_aspek": {"makanan": {"kappa": 0.9}, "fasilitas": {"kappa": 0.5}}}
    iterasi = [{"ringkasan": {"aspect_macro_f1_mean": 0.6}},
               {"ringkasan": {"aspect_macro_f1_mean": 0.81, "sentiment_macro_f1_mean": 0.74}}]
    assert prasyarat_rm3(kappa, iterasi) == {"kappa": 0.72, "aspek_macro_f1": 0.81,
                                             "sentimen_macro_f1": 0.74}


def test_prasyarat_rm3_tanpa_bukti() -> None:
    assert prasyarat_rm3(None, []) == {"kappa": None, "aspek_macro_f1": None,
                                       "sentimen_macro_f1": None}


def test_h2_skor_mutasi_kosong_belum_tersedia() -> None:
    hasil = uji_h2(_benchmark([10.0] * 5), LULUS, KATALOG, CAKUPAN, {"skor": None, "total": 0})
    assert hasil["status"] == "belum_tersedia" and hasil["tolak_h0"] is None
    assert "ukur_mutasi" in hasil["langkah"]


def test_h2_cakupan_tanpa_lapis_belum_tersedia() -> None:
    hasil = uji_h2(_benchmark([10.0] * 5), LULUS, KATALOG, {"per_lapis": {}}, MUTASI)
    assert hasil["status"] == "belum_tersedia"


# --------------------------------------------------------------------------- #
# Mutu pengujian: cakupan baris per lapis (N-03) dan skor mutasi (N-04)
# --------------------------------------------------------------------------- #
def _berkas(covered: int, total: int) -> dict:
    return {"summary": {"covered_lines": covered, "num_statements": total}}


@pytest.mark.kasus("U-12")
def test_cakupan_dihitung_per_lapis_dari_prefiks_path() -> None:
    raw = {"files": {
        "src/rra/io_layer/loader.py": _berkas(8, 10),
        "src/rra/io_layer/scope.py": _berkas(10, 10),
        "src/rra/preprocess/cleaner.py": _berkas(9, 10),
        "src/rra/models/svm_model.py": _berkas(10, 10),
        "src/rra/decision/priority.py": _berkas(7, 10),
        "/abs/src/rra/api/app.py": _berkas(10, 10),
        "src/rra/storage/repository.py": _berkas(0, 10),
    }}
    hasil = ringkas_cakupan(raw)
    assert hasil["per_lapis"] == {"L1": 90.0, "L2": 90.0, "L3": 100.0, "L4": 70.0, "5a": 100.0}
    assert hasil["lulus"] is False
    assert hasil["ambang"] == 80.0


@pytest.mark.kasus("U-12")
def test_cakupan_lulus_bila_semua_lapis_minimal_80() -> None:
    raw = {"files": {f"src/rra/{d}/x.py": _berkas(8, 10)
                     for d in ("io_layer", "preprocess", "models", "decision", "api")}}
    assert ringkas_cakupan(raw)["lulus"] is True


@pytest.mark.kasus("U-12")
def test_cakupan_lapis_tanpa_berkas_tidak_lulus() -> None:
    hasil = ringkas_cakupan({"files": {"src/rra/api/app.py": _berkas(10, 10)}})
    assert hasil["per_lapis"]["L1"] is None
    assert hasil["lulus"] is False


@pytest.mark.kasus("U-12")
def test_skor_mutasi_mengeluarkan_mutan_ekuivalen() -> None:
    status = {"a": "killed", "b": "killed", "c": "survived", "d": "survived"}
    hasil = skor_mutasi(status, ekuivalen={"d"})
    assert hasil["terbunuh"] == 2
    assert hasil["total"] == 3
    assert hasil["ekuivalen"] == 1
    assert hasil["skor"] == pytest.approx(66.67, abs=0.01)
    assert hasil["bertahan"] == ["c"]
    assert hasil["lulus"] is False


@pytest.mark.kasus("U-12")
def test_skor_mutasi_timeout_terbunuh_tanpa_uji_bertahan() -> None:
    status = {"a": "timeout", "b": "killed", "c": "no tests", "d": "not checked", "e": "skipped"}
    hasil = skor_mutasi(status, ekuivalen=set())
    assert hasil["terbunuh"] == 2
    assert hasil["total"] == 3
    assert hasil["bertahan"] == ["c"]


@pytest.mark.kasus("U-12")
def test_skor_mutasi_tanpa_mutan() -> None:
    hasil = skor_mutasi({}, ekuivalen=set())
    assert hasil["skor"] is None and hasil["lulus"] is False


@pytest.mark.kasus("U-12")
def test_ringkasan_memuat_hasil_untuk_bukti_manual() -> None:
    raw = {"files": {f"src/rra/{d}/x.py": _berkas(8, 10)
                     for d in ("io_layer", "preprocess", "models", "decision", "api")}}
    assert ringkas_cakupan(raw)["hasil"] == "lulus"
    assert skor_mutasi({"a": "survived"}, set())["hasil"] == "gagal"

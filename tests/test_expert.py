"""Uji kesesuaian peringkat sistem dengan urutan pakar (RM3)."""

from __future__ import annotations

import pytest

from rra.analysis.expert import (
    kendall_w_dua,
    laporan_pakar,
    susun_urutan_pakar,
    spearman_per_restaurant,
    top1_agreement,
    uji_tanda,
    uji_tanda_berpasangan,
    urutan_gabungan,
)

pytestmark = pytest.mark.kasus("U-08")

URUT = ["pelayanan", "makanan", "harga", "suasana", "fasilitas"]


def test_urutan_identik_dan_terbalik() -> None:
    rho = spearman_per_restaurant({"r01": URUT, "r02": URUT}, {"r01": URUT, "r02": URUT[::-1]})
    assert rho["r01"] == pytest.approx(1.0)
    assert rho["r02"] == pytest.approx(-1.0)


def test_restoran_tanpa_urutan_pakar_atau_tidak_terdefinisi_bernilai_none() -> None:
    rho = spearman_per_restaurant({"r01": URUT, "r02": URUT}, {"r01": ["pelayanan"]})
    assert rho == {"r01": None, "r02": None}


def test_uji_tanda_delapan_dari_delapan() -> None:
    hasil = uji_tanda([0.7] * 8)
    assert hasil["s"] == 8
    assert hasil["p"] == pytest.approx(0.00390625)
    assert hasil["tolak_h0"] is True


def test_uji_tanda_tujuh_dari_delapan_tolak() -> None:
    hasil = uji_tanda([0.7] * 7 + [0.1])
    assert hasil["p"] == pytest.approx(0.03515625)
    assert hasil["tolak_h0"] is True


def test_uji_tanda_enam_dari_delapan_tidak_tolak() -> None:
    hasil = uji_tanda([0.7] * 6 + [0.1, 0.2])
    assert hasil["p"] == pytest.approx(0.14453125)
    assert hasil["tolak_h0"] is False


def test_rho_tepat_ambang_dan_none_dikeluarkan() -> None:
    hasil = uji_tanda([0.6, None, 0.7, 0.8])
    assert hasil["n"] == 2
    assert hasil["dikeluarkan"] == 2


def test_uji_tanda_tanpa_data() -> None:
    hasil = uji_tanda([None, None])
    assert hasil["n"] == 0 and hasil["p"] is None and hasil["tolak_h0"] is False


def test_berpasangan_selisih_nol_dikeluarkan() -> None:
    hasil = uji_tanda_berpasangan({"a": 0.9, "b": 0.5}, {"a": 0.9, "b": 0.5})
    assert hasil["n"] == 0
    assert hasil["p"] is None
    assert hasil["tolak_h0"] is False


def test_berpasangan_komposit_lebih_baik() -> None:
    komposit = {k: 0.9 for k in "abcdefgh"}
    volume = {k: 0.3 for k in "abcdefgh"}
    hasil = uji_tanda_berpasangan(komposit, volume)
    assert hasil["s"] == 8
    assert hasil["p"] == pytest.approx(0.00390625)
    assert hasil["median_selisih"] == pytest.approx(0.6)


def test_berpasangan_restoran_tanpa_rho_dilewati() -> None:
    hasil = uji_tanda_berpasangan({"a": 0.9, "b": None}, {"a": 0.3, "b": 0.2, "c": 0.1})
    assert hasil["n"] == 1


def test_kendall_w_dua_identik_dan_terbalik() -> None:
    assert kendall_w_dua(URUT, URUT) == pytest.approx(1.0)
    assert kendall_w_dua(URUT, URUT[::-1]) == pytest.approx(0.0)


def test_urutan_gabungan_seri_dipecah_praktisi() -> None:
    praktisi = ["harga", "makanan", "pelayanan", "suasana", "fasilitas"]
    akademisi = ["makanan", "harga", "pelayanan", "suasana", "fasilitas"]
    assert urutan_gabungan(praktisi, akademisi) == praktisi


def test_urutan_gabungan_rata_rata_peringkat() -> None:
    praktisi = ["harga", "makanan", "pelayanan", "suasana", "fasilitas"]
    akademisi = ["makanan", "pelayanan", "fasilitas", "suasana", "harga"]
    # rata-rata: makanan 1.5, harga 3, pelayanan 2.5, suasana 4, fasilitas 4
    assert urutan_gabungan(praktisi, akademisi) == [
        "makanan", "pelayanan", "harga", "suasana", "fasilitas"]


def test_kesesuaian_peringkat_pertama() -> None:
    sistem = {k: URUT for k in ("a", "b", "c", "d")}
    pakar = {"a": URUT, "b": URUT, "c": URUT, "d": URUT[::-1]}
    assert top1_agreement(sistem, pakar) == pytest.approx(0.75)


def _delapan(urut_akademisi_r1: list[str]) -> tuple[dict, dict, dict]:
    sistem = {f"r{i}": URUT for i in range(1, 9)}
    volume = {f"r{i}": URUT[::-1] for i in range(1, 9)}
    pakar = {f"r{i}": {"praktisi": URUT, "akademisi": URUT} for i in range(1, 9)}
    pakar["r1"] = {"praktisi": URUT, "akademisi": urut_akademisi_r1}
    return sistem, volume, pakar


def test_laporan_pakar_menandai_w_rendah_dan_menguji_pembanding() -> None:
    sistem, volume, pakar = _delapan(URUT[::-1])
    laporan = laporan_pakar(sistem, volume, pakar)
    assert laporan["w_per_restoran"]["r1"] == pytest.approx(0.0)
    assert laporan["restoran_bertanda"] == ["r1"]
    assert laporan["uji_median"]["n"] == 8
    assert laporan["uji_median_tanpa_bertanda"]["n"] == 7
    assert laporan["rho_volume_per_restoran"]["r2"] == pytest.approx(-1.0)
    assert laporan["uji_pembanding"]["s"] == 8
    assert laporan["uji_pembanding"]["tolak_h0"] is True
    assert laporan["rho_per_pakar"]["r1"]["akademisi"] == pytest.approx(-1.0)
    assert laporan["kesesuaian_peringkat_1"] == pytest.approx(1.0)


def test_laporan_pakar_melewati_restoran_satu_pakar() -> None:
    sistem, volume, pakar = _delapan(URUT)
    pakar["r2"] = {"praktisi": URUT}
    pakar["r3"] = {"praktisi": URUT, "akademisi": URUT[:4]}
    laporan = laporan_pakar(sistem, volume, pakar)
    dilewati = {d["restoran"] for d in laporan["restoran_dilewati"]}
    assert dilewati == {"r2", "r3"}
    assert "r2" not in laporan["rho_per_restoran"]
    assert laporan["uji_median"]["n"] == 6


def _baris(restoran: str, pakar: str, urut: list[str]) -> list[dict]:
    return [{"restoran": restoran, "pakar": pakar, "aspek": a, "peringkat_pakar": str(i + 1)}
            for i, a in enumerate(urut)]


def test_susun_urutan_pakar_format_lama_ditolak() -> None:
    with pytest.raises(ValueError, match="pakar"):
        susun_urutan_pakar([{"restoran": "r1", "aspek": "harga", "peringkat_pakar": "1"}])


def test_susun_urutan_pakar_peringkat_tidak_sah_dilewati() -> None:
    baris = _baris("r1", "praktisi", URUT) + _baris("r1", "akademisi", URUT)
    baris += _baris("r2", "praktisi", URUT) + _baris("r2", "akademisi", URUT)
    baris[0]["peringkat_pakar"] = "satu"
    baris[11]["peringkat_pakar"] = "1"          # r2 praktisi: dua aspek berperingkat 1
    pakar, dilewati = susun_urutan_pakar(baris)
    assert {d["restoran"] for d in dilewati} == {"r1", "r2"}
    assert "r1" not in pakar and "r2" not in pakar


def test_susun_urutan_pakar_baris_kosong_diabaikan() -> None:
    baris = _baris("r1", "praktisi", URUT) + _baris("r1", "akademisi", URUT)
    baris.append({"restoran": "r9", "pakar": "praktisi", "aspek": "harga", "peringkat_pakar": ""})
    pakar, dilewati = susun_urutan_pakar(baris)
    assert pakar["r1"]["praktisi"] == URUT and dilewati == []


def test_laporan_pakar_tidak_menggandakan_alasan_dilewati() -> None:
    sistem, volume, pakar = _delapan(URUT)
    del pakar["r2"]
    awal = [{"restoran": "r2", "alasan": "peringkat praktisi tidak sah"}]
    laporan = laporan_pakar(sistem, volume, pakar, dilewati=awal)
    assert [d for d in laporan["restoran_dilewati"] if d["restoran"] == "r2"] == awal

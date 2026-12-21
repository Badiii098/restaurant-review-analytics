"""Mutu pengujian: cakupan baris per lapis (N-03) dan skor mutasi (N-04)."""

from __future__ import annotations

import pytest

from rra.analysis.mutu_uji import ringkas_cakupan, skor_mutasi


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

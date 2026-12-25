"""Keterlacakan kebutuhan → kasus uji → berkas uji (bukti H1 RM1).

Setiap kebutuhan FR/KNF harus punya minimal satu kasus uji; setiap kasus
otomatis harus benar-benar ditandai pada suatu uji dengan
``pytest.mark.kasus("<kode>")``; setiap kasus manual harus menyebut berkas
buktinya.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rra.requirements import kasus_di_berkas_uji, muat_katalog, persen_terlacak
import yaml

ROOT = Path(__file__).resolve().parents[1]
KATALOG = muat_katalog(ROOT / "config" / "kebutuhan.yaml")

pytestmark = pytest.mark.kasus("U-13")


def test_katalog_memuat_seluruh_kebutuhan_pakem() -> None:
    kode = [k["kode"] for k in KATALOG.kebutuhan]
    assert kode == [f"FR-0{i}" for i in range(1, 9)] + [f"KNF-0{i}" for i in range(1, 5)]


def test_setiap_kebutuhan_punya_kasus() -> None:
    kasus = {k["kode"] for k in KATALOG.kasus}
    for kebutuhan in KATALOG.kebutuhan:
        assert kebutuhan["kasus"], kebutuhan["kode"]
        assert set(kebutuhan["kasus"]) <= kasus, kebutuhan["kode"]
    assert persen_terlacak(KATALOG) == 100.0


def test_setiap_kasus_otomatis_punya_uji() -> None:
    ditandai = kasus_di_berkas_uji(ROOT / "tests")
    hilang = [k["kode"] for k in KATALOG.kasus if k["jenis"] == "otomatis" and k["kode"] not in ditandai]
    assert hilang == []


def test_kasus_manual_menyebut_bukti() -> None:
    for kasus in KATALOG.kasus:
        if kasus["jenis"] == "manual":
            assert kasus.get("bukti"), kasus["kode"]


def test_persen_terlacak_turun_bila_ada_kebutuhan_tanpa_kasus() -> None:
    from dataclasses import replace

    rusak = replace(KATALOG, kebutuhan=[*KATALOG.kebutuhan, {"kode": "FR-99", "kasus": []}])
    assert persen_terlacak(rusak) < 100.0


def test_n03_n04_berbukti_laporan_pengukuran() -> None:
    kasus = {k["kode"]: k for k in KATALOG.kasus}
    assert kasus["N-03"]["jenis"] == "manual" and kasus["N-03"]["bukti"] == "reports/coverage.json"
    assert kasus["N-04"]["jenis"] == "manual" and kasus["N-04"]["bukti"] == "reports/mutation.json"


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
AKAR = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------- #
# Tabel 3.4: bukti N-01 dan N-04 dapat dibaca aplikasi
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("U-13")
def test_bukti_manual_berformat_json() -> None:
    katalog = yaml.safe_load((AKAR / "config" / "kebutuhan.yaml").read_text(encoding="utf-8"))
    bukti = [k["bukti"] for k in katalog["kasus"] if k.get("bukti")]
    assert bukti and all(b.endswith(".json") for b in bukti)


# --------------------------------------------------------------------------- #
# Subbab 2.8 dan 3.1.5: uji otomatis; Tabel 3.6: versi pustaka
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("U-13")
def test_ci_berjalan_pada_setiap_push() -> None:
    alur = yaml.safe_load((AKAR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    pemicu = alur.get("on", alur.get(True))
    assert "push" in pemicu and not (pemicu["push"] or {}).get("branches")


@pytest.mark.kasus("U-13")
def test_versi_pyproject_sama_dengan_requirements() -> None:
    import re
    import tomllib

    def versi(baris: list[str]) -> dict[str, str]:
        cocok = (re.match(r"([A-Za-z0-9_.-]+)\s*>=\s*([\d.]+)", b.strip()) for b in baris)
        return {m.group(1).lower(): m.group(2) for m in cocok if m}

    minta = versi((AKAR / "requirements.txt").read_text(encoding="utf-8").splitlines())
    proyek_ = tomllib.loads((AKAR / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    paket = versi([*proyek_["dependencies"], *proyek_["optional-dependencies"]["dev"]])
    assert {k: v for k, v in paket.items() if k in minta} == {k: minta[k] for k in paket if k in minta}


def test_kode_kasus_hanya_di_berkas_pada_tabel_3_3() -> None:
    """Kolom "Berkas uji" Tabel 3.3 menunjuk seluruh uji dengan kode itu, tidak ada di tempat lain."""
    katalog = yaml.safe_load((AKAR / "config" / "kebutuhan.yaml").read_text(encoding="utf-8"))
    peta = kasus_di_berkas_uji(AKAR / "tests")
    for kasus in katalog["kasus"]:
        if kasus["jenis"] == "otomatis":
            assert peta[kasus["kode"]] == [kasus["berkas"]], kasus["kode"]

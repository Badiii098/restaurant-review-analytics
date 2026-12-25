"""Pengujian kotak hitam antarmuka baris perintah.

Pengujian ini tidak memanggil fungsi Python secara langsung, melainkan
menjalankan perintah sebagaimana yang akan dilakukan pengguna. Tujuannya
memastikan seluruh jalur pemakaian benar-benar berfungsi dari luar.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import json

pytestmark = pytest.mark.kasus("S-01")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


@pytest.fixture()
def cli_root(tmp_path: Path) -> Path:
    """Direktori proyek sementara berisi salinan berkas konfigurasi."""
    shutil.copytree(ROOT / "config", tmp_path / "config")
    return tmp_path


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    return subprocess.run(
        [sys.executable, "-m", "rra.cli", "--root", str(root), *args],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=900, check=False,
    )


def test_help_is_available(cli_root: Path) -> None:
    result = run_cli(cli_root, "--help")
    assert result.returncode == 0
    for command in ("run", "evaluate", "benchmark", "models", "sample-data", "explain"):
        assert command in result.stdout


def test_models_lists_only_svm(cli_root: Path) -> None:
    result = run_cli(cli_root, "models")
    assert result.returncode == 0
    assert "svm" in result.stdout
    assert "Naive Bayes" not in result.stdout


def test_sample_data_creates_files(cli_root: Path) -> None:
    result = run_cli(cli_root, "sample-data", "--n", "60")
    assert result.returncode == 0
    assert (cli_root / "data" / "raw" / "reviews.csv").exists()
    assert (cli_root / "data" / "reference" / "labels.csv").exists()
    assert (cli_root / "data" / "reference" / "gold_phrases.json").exists()


def test_run_produces_priorities_and_reports(cli_root: Path) -> None:
    run_cli(cli_root, "sample-data", "--n", "80")
    result = run_cli(cli_root, "run", "--json")
    assert result.returncode == 0, result.stderr
    assert "Peringkat prioritas" in result.stdout
    assert (cli_root / "data" / "processed" / "rra.sqlite").exists()
    assert list((cli_root / "reports").glob("laporan-*.md"))


def test_run_without_data_fails_with_guidance(cli_root: Path) -> None:
    result = run_cli(cli_root, "run")
    assert result.returncode != 0
    assert "sample-data" in (result.stderr + result.stdout)


def test_unknown_model_gives_clear_error(cli_root: Path) -> None:
    """Nama model yang tidak terdaftar ditolak dengan pesan, bukan traceback."""
    run_cli(cli_root, "sample-data", "--n", "60")
    result = run_cli(cli_root, "run", "--no-report", "--set", "model.name=nb")
    assert result.returncode != 0
    assert "tidak terdaftar" in result.stderr
    assert "Traceback" not in result.stderr


def test_explain_requires_a_previous_run(cli_root: Path) -> None:
    result = run_cli(cli_root, "explain")
    assert result.returncode != 0
    assert "rra run" in (result.stderr + result.stdout)


def test_explain_shows_audit_trail(cli_root: Path) -> None:
    run_cli(cli_root, "sample-data", "--n", "80")
    run_cli(cli_root, "run", "--no-report")
    result = run_cli(cli_root, "explain")
    assert result.returncode == 0
    assert "Volume" in result.stdout
    assert "Keparahan" in result.stdout
    assert "Keragaman" in result.stdout


def test_benchmark_writes_summary(cli_root: Path) -> None:
    run_cli(cli_root, "sample-data", "--n", "60")
    result = run_cli(cli_root, "benchmark", "--repeat", "2")
    assert result.returncode == 0, result.stderr
    assert (cli_root / "reports" / "benchmark.json").exists()
    import json as _json
    ringkasan = _json.loads((cli_root / "reports" / "benchmark.json").read_text(encoding="utf-8"))["summary"]
    assert "total_detik_sd" in ringkasan
    assert "dikosongkan" in ringkasan["cache_dibersihkan"]   # proposal Tabel 3.4


def test_bersihkan_cache_mengosongkan_cache_functools() -> None:
    import functools
    import sys
    import types

    from rra.kinerja import bersihkan_cache

    modul = types.ModuleType("rra._uji_cache")
    modul.hitung = functools.lru_cache(maxsize=None)(lambda x: x * 2)
    sys.modules["rra._uji_cache"] = modul
    try:
        modul.hitung(3)
        assert modul.hitung.cache_info().currsize == 1
        assert bersihkan_cache() >= 1
        assert modul.hitung.cache_info().currsize == 0
    finally:
        del sys.modules["rra._uji_cache"]


def test_unknown_model_name_is_rejected(cli_root: Path) -> None:
    run_cli(cli_root, "sample-data", "--n", "40")
    result = run_cli(cli_root, "run", "--no-report", "--set", "model.name=tidak_ada")
    assert result.returncode != 0
    assert "tidak terdaftar" in (result.stderr + result.stdout)


def test_invalid_set_syntax_is_rejected(cli_root: Path) -> None:
    result = run_cli(cli_root, "models", "--set", "tanpa_sama_dengan")
    assert result.returncode != 0


def test_sensitivity_reports_six_scenarios(cli_root: Path) -> None:
    run_cli(cli_root, "sample-data", "--n", "80")
    result = run_cli(cli_root, "sensitivity", "--out", "reports/sensitivitas.json")
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("peringkat 1 sama") + result.stdout.count("peringkat 1 berubah") == 6
    assert (cli_root / "reports" / "sensitivitas.json").exists()


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
AKAR = Path(__file__).resolve().parents[1]


@pytest.fixture
def proyek_cfg(tmp_path: Path):
    """Proyek kecil berisi data contoh dan hasil analisis yang tersimpan."""
    import shutil

    from rra.config import Config
    from rra.io_layer.sample_data import generate_dataset, write_dataset
    from rra.services import tahap

    shutil.copytree(AKAR / "config", tmp_path / "config")
    write_dataset(generate_dataset(n_reviews=240, seed=7), tmp_path)
    cfg = Config.load(root=tmp_path)
    tahap.analisis(cfg)
    return cfg


@pytest.mark.kasus("S-01")
def test_skrip_benchmark_sama_format_dengan_cli(proyek_cfg) -> None:
    akar = proyek_cfg.root
    proses = subprocess.run([sys.executable, str(AKAR / "scripts" / "benchmark.py"), "--root",
                             str(akar), "--repeat", "2"], capture_output=True, text=True,
                            encoding="utf-8", check=False)
    assert proses.returncode == 0, proses.stderr
    isi = json.loads((akar / "reports" / "benchmark.json").read_text(encoding="utf-8"))
    assert isi["summary"]["n_pengulangan"] == 2 and len(isi["perulangan"]) == 2
    assert isi["lingkungan"]["python"] and isi["lingkungan"]["pustaka"]["scikit-learn"]


def test_skrip_berjalan_dengan_pengodean_windows(tmp_path: Path) -> None:
    """Simbol "→" dan "κ" tidak menghentikan skrip ketika keluarannya dialihkan di Windows."""
    import os

    berkas = tmp_path / "a.csv"
    berkas.write_text("review_id,text,aspect,sentiment\nu1,enak,makanan,positif\n", encoding="utf-8")
    akar = Path(__file__).resolve().parents[1]
    hasil = subprocess.run(
        [sys.executable, str(akar / "scripts" / "compute_kappa.py"), "--first", str(berkas),
         "--second", str(berkas)], capture_output=True, text=True, encoding="utf-8", check=False,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"})
    assert hasil.returncode == 0, hasil.stderr
    assert "κ" in hasil.stdout

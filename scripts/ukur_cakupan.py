#!/usr/bin/env python3
"""N-03 / KNF-03: cakupan baris per lapis (pytest-cov), ambang 80% per lapis.

Menjalankan seluruh uji dengan pytest-cov, lalu meringkas persen baris per
lapis (L1 io_layer, L2 preprocess, L3 models, L4 decision, 5a api).

Keluaran: ``reports/coverage.json``.

    python scripts/ukur_cakupan.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.analysis.mutu_uji import ringkas_cakupan  # noqa: E402


def main() -> int:
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    mentah = reports / "coverage_raw.json"
    hasil_uji = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--cov=rra",
         f"--cov-report=json:{mentah}", *sys.argv[1:]],
        cwd=ROOT, check=False)
    if not mentah.exists():
        print("pytest-cov tidak menghasilkan laporan; pastikan pytest-cov terpasang.", file=sys.stderr)
        return 1
    ringkas = ringkas_cakupan(json.loads(mentah.read_text(encoding="utf-8")))
    ringkas["pytest_exit"] = hasil_uji.returncode
    (reports / "coverage.json").write_text(json.dumps(ringkas, indent=2), encoding="utf-8")
    for kode, nilai in ringkas["per_lapis"].items():
        print(f"  {kode}: {nilai}%")
    print("KNF-03:", "lulus" if ringkas["lulus"] else "belum lulus", "(ambang 80% per lapis)")
    # Kode keluar mengikuti pytest agar CI tetap gagal bila ada uji yang gagal.
    return hasil_uji.returncode


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Ukur kinerja non-fungsional (N-01, KNF-01).

Pintasan untuk ``python -m rra.cli benchmark``. Pengukuran dan bentuk
``reports/benchmark.json`` hanya ditulis di satu tempat, sehingga hasilnya
selalu dapat dibaca halaman Pengujian dan Kesimpulan.

    python scripts/benchmark.py --repeat 5
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.cli import main  # noqa: E402

if __name__ == "__main__":
    argumen = sys.argv[1:]
    if not any(a == "--root" or a.startswith("--root=") for a in argumen):
        argumen = ["--root", str(ROOT), *argumen]
    raise SystemExit(main(["benchmark", *argumen]))

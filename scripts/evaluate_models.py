#!/usr/bin/env python3
"""Evaluasi komponen model: validasi silang lima lipatan (proposal subbab 2.13).

Pintasan untuk ``python -m rra.cli evaluate`` agar angka Bab IV hanya dihitung di
satu tempat. Hasilnya ditulis ke ``reports/evaluasi.json``.

    python scripts/evaluate_models.py --folds 5
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.cli import main  # noqa: E402

if __name__ == "__main__":
    argumen = sys.argv[1:]
    for opsi, nilai in (("--root", str(ROOT)), ("--out", str(ROOT / "reports" / "evaluasi.json"))):
        if not any(a == opsi or a.startswith(f"{opsi}=") for a in argumen):
            argumen = [opsi, nilai, *argumen]
    raise SystemExit(main(["evaluate", *argumen]))

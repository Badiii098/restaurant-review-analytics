#!/usr/bin/env python3
"""Jalankan alur menyeluruh, simpan hasilnya, dan tulis seluruh laporan.

Pintasan untuk ``python -m rra.cli run``, sehingga hasil gabungan dan hasil per
restoran selalu disimpan dengan cara yang sama.

    python scripts/run_pipeline.py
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
    raise SystemExit(main(["run", *argumen]))

#!/usr/bin/env python3
"""N-04 / KNF-04: skor mutasi lapis praproses dan modul keputusan, ambang 70%.

Menjalankan ``mutmut run`` (konfigurasi di pyproject.toml), membaca status
setiap mutan dari ``mutmut results --all true``, mengeluarkan mutan ekuivalen
yang dicatat di ``config/mutan_ekuivalen.txt``, lalu menulis
``reports/mutation.json`` dan ``reports/mutation.txt``.

Lambat (menit sampai jam); dijalankan manual pada prototipe final, bukan di CI.

    python scripts/ukur_mutasi.py            # jalankan mutmut lalu ringkas
    python scripts/ukur_mutasi.py --ringkas  # hanya ringkas hasil yang sudah ada
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rra.analysis.mutu_uji import skor_mutasi  # noqa: E402

_BARIS = re.compile(r"^\s+(\S+): (.+?)\s*$")


def baca_status(teks: str) -> dict[str, str]:
    return {m.group(1): m.group(2) for m in map(_BARIS.match, teks.splitlines()) if m}


def baca_ekuivalen(path: Path) -> set[str]:
    if not path.exists():
        return set()
    nama = (baris.split("#", 1)[0].strip() for baris in path.read_text(encoding="utf-8").splitlines())
    return {n for n in nama if n}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ringkas", action="store_true", help="Lewati mutmut run.")
    args = parser.parse_args()
    mutmut = [sys.executable, "-m", "mutmut"]
    if not args.ringkas:
        subprocess.run([*mutmut, "run"], cwd=ROOT, check=False)
    keluaran = subprocess.run([*mutmut, "results", "--all", "true"], cwd=ROOT,
                              capture_output=True, text=True, check=False).stdout
    hasil = skor_mutasi(baca_status(keluaran), baca_ekuivalen(ROOT / "config" / "mutan_ekuivalen.txt"))
    if hasil["total"] == 0:
        print("Tidak ada status mutan yang terbaca; pastikan mutmut terpasang dan `mutmut run` "
              "selesai. Laporan tidak ditulis.", file=sys.stderr)
        return 1
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "mutation.json").write_text(json.dumps(hasil, indent=2), encoding="utf-8")
    teks = (f"Skor mutasi: {hasil['skor']}% (ambang {hasil['ambang']}%)\n"
            f"Terbunuh {hasil['terbunuh']} dari {hasil['total']}; ekuivalen dikeluarkan {hasil['ekuivalen']}\n"
            "Mutan bertahan:\n" + "".join(f"  {m}\n" for m in hasil["bertahan"]))
    (reports / "mutation.txt").write_text(teks, encoding="utf-8")
    print(teks.splitlines()[0], "→", "lulus" if hasil["lulus"] else "belum lulus")
    return 0


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

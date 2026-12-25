"""Resolusi nama restoran -> URL tempat Google Maps (sekali, hasilnya disimpan).

Latar belakang: pencarian nama restoran bisa mendarat di halaman daftar hasil dan
mengambil tempat yang salah (mis. "Ayam Goreng Fatmawati" -> "Martabak Bang Joss"),
sehingga ulasan beberapa tempat tercampur. Skrip ini menyematkan URL tempat yang
tepat ke `config/restaurants.csv` supaya scraping berikutnya deterministik.

Keluaran:
  * config/resolusi_tempat.csv  (kode, nama_config, nama_maps, alamat, jumlah_ulasan, skor, status, url)
  * dengan --terapkan            -> kolom `url` dan `nama_maps` di config/restaurants.csv diisi,
                                    HANYA untuk baris berstatus OK yang url-nya masih kosong

Status:
  OK     skor nama >= 0,80 dan URL menunjuk satu tempat (/maps/place/)
  CEK    skor 0,55-0,80 atau URL masih halaman pencarian -> verifikasi manual
  GAGAL  tidak ada tempat yang mirip -> cari manual, atau aktif=0 bila tempatnya tidak ada

OK hanya berarti "kemungkinan besar benar": periksa nama + alamat setiap baris dengan mata
sebelum scraping. Perubahan kandidat (nama cabang, aktif=0) adalah bagian Tahap 1 purposive.

Contoh:
  .venv/bin/python scripts/scraping/resolve_tempat.py                 # profil login .browser-profile
  .venv/bin/python scripts/scraping/resolve_tempat.py --terapkan
  .venv/bin/python scripts/scraping/resolve_tempat.py --hanya r03,r05
  .venv/bin/python scripts/scraping/resolve_tempat.py --cdp http://127.0.0.1:9222   # Brave
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import re
import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "src"))
import scrape_maps as sm  # noqa: E402

from rra.io_layer.akuisisi import AMBANG_COCOK, kecocokan_nama  # noqa: E402

CONFIG = ROOT / "config" / "restaurants.csv"
HASIL = ROOT / "config" / "resolusi_tempat.csv"

JS_KANDIDAT = """
() => {
  const out = [], seen = new Set();
  for (const a of document.querySelectorAll('a[href*="/maps/place/"]')) {
    if (!a.href || seen.has(a.href)) continue;
    seen.add(a.href);
    const nama = (a.getAttribute('aria-label') || a.textContent || '').trim();
    if (nama) out.push({nama, url: a.href});
    if (out.length >= 8) break;
  }
  return out;
}
"""

JS_ALAMAT = """
() => {
  const t = document.body.innerText || '';
  const m = t.match(/\\b(Jl\\.|Jalan|Ruko|Komplek|Blok)\\s[^\\n]{8,90}/);
  return m ? m[0].trim() : '';
}
"""


def normal(teks: str) -> str:
    teks = unicodedata.normalize("NFKD", (teks or "").lower())
    teks = re.sub(r"[^a-z0-9 ]+", " ", teks)
    return re.sub(r"\s+", " ", teks).strip()


def skor(a: str, b: str) -> float:
    return kecocokan_nama(a, b)


def status_resolusi(skor_nama: float, url: str) -> str:
    """OK / CEK / GAGAL; OK hanya bila nama mirip DAN URL menunjuk satu tempat."""
    if skor_nama >= AMBANG_COCOK and "/maps/place/" in (url or ""):
        return "OK"
    if skor_nama >= 0.55:
        return "CEK"
    return "GAGAL"


def buka(pw, args):
    """Halaman baru: Brave lewat --cdp, atau profil login .browser-profile milik scrape_maps."""
    if args.cdp:
        browser = pw.chromium.connect_over_cdp(args.cdp)
        return None, browser.contexts[0].new_page()
    ctx, page, _ = sm.buka_browser(pw, SimpleNamespace(
        cdp=None, profile=args.profile, headless=False, brave=None))
    return ctx, page


class HalamanAkun(RuntimeError):
    """Google menampilkan halaman akun ("Pilih akun") alih-alih Maps."""


def _buka(page, url: str) -> None:
    """goto yang tidak gagal karena timeout: Maps sering tetap terisi walau DCL terlambat."""
    with contextlib.suppress(PWTimeout):
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(3200)
    if sm.di_halaman_akun(page):
        raise HalamanAkun(page.url)


def cari(page, kueri: str) -> list[dict]:
    url = ("https://www.google.com/maps/search/?api=1&query=" + quote(kueri) + "&hl=id&gl=ID")
    for _ in range(2):                      # sekali ulang bila halaman belum terisi
        _buka(page, url)
        kandidat = page.evaluate(JS_KANDIDAT) or []
        for k in kandidat:                  # bersihkan akhiran "·Link yang dibagikan"
            k["nama"] = re.split(r"\s*[·|]\s*", k["nama"])[0].strip()
        # Maps kadang langsung menampilkan satu tempat (panel/halaman), bukan daftar hasil
        judul = page.evaluate("() => (document.querySelector('h1')?.innerText || '').trim()")
        if judul and normal(judul) not in {"hasil", "results"}:
            kandidat.insert(0, {"nama": judul, "url": page.url})
        if kandidat:
            return kandidat
    return []


def resolusi_satu(page, row: dict) -> dict:
    """Tempat terbaik untuk satu kandidat: nama resmi, alamat, total ulasan, URL, skor, status."""
    kode, nama, kota = row["kode"], row["nama"], row["kota"]
    percobaan = [row.get("query") or f"{nama} {kota}", f"{nama} {kota}", nama]
    terbaik = None
    for kueri in dict.fromkeys(percobaan):
        for kand in cari(page, kueri):
            s = skor(nama, kand["nama"])
            if terbaik is None or s > terbaik["skor"]:
                terbaik = {"kode": kode, "nama_config": nama, "kueri": kueri,
                           "nama_maps": kand["nama"], "url": kand["url"], "skor": s}
        if terbaik and terbaik["skor"] >= AMBANG_COCOK:
            break
    if terbaik is None:
        terbaik = {"kode": kode, "nama_config": nama, "kueri": percobaan[0],
                   "nama_maps": "", "url": "", "skor": 0.0, "catatan": "tidak_ada_hasil"}

    # buka tempat terpilih: nama resmi (h1), alamat, total ulasan, URL tempat yang stabil
    terbaik["alamat"], terbaik["jumlah_ulasan"] = "", ""
    if terbaik["url"]:
        _buka(page, terbaik["url"])
        info = page.evaluate(sm.JS_INFO_TEMPAT) or {}
        if info.get("nama") and normal(info["nama"]) not in {"hasil", "results"}:
            terbaik["nama_maps"] = info["nama"]
            terbaik["skor"] = skor(nama, info["nama"])
        if "/maps/place/" in page.url:
            terbaik["url"] = page.url
        terbaik["alamat"] = (info.get("alamat") or page.evaluate(JS_ALAMAT) or "")[:80]
        terbaik["jumlah_ulasan"] = sm.jumlah_dari_teks(info.get("jumlah_ulasan_teks")) or ""
    terbaik["status"] = status_resolusi(terbaik["skor"], terbaik["url"])
    return terbaik


KOLOM_HASIL = ["kode", "nama_config", "nama_maps", "alamat", "jumlah_ulasan", "skor", "status",
               "catatan", "kueri", "url"]


def simpan_hasil(keluaran: list[dict]) -> None:
    """Tulis resolusi_tempat.csv (hasil lama dipertahankan); dipanggil setelah setiap kandidat."""
    gabung = {}
    if HASIL.exists():
        for r in csv.DictReader(HASIL.open(encoding="utf-8")):
            gabung[r["kode"]] = {k: r.get(k, "") for k in KOLOM_HASIL}
    for r in keluaran:
        gabung[r["kode"]] = {k: r.get(k, "") for k in KOLOM_HASIL}
    with HASIL.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=KOLOM_HASIL)
        w.writeheader()
        for kode in sorted(gabung):
            w.writerow(gabung[kode])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cdp", default=None, help="mis. http://127.0.0.1:9222 (bawaan: profil .browser-profile)")
    ap.add_argument("--profile", default=str(sm.PROFILE_DIR))
    ap.add_argument("--terapkan", action="store_true",
                    help="tulis url + nama_maps baris OK ke restaurants.csv (url kosong saja)")
    ap.add_argument("--timpa", action="store_true", help="dengan --terapkan: timpa url yang sudah ada")
    ap.add_argument("--hanya", default="", help="batasi kode, mis. r05,r11")
    ap.add_argument("--semua", action="store_true", help="ikutkan kandidat aktif=0")
    args = ap.parse_args()

    baris = list(csv.DictReader(CONFIG.open(encoding="utf-8")))
    pilih = {k.strip() for k in args.hanya.split(",") if k.strip()}
    keluaran: list[dict] = []
    kode_keluar = 0

    with sync_playwright() as pw:
        ctx, page = buka(pw, args)
        if not sm.buka_maps_cek_akun(page):
            print("Sesi meminta \"Pilih akun\" atau login. Jalankan:\n"
                  "    python scripts/scraping/scrape_maps.py --login\n"
                  "pilih akun sampai Google Maps terbuka, lalu ulangi skrip ini.", file=sys.stderr)
            if ctx is not None:
                ctx.close()
            return 2
        for row in baris:
            kode, nama = row["kode"], row["nama"]
            if pilih and kode not in pilih:
                continue
            if not pilih and not args.semua and row.get("aktif", "1").strip() in ("0", "false", "False"):
                continue
            try:
                terbaik = resolusi_satu(page, row)
            except HalamanAkun:
                print(f"GAGAL {kode}: Google menampilkan \"Pilih akun\". Berhenti; jalankan "
                      "`scrape_maps.py --login` lalu ulangi dengan --hanya untuk kode sisanya.",
                      file=sys.stderr)
                kode_keluar = 2
                break
            except Exception as exc:
                terbaik = {"kode": kode, "nama_config": nama, "nama_maps": "", "url": "", "skor": 0.0,
                           "alamat": "", "jumlah_ulasan": "", "status": "GAGAL",
                           "catatan": f"{type(exc).__name__}: {str(exc).splitlines()[0][:60]}"}
            keluaran.append(terbaik)
            simpan_hasil(keluaran)
            catatan = f" [{terbaik['catatan']}]" if terbaik.get("catatan") else ""
            print(f"{terbaik['status']:5} {kode} {nama[:28]:28} -> {terbaik['nama_maps'][:30]:30} "
                  f"skor={terbaik['skor']:.2f} ulasan={terbaik['jumlah_ulasan'] or '?':>6} "
                  f"| {terbaik['alamat'][:50]}{catatan}", flush=True)
        try:
            page.close()
            if ctx is not None:
                ctx.close()
        except Exception:
            pass

    print(f"\nTersimpan: {HASIL.relative_to(ROOT)} ({len(keluaran)} baris)")
    perlu_cek = [r for r in keluaran if r["status"] != "OK"]
    if perlu_cek:
        print("\nVerifikasi manual (buka Google Maps, cari restoran yang benar, isi kolom url +"
              " nama_maps di config/restaurants.csv, atau aktif=0 bila tidak ada):")
        for r in perlu_cek:
            print(f"  {r['status']:5} {r['kode']} {r['nama_config']}  (kandidat: {r['nama_maps'] or '-'})")

    if args.terapkan and keluaran:
        terapkan(baris, keluaran, timpa=args.timpa)
    return kode_keluar


def terapkan(baris: list[dict], keluaran: list[dict], *, timpa: bool = False) -> int:
    """Isi url + nama_maps untuk baris OK; kolom nama_maps ditambahkan bila belum ada."""
    kolom = list(baris[0].keys())
    if "nama_maps" not in kolom:
        kolom.insert(kolom.index("url") + 1 if "url" in kolom else len(kolom), "nama_maps")
    ok = {r["kode"]: r for r in keluaran if r["status"] == "OK"}
    n = 0
    for row in baris:
        row.setdefault("nama_maps", "")
        r = ok.get(row["kode"])
        if r and (timpa or not (row.get("url") or "").strip()):
            row["url"], row["nama_maps"] = r["url"], r["nama_maps"]
            n += 1
    with CONFIG.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=kolom)
        w.writeheader()
        w.writerows(baris)
    print(f"URL disematkan ke {CONFIG}: {n} restoran berstatus OK")
    return n


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    sys.exit(main())

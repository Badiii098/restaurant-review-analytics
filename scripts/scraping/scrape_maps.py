#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scraper ulasan publik Google Maps (Playwright).

Kenapa perlu login sekali?
    Sejak 2026 Google Maps menampilkan maksimum 10 ulasan untuk pengunjung
    yang belum masuk, lalu memasang dinding login ("Login untuk menikmati
    fitur terbaik dari Google Maps") ketika tombol "Lihat ulasan lainnya"
    diklik. Agar bisa menggulir seluruh ulasan per restoran, sesi harus
    sudah login. Login dilakukan SEKALI secara manual pada profil
    `.browser-profile/`; sesi tersimpan dan dipakai lagi pada run berikutnya.

Pemakaian
    # 1) login sekali (jendela terbuka; login manual; skrip menunggu)
    python scripts/scraping/scrape_maps.py --login

    # 2) uji 2 restoran x 60 ulasan berteks
    python scripts/scraping/scrape_maps.py --pilot

    # 3) pengambilan penuh sesuai config/restaurants.csv (boleh dicicil)
    python scripts/scraping/scrape_maps.py --only r01,r02,r03

Aturan berhenti (BAB III)
    Ulasan diurutkan "Terbaru" lalu digulir sampai 20 ulasan beruntun
    bertanggal sebelum awal rentang (``--sampai-tahun``, bawaan dari
    ``sampling.rentang_tahun`` = 2021), atau sampai ulasan habis. Batas
    pengaman: ``--maks-kartu`` (bawaan ``sampling.pengaman_kartu`` = 3000).
    Semua kartu disimpan, termasuk ulasan tanpa teks, agar dapat ditandai
    (bukan dihapus) oleh ``siapkan_ulasan.py``. Alasan berhenti dicatat di
    meta: batas_tahun | habis | macet | batas_pengaman | target; "macet" dan
    "batas_pengaman" membuat jumlah tersedia menjadi batas bawah (≥).

    # 4) memakai Brave yang sudah jalan dengan port debug
    brave-browser --remote-debugging-port=9222 --user-data-dir="$HOME/.config/brave-debug" &
    python scripts/scraping/scrape_maps.py --cdp http://127.0.0.1:9222 --limit 3

Keluaran
    data/raw/maps/<kode>_hasil.jsonl      satu baris = satu ulasan berkode acak (akumulatif, dedup isi ulasan)
    data/raw/maps/<kode>_hasil.meta.json  info tempat, alasan berhenti, aturan
    logs/scraping/run_<stempel>.json      ringkasan satu kali jalan
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import json
import random
import re
import shutil
import secrets
import subprocess
import sys
import urllib.request
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "src"))
from utils_teks import normalize_text, parse_date, parse_rating  # noqa: E402

from rra.io_layer.akuisisi import (  # noqa: E402
    AMBANG_COCOK,
    alasan_berhenti_habis,
    jumlah_dari_teks,
    kecocokan_nama,
    lewat_batas_tahun,
)

CONFIG = ROOT / "config" / "restaurants.csv"
RAW_DIR = ROOT / "data" / "raw" / "maps"
LOG_DIR = ROOT / "logs" / "scraping"
PROFILE_DIR = ROOT / ".browser-profile"

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/141.0.0.0 Safari/537.36")


# ---------------------------------------------------------------- utilitas ---
def slugify(text: str, maks: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s or "tempat")[:maks].strip("-")


def jitter(a: float = 1.4, b: float = 3.2) -> None:
    time.sleep(random.uniform(a, b))


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def baca_config(path: Path, only: set[str] | None, limit: int | None) -> list[dict]:
    with path.open(encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh)
                if (r.get("aktif", "1").strip() not in ("0", "false", "False"))]
    if only:
        rows = [r for r in rows if r["kode"] in only]
    if limit:
        rows = rows[:limit]
    return rows


# ------------------------------------------------------------ interaksi UI ---
JS_STATUS_HALAMAN = """
() => ({
  h1: ([...document.querySelectorAll('h1')][0]?.innerText || '').trim().slice(0, 40),
  tab: document.querySelectorAll('[role="tab"]').length,
  hasil: document.querySelectorAll('a[href*="/maps/place/"]:not([href*="accounts.google."])').length,
  tombol_ulasan: [...document.querySelectorAll('button')]
      .some(e => /^ulasan untuk|^ulasan/i.test((e.getAttribute('aria-label') || '').trim())),
})
"""

JS_URL_HASIL_PERTAMA = """
() => {
  const a = document.querySelector('a[href*="/maps/place/"]:not([href*="accounts.google."])');
  return a ? a.href : null;
}
"""

JS_KLIK_HASIL_PERTAMA = """
() => {
  const a = document.querySelector('a[href*="/maps/place/"]:not([href*="accounts.google."])');
  if (!a) return false;
  a.click();
  return true;
}
"""

JS_KLIK_TOMBOL_ULASAN = """
() => {
  const b = [...document.querySelectorAll('button')]
    .find(e => /^ulasan untuk|^ulasan$/i.test((e.getAttribute('aria-label') || '').trim()));
  if (!b) return false;
  b.click();
  return true;
}
"""

JS_KLIK_TAB_ULASAN = """
() => {
  const t = [...document.querySelectorAll('[role="tab"], button')]
    .find(e => /^ulasan/i.test((e.getAttribute('aria-label') || e.innerText || '').trim()));
  if (!t) return false;
  t.click();
  return true;
}
"""

JS_TUTUP_BANNER = """
() => {
  const b = document.querySelector('button[aria-label="Lihat lainnya"]');
  if (b && /tampilan terbatas/i.test(document.body.innerText)) { b.click(); return true; }
  return false;
}
"""

JS_BUKA_DAFTAR_PENUH = """
() => {
  const b = [...document.querySelectorAll('button')]
    .find(e => /lihat ulasan lainnya/i.test((e.innerText || '').trim()));
  if (!b) return false;
  b.scrollIntoView({block: 'center'});
  b.click();
  return true;
}
"""

JS_DIALOG_LOGIN = """
() => /login untuk menikmati fitur terbaik/i.test(document.body.innerText || '')
"""

JS_SORTIR_TERBARU = """
() => {
  const b = [...document.querySelectorAll('button')]
    .find(e => /urutkan ulasan/i.test(e.getAttribute('aria-label') || ''));
  if (!b) return false;
  b.click();
  return true;
}
"""

JS_PILIH_TERBARU = """
() => {
  const opsi = [...document.querySelectorAll('[role="menuitemradio"]')]
    .filter(e => { const r = e.getBoundingClientRect();
                   return r.width > 0 && r.height > 0 &&
                          /^terbaru$/i.test((e.innerText || '').trim()); });
  if (!opsi.length) return false;
  opsi[0].click();
  return true;
}
"""

JS_INFO_TEMPAT = """
() => {
  const judul = document.querySelector('h1');
  const alamat = document.querySelector('button[data-item-id="address"]');
  const rating = document.querySelector('div.F7nice span[aria-hidden="true"]');
  const jumlah = document.querySelector('div.F7nice span[aria-label*="ulasan"]');
  const kategori = document.querySelector('button[jsaction*="category"]');
  // total ulasan: "(1.234)" di samping rating; cadangan: aria-label "1.234 ulasan"
  let jumlahTeks = jumlah ? (jumlah.innerText.trim() || jumlah.getAttribute('aria-label')) : null;
  if (!jumlahTeks) {
    const label = [...document.querySelectorAll('[aria-label]')]
      .map(e => (e.getAttribute('aria-label') || '').trim())
      .find(l => /^[\\d.,\\s]+ulasan$/i.test(l));
    jumlahTeks = label || null;
  }
  return {
    nama: judul ? judul.innerText.trim() : null,
    alamat: alamat ? alamat.innerText
        .replace(/[\uE000-\uF8FF]/g, '')
        .replace(/\\s+/g, ' ')
        .replace(/^Alamat:\\s*/i, '')
        .trim() : null,
    rating: rating ? rating.innerText.trim() : null,
    jumlah_ulasan_teks: jumlahTeks,
    kategori: kategori ? kategori.innerText.trim() : null,
    url: location.href
  };
}
"""

#: Kartu ulasan teratas (bukan elemen bersarang ber-data-review-id) yang belum dipanen.
_JS_KARTU_BARU = """
  [...document.querySelectorAll('div[data-review-id]')]
    .filter(k => !k.dataset.rra && !(k.parentElement && k.parentElement.closest('div[data-review-id]')))
"""

#: Klik "Lainnya" di kartu yang belum dipanen agar teks panjang tidak terpotong.
JS_BUKA_TEKS_PANJANG = """
() => {
  let n = 0;
  for (const k of""" + _JS_KARTU_BARU + """) {
    for (const b of k.querySelectorAll('button')) {
      const label = (b.getAttribute('aria-label') || '').trim();
      const isi = (b.innerText || '').trim();
      if (b.classList.contains('w8nwRe') || /^(lihat lainnya|see more)$/i.test(label)
          || /^(lainnya|more)$/i.test(isi)) {
        if (b.getAttribute('aria-expanded') === 'true') continue;
        b.click(); n++;
      }
    }
  }
  return n;
}
"""

#: Panen bertahap: hanya kartu baru, lalu tandai data-rra agar tidak dibaca ulang.
#:
#: Proposal subbab 3.1.3: yang diambil hanya teks ulasan, rating bintang, dan
#: penanda tanggal. Nama penulis, foto profil, tautan profil, ID ulasan Google,
#: balasan pemilik, dan jumlah suka tidak dibaca. ``urut`` adalah nomor urut
#: kartu yang diberikan skrip ini sendiri (bukan dari Google) agar kartu yang
#: sama tidak dipanen dua kali. ``terjemahan`` hanya memeriksa keberadaan
#: penanda "Diterjemahkan oleh Google" untuk kriteria inklusi berbahasa Indonesia.
JS_AMBIL_ULASAN = """
() => {
  window.__rraUrut = window.__rraUrut || 0;
  const PENANDA = /^(diterjemahkan oleh google|translated by google)/i;
  const PEMILIK = /^((respons|tanggapan|balasan) dari pemilik|response from the owner)/i;
  return (""" + _JS_KARTU_BARU + """).map(k => {
    const ratingEl = k.querySelector('span[role="img"][aria-label]');
    // Balasan pemilik memakai kelas teks yang sama dengan ulasan. Bila pelanggan tidak
    // menulis teks, elemen pertama justru milik balasan, jadi blok balasan dilewati.
    const balasan = [...k.querySelectorAll('.CDe7pd')];
    for (const e of k.querySelectorAll('span, div')) {
      if (e.children.length || !PEMILIK.test((e.textContent || '').trim())) continue;
      let blok = e.parentElement;
      while (blok && blok !== k && !blok.querySelector('.wiI7pd')) blok = blok.parentElement;
      if (blok && blok !== k) balasan.push(blok);
    }
    const teksEl = [...k.querySelectorAll('.wiI7pd'), ...k.querySelectorAll('.MyEned span')]
      .find(e => !balasan.some(b => b.contains(e)));
    const tgl = k.querySelector('span.rsqaWe');
    const terjemahan = [...k.querySelectorAll('span, div, button')]
      .some(e => e.children.length === 0 && PENANDA.test((e.textContent || '').trim()));
    window.__rraUrut += 1;
    k.dataset.rra = String(window.__rraUrut);
    return {
      urut: window.__rraUrut,
      rating_label: ratingEl ? ratingEl.getAttribute('aria-label') : '',
      tanggal_teks: tgl ? tgl.innerText.trim() : '',
      teks: teksEl ? teksEl.innerText.replace(/\\n+/g, ' ').trim() : '',
      terjemahan: terjemahan ? 1 : 0
    };
  });
}
"""


def kunci_isi(item: dict) -> tuple:
    """Kunci identitas ulasan tanpa ID Google: teks, rating, dan penanda tanggal.

    Ulasan tanpa teks tidak dapat dibedakan dari isinya, sehingga memakai
    nomor urut kartu; ulasan semacam itu tidak dipakai analisis (tanpa_teks).
    """
    teks = (item.get("teks") or "").strip()
    if not teks:
        return ("#", item.get("urut"))
    return (teks, item.get("rating_label") or "", item.get("tanggal_teks") or "")


def kode_acak() -> str:
    """Kode ulasan acak (proposal subbab 3.1.3), tidak dapat ditelusuri ke Google."""
    return "u" + secrets.token_hex(8)

JS_SCROLLER = """
() => {
  const c = [...document.querySelectorAll('div')].filter(e => {
    const s = getComputedStyle(e);
    return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 60;
  }).sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
  if (!c) return null;
  const r = c.getBoundingClientRect();
  return {x: r.x + r.width / 2, y: r.y + r.height / 2,
          sh: c.scrollHeight, ch: c.clientHeight, top: Math.round(c.scrollTop)};
}
"""

JS_GULIR_SEKALI = """
() => {
  const n = document.querySelector('div[data-review-id]');
  if (!n) { window.scrollBy(0, 2200); return -1; }
  let el = n.parentElement;
  while (el && el !== document.body) {
    const s = getComputedStyle(el);
    if (/(auto|scroll)/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 40) break;
    el = el.parentElement;
  }
  if (el && el !== document.body) { el.scrollTop = el.scrollTop + el.clientHeight * 0.9; }
  else { window.scrollBy(0, 2200); }
  return el ? el.scrollTop : 0;
}
"""


# -------------------------------------------------------------- infrastruktur ---
def matikan_brave_lama(profil: str) -> int:
    """Matikan proses Brave yang memakai profil ini (mis. sisa crash tanpa port debug)."""
    import os
    profil = str(Path(profil).expanduser())
    dibunuh = 0
    for pid_dir in Path("/proc").iterdir():
        if not pid_dir.name.isdigit():
            continue
        pid = int(pid_dir.name)
        if pid == os.getpid():
            continue
        try:
            argv = (pid_dir / "cmdline").read_bytes().split(b"\x00")
        except OSError:
            continue
        if not argv or not argv[0]:
            continue
        exe = Path(argv[0].decode("utf-8", "ignore")).name
        if not exe.startswith("brave"):
            continue
        cmd = b" ".join(argv).decode("utf-8", "ignore")
        if profil in cmd:
            try:
                os.kill(pid, 15)
                dibunuh += 1
            except OSError:
                pass
    return dibunuh


def cdp_hidup(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def pastikan_brave(args) -> bool:
    """Pastikan endpoint CDP hidup; hidupkan Brave (start_new_session) bila mati."""
    if not args.cdp:
        return True
    port = urlparse(args.cdp).port or 9222
    if cdp_hidup(port):
        return True
    exe = args.brave or shutil.which("brave-browser") or shutil.which("brave")
    if not exe:
        print("      (browser) Brave tidak ditemukan, tidak bisa menghidupkan ulang", flush=True)
        return False
    sisa = matikan_brave_lama(args.profile)
    if sisa:
        print(f"      (browser) {sisa} proses Brave lama dimatikan", flush=True)
        time.sleep(3)
    print(f"      (browser) CDP mati — menghidupkan ulang Brave di port {port}", flush=True)
    subprocess.Popen(
        [exe, f"--remote-debugging-port={port}",
         f"--user-data-dir={Path(args.profile).expanduser()}",
         "--no-first-run", "--no-default-browser-check"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    for _ in range(40):
        time.sleep(1)
        if cdp_hidup(port):
            time.sleep(2)
            return True
    print("      (browser) Brave tidak merespons setelah 40 detik", flush=True)
    return False


def buka_browser(pw, args):
    """Kembalikan (context, page, mode)."""
    if args.cdp:
        browser = pw.chromium.connect_over_cdp(args.cdp)
        ctx = browser.contexts[0]
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        return ctx, page, f"cdp:{args.cdp}"

    opts = dict(
        user_data_dir=str(Path(args.profile).expanduser()),
        headless=args.headless,
        locale="id-ID",
        viewport={"width": 1400, "height": 950},
        user_agent=UA,
        ignore_default_args=["--enable-automation"],
        args=["--lang=id-ID", "--no-first-run", "--disable-blink-features=AutomationControlled"],
    )
    if args.brave:
        opts["executable_path"] = args.brave
        mode = f"brave:{args.brave}"
    else:
        mode = "chromium"
    # Chromium menolak/menutup diri bila profil masih dikunci proses lama
    for f in Path(opts["user_data_dir"]).glob("Singleton*"):
        try:
            f.unlink()
        except OSError:
            pass
    ctx = pw.chromium.launch_persistent_context(**opts)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return ctx, page, mode


COOKIE_LOGIN = {"SID", "SAPISID", "__Secure-1PSID", "__Secure-3PSID"}
MAPS_URL = "https://www.google.com/maps?hl=id&gl=ID"

#: Halaman akun Google (mis. "Pilih akun") yang menggantikan Maps saat sesi minta dipilih ulang.
JS_HALAMAN_AKUN = """
() => /^(pilih akun|choose an account|login|masuk|sign in)$/i
        .test(((document.querySelector('h1') || {}).innerText || '').trim())
"""


def di_halaman_akun(page) -> bool:
    """Benar bila halaman yang tampil adalah halaman akun Google, bukan Maps.

    Cookie login bisa tetap ada sementara Google meminta "Pilih akun"; tanpa
    pemeriksaan ini scraper menghabiskan restoran berikutnya dengan 0 ulasan.
    """
    try:
        if "accounts.google.com" in (page.url or ""):
            return True
        return bool(page.evaluate(JS_HALAMAN_AKUN))
    except Exception:
        return False


def buka_maps_cek_akun(page) -> bool:
    """Buka beranda Maps; benar bila Maps tampil normal (bukan halaman akun)."""
    with contextlib.suppress(PWTimeout):
        page.goto(MAPS_URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(2500)
    return not di_halaman_akun(page)


def sudah_login(ctx, page=None) -> bool:
    """Login dinilai dari cookie sesi Google (andal) + verifikasi halaman."""
    try:
        nama = {c["name"] for c in ctx.cookies("https://www.google.com")}
        if nama & COOKIE_LOGIN:
            return True
    except Exception:
        pass
    if page is None:
        return False
    try:
        return bool(page.evaluate(
            '() => !!document.querySelector(\'a[href*="SignOutOptions"]\')'))
    except Exception:
        return False


def tab_ulasan(page) -> bool:
    """Aktifkan tab Ulasan; tunggu elemennya muncul, lalu coba tombol 'Ulasan untuk ...'."""
    try:
        page.wait_for_selector('[role="tab"], a[href*="/maps/place/"]:not([href*="accounts.google."])', timeout=15000)
    except PWTimeout:
        pass
    for _ in range(4):
        try:
            if page.evaluate(JS_KLIK_TAB_ULASAN):
                page.wait_for_timeout(2200)
                return True
            if page.evaluate(JS_KLIK_TOMBOL_ULASAN):
                page.wait_for_timeout(2500)
                return True
        except Exception:
            pass
        page.wait_for_timeout(1200)
    return False


def siapkan_daftar(page) -> dict:
    """Buka daftar ulasan penuh. Kembalikan status langkah."""
    status = {"banner_ditutup": False, "klik_daftar_penuh": False, "perlu_login": False}
    page.wait_for_timeout(1200)
    try:
        status["banner_ditutup"] = bool(page.evaluate(JS_TUTUP_BANNER))
    except Exception:
        pass
    page.wait_for_timeout(800)
    page.wait_for_timeout(600)
    try:
        status["perlu_login"] = bool(page.evaluate(JS_DIALOG_LOGIN))
    except Exception:
        pass
    return status


JS_MENU_TERBUKA = """
() => [...document.querySelectorAll('[role="menu"]')]
        .filter(e => { const r = e.getBoundingClientRect();
                       return r.width > 0 && r.height > 0; }).length
"""


def sortir_terbaru(page, verbose: bool = True) -> bool:
    """Klik 'Urutkan ulasan' -> 'Terbaru'. Diulang sampai menu benar-benar muncul."""
    for attempt in range(1, 4):
        try:
            if not page.evaluate(JS_SORTIR_TERBARU):
                page.wait_for_timeout(1500)
                continue
            page.wait_for_timeout(1300)
            if page.evaluate(JS_MENU_TERBUKA) == 0:
                if verbose:
                    print(f"      (sortir) menu belum muncul, coba lagi ({attempt})", flush=True)
                continue
            if not page.evaluate(JS_PILIH_TERBARU):
                continue
            page.wait_for_timeout(3200)
            try:
                page.keyboard.press("Escape")   # pastikan overlay menu tidak menahan roda mouse
            except Exception:
                pass
            page.wait_for_timeout(600)
            if page.evaluate(JS_MENU_TERBUKA) == 0:
                if verbose:
                    print("      sortir: Terbaru", flush=True)
                return True
        except Exception:
            page.wait_for_timeout(1000)
    if verbose:
        print("      (peringatan) sortir 'Terbaru' gagal; memakai urutan bawaan", flush=True)
    return False


def panen(page) -> list[dict]:
    """Kartu baru saja; tombol "Lainnya" diklik lebih dulu agar teks utuh."""
    try:
        if page.evaluate(JS_BUKA_TEKS_PANJANG):
            page.wait_for_timeout(450)
        return page.evaluate(JS_AMBIL_ULASAN) or []
    except Exception:
        return []


def kumpulkan(page, *, sampai_tahun: int, maks_kartu: int, max_scroll: int,
              target: int | None = None, hari_ini: date | None = None,
              jumlah_google: int | None = None, simpan_antara=None, tiap: int = 500,
              jeda: tuple[float, float] = (1.1, 1.8), verbose: bool = True):
    """Gulir panel ulasan dengan roda mouse sesuai aturan berhenti BAB III.

    Google Maps hanya memuat batch ulasan berikutnya bila menerima event wheel
    asli di atas panel; menyetel scrollTop / window.scrollBy tidak memicu
    pemuatan. Semua kartu disimpan, termasuk yang tanpa teks.

    Berhenti (``stat["berhenti"]``):
      target          ``target`` ulasan berteks tercapai (mode --pilot)
      batas_tahun     20 ulasan beruntun bertanggal sebelum ``sampai_tahun``
      batas_pengaman  ``maks_kartu`` kartu atau ``max_scroll`` gulir tercapai
      habis / macet   tidak ada kartu baru; "macet" bila masih jauh di bawah
                      ``jumlah_google`` (total ulasan yang ditampilkan Google)
    """
    hari_ini = hari_ini or datetime.now(timezone.utc).date()
    kumpulan: dict[str, dict] = {}
    tanggal: list[date | None] = []
    sejak_simpan = 0

    def serap() -> int:
        baru = 0
        for item in panen(page):
            kunci = kunci_isi(item)
            if kunci not in kumpulan:
                kumpulan[kunci] = item
                tanggal.append(parse_date(item.get("tanggal_teks", ""), hari_ini)[0])
                baru += 1
        return baru

    def berteks() -> int:
        return sum(1 for r in kumpulan.values() if (r.get("teks") or "").strip())

    def stat(gulir: int, berhenti: str | None) -> dict:
        terbaca = [t for t in tanggal if t is not None]
        return {"gulir": gulir, "kartu": len(kumpulan), "berteks": berteks(),
                "tanggal_tertua": min(terbaca).isoformat() if terbaca else None,
                "berhenti": berhenti, "macet": berhenti in {"habis", "macet"}}

    def alasan(gulir: int, macet: int) -> str | None:
        if target and berteks() >= target:
            return "target"
        if lewat_batas_tahun(tanggal, sampai_tahun):
            return "batas_tahun"
        if len(kumpulan) >= maks_kartu or gulir >= max_scroll:
            return "batas_pengaman"
        if macet >= 6:              # ~10 detik tanpa kartu baru -> daftar habis
            return alasan_berhenti_habis(len(kumpulan), jumlah_google)
        return None

    serap()
    kotak = page.evaluate(JS_SCROLLER)
    if not kotak:
        return list(kumpulan.values()), {**stat(0, "panel_tidak_ada"), "sebab": "panel_tidak_ada"}
    page.mouse.move(kotak["x"], kotak["y"])

    macet = 0
    gulir = 0
    berhenti = alasan(gulir, macet)
    while berhenti is None:
        gulir += 1
        page.mouse.wheel(0, 1900)
        page.wait_for_timeout(int(random.uniform(*jeda) * 1000))
        baru = serap()
        sejak_simpan += baru
        if baru:
            macet = 0
        else:
            macet += 1
            if macet == 3:          # pancing pemuatan ulang: naik sedikit lalu turun
                page.mouse.wheel(0, -700)
                page.wait_for_timeout(int(random.uniform(*jeda) * 1000))
        if verbose and gulir % 25 == 0:
            st = stat(gulir, None)
            print(f"      gulir {gulir}: {st['kartu']} kartu, {st['berteks']} berteks, "
                  f"tertua {st['tanggal_tertua']}", flush=True)
        if simpan_antara and sejak_simpan >= tiap:
            simpan_antara(list(kumpulan.values()), stat(gulir, None))
            sejak_simpan = 0
        berhenti = alasan(gulir, macet)
    if verbose:
        print(f"      berhenti: {berhenti} ({len(kumpulan)} kartu, {gulir} gulir)", flush=True)
    return list(kumpulan.values()), stat(gulir, berhenti)


# -------------------------------------------------------------- per restoran ---
def cek_tempat(row: dict, nama_maps: str | None) -> dict:
    """Bandingkan judul tempat di Maps dengan ``nama_maps`` terverifikasi (atau ``nama``)."""
    acuan = (row.get("nama_maps") or "").strip() or row.get("nama", "")
    skor = kecocokan_nama(acuan, nama_maps)
    return {"acuan": acuan, "nama_maps": nama_maps, "skor": skor, "cocok": skor >= AMBANG_COCOK}


def ambil_restoran(page, row: dict, aturan: dict, simpan_antara=None) -> dict:
    """Satu restoran. ``aturan``: sampai_tahun, maks_kartu, max_scroll, target (opsional),
    izinkan_kueri (bawaan salah: tempat harus disematkan lewat kolom ``url``)."""
    kode = row["kode"]
    if not (row.get("url") or "").strip().startswith("http") and not aturan.get("izinkan_kueri"):
        print(f"  [{kode}] dilewati: kolom url belum diisi (jalankan resolve_tempat.py)", flush=True)
        return {"kode": kode, "status": "url_belum_diverifikasi", "jumlah": 0, "data": [], "info": {}}
    kueri = (row.get("url") or "").strip() or row["query"]
    url = kueri if kueri.startswith("http") else (
        "https://www.google.com/maps/search/?api=1&query="
        + kueri.replace(" ", "%20") + "&hl=id&gl=ID")

    print(f"  [{kode}] buka: {row['nama']}", flush=True)
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(random.randint(2600, 3600))

    for percobaan in range(1, 4):
        if di_halaman_akun(page):
            break
        status = page.evaluate(JS_STATUS_HALAMAN) or {}
        judul = (status.get("h1") or "").strip().lower()
        di_daftar = bool(status.get("hasil")) or judul in {"hasil", "results"}
        if status.get("tab") and not di_daftar:     # benar-benar di halaman tempat
            break
        if di_daftar:                               # daftar hasil -> buka URL tempat
            url_tempat = page.evaluate(JS_URL_HASIL_PERTAMA)
            if url_tempat:
                print("      (resolver) daftar hasil -> buka URL tempat", flush=True)
                page.goto(url_tempat, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(3800)
                try:
                    page.wait_for_selector('[role="tab"]', timeout=12000)
                except PWTimeout:
                    pass
                continue
        print(f"      (resolver) halaman belum siap, muat ulang ({percobaan})", flush=True)
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3200)

    if di_halaman_akun(page):
        print("      Google menampilkan halaman akun (\"Pilih akun\"), bukan Maps", flush=True)
        return {"kode": kode, "status": "perlu_login", "jumlah": 0, "data": [],
                "info": {"nama": None, "halaman": "akun", "url": page.url}}
    info = page.evaluate(JS_INFO_TEMPAT) or {}
    if not info.get("nama"):
        try:
            info["nama"] = (page.evaluate(JS_STATUS_HALAMAN) or {}).get("h1", "")
        except Exception:
            pass
    tempat = cek_tempat(row, info.get("nama"))
    info["kecocokan"] = tempat
    if not tempat["cocok"]:
        print(f"      tempat TIDAK cocok: Maps \"{tempat['nama_maps']}\" vs \"{tempat['acuan']}\" "
              f"(skor {tempat['skor']:.2f}); ulasan tidak diambil", flush=True)
        return {"kode": kode, "status": "tempat_tidak_cocok", "jumlah": 0, "data": [], "info": info}
    if not tab_ulasan(page):
        return {"kode": kode, "status": "tab_ulasan_gagal", "jumlah": 0, "data": [], "info": info}

    terurut = sortir_terbaru(page)
    siap = siapkan_daftar(page)
    siap["sortir_terbaru"] = terurut
    if siap["perlu_login"]:
        data, stat = kumpulkan(page, sampai_tahun=aturan["sampai_tahun"], maks_kartu=10,
                               max_scroll=3, verbose=False)
        return {"kode": kode, "status": "perlu_login", "jumlah": len(data), "data": data,
                "info": info, "stat": stat, "siap": siap}

    antara = None
    if simpan_antara:
        def antara(data, stat):
            simpan_antara({"kode": kode, "status": "berjalan", "jumlah": len(data), "data": data,
                           "info": info, "stat": stat, "siap": siap})
    def ambil():
        return kumpulkan(page, sampai_tahun=aturan["sampai_tahun"],
                         maks_kartu=aturan["maks_kartu"], max_scroll=aturan["max_scroll"],
                         target=aturan.get("target"),
                         jumlah_google=jumlah_dari_teks(info.get("jumlah_ulasan_teks")),
                         simpan_antara=antara)

    data, stat = ambil()
    if stat.get("berhenti") == "macet" and len(data) < 50:
        # daftar sering tertahan di 10 kartu pertama: muat ulang tempat lalu ulangi sekali
        print(f"      macet di {len(data)} kartu; muat ulang dan ulangi sekali", flush=True)
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(random.randint(3200, 4200))
        if tab_ulasan(page):
            terurut = sortir_terbaru(page)
            siap["sortir_terbaru"] = terurut
            siap["diulang"] = True
            data2, stat2 = ambil()
            if len(data2) >= len(data):
                data, stat = data2, stat2
    return {"kode": kode, "status": status_dari(stat.get("berhenti"), data, terurut),
            "jumlah": len(data), "data": data, "info": info, "stat": stat, "siap": siap}


def status_dari(berhenti: str | None, data: list, terurut: bool = True) -> str:
    """ok bila seluruh ulasan dalam rentang terambil; selain itu nama alasannya."""
    if not data:
        return "kosong"
    if not terurut:
        return "tidak_terurut"      # aturan batas tahun tidak sah tanpa urutan "Terbaru"
    if berhenti in {"batas_tahun", "habis", "target"}:
        return "ok"
    return berhenti or "kurang"


def tulis_hasil(kode: str, nama: str, hasil: dict, aturan: dict) -> Path:
    slug = slugify((hasil.get("info") or {}).get("nama") or nama)
    base = RAW_DIR / f"{kode}_hasil"           # kanonik, stabil lintas run
    berkas_lama = sorted(RAW_DIR.glob(f"{kode}_*.jsonl"))
    base.parent.mkdir(parents=True, exist_ok=True)
    ambil_pada = now_iso()
    hari_ini = datetime.now(timezone.utc).date()

    baris = []
    for i, r in enumerate(hasil["data"], 1):
        rating = parse_rating(r.get("rating_label", ""))
        rating = int(rating) if rating is not None else None
        tanggal, presisi = parse_date(r.get("tanggal_teks", ""), hari_ini)
        baris.append({
            "kode_restoran": kode,
            "nama_restoran_config": nama,
            "nama_tempat_maps": (hasil.get("info") or {}).get("nama"),
            "alamat": (hasil.get("info") or {}).get("alamat"),
            "kota": hasil.get("kota"),
            "kategori_config": hasil.get("kategori"),
            "peringkat_ke": i,
            "review_id": kode_acak(),
            "rating": rating,
            "rating_label": r.get("rating_label"),
            "tanggal_teks": r.get("tanggal_teks"),
            "tanggal": tanggal.isoformat() if tanggal else None,
            "tanggal_presisi": presisi,
            "teks": r.get("teks"),
            "teks_normal": normalize_text(r.get("teks") or ""),
            "terjemahan": r.get("terjemahan", 0),
            "sumber_url": (hasil.get("info") or {}).get("url"),
            "diambil_pada": ambil_pada,
        })

    # gabung dengan hasil run sebelumnya (akumulatif, dedup per isi ulasan)
    lama = []
    for berkas in berkas_lama:
        with berkas.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        lama.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    nama_kini = (hasil.get("info") or {}).get("nama")
    if nama_kini:                   # jangan campur ulasan dari tempat lain (run tanpa URL)
        lama = [b for b in lama if not b.get("nama_tempat_maps") or b["nama_tempat_maps"] == nama_kini]
    # Tanpa ID Google, ulasan yang sama dari run sebelumnya dikenali dari isinya.
    def kunci_baris(b: dict) -> tuple | None:
        teks = (b.get("teks") or "").strip()
        return (teks, b.get("rating"), b.get("tanggal")) if teks else None

    sudah = {kunci_baris(b) for b in lama} - {None}
    gabung = lama + [b for b in baris if kunci_baris(b) is None or kunci_baris(b) not in sudah]
    for i, b in enumerate(gabung, 1):
        b["peringkat_ke"] = i
    baris = gabung
    hasil["jumlah"] = len(gabung)

    if hasil["data"]:               # run gagal (0 kartu) tidak menimpa hasil sebelumnya
        with base.with_suffix(".jsonl").open("w", encoding="utf-8") as fh:
            for b in baris:
                fh.write(json.dumps(b, ensure_ascii=False) + "\n")

    meta = {
        "kode": kode,
        "nama_config": nama,
        "aturan": {k: aturan.get(k) for k in ("sampai_tahun", "maks_kartu", "max_scroll", "target")},
        "terkumpul": len(baris),
        "status": hasil["status"],
        "berhenti": (hasil.get("stat") or {}).get("berhenti"),
        "kartu": (hasil.get("stat") or {}).get("kartu"),
        "berteks": (hasil.get("stat") or {}).get("berteks"),
        "tanggal_tertua": (hasil.get("stat") or {}).get("tanggal_tertua"),
        "info_tempat": hasil.get("info") or {},
        "statistik_gulir": hasil.get("stat") or {},
        "siap": hasil.get("siap") or {},
        "diambil_pada": ambil_pada,
    }
    base.with_suffix(".meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return base.with_suffix(".jsonl")


# --------------------------------------------------------------------- main ---
def aturan_config() -> tuple[int, int]:
    """(tahun awal rentang, batas pengaman kartu) dari config/default.yaml."""
    from rra.config import Config
    cfg = Config.load(root=ROOT)
    rentang = cfg.get("sampling.rentang_tahun", [2021, 2026])
    return int(rentang[0]), int(cfg.get("sampling.pengaman_kartu", 3000))


def main() -> int:
    ap = argparse.ArgumentParser(description="Scraper ulasan Google Maps (Playwright)")
    ap.add_argument("--config", default=str(CONFIG))
    rentang, pengaman = aturan_config()
    ap.add_argument("--sampai-tahun", type=int, default=rentang,
                    help=f"berhenti setelah ulasan sebelum tahun ini muncul (bawaan {rentang})")
    ap.add_argument("--maks-kartu", type=int, default=pengaman,
                    help=f"batas pengaman kartu ulasan per restoran (bawaan {pengaman})")
    ap.add_argument("--target", type=int, default=None,
                    help="berhenti setelah N ulasan berteks (bawaan: tidak ada, pakai aturan tahun)")
    ap.add_argument("--max-scroll", type=int, default=1500, help="batas pengaman jumlah gulir")
    ap.add_argument("--izinkan-kueri", action="store_true",
                    help="khusus uji: izinkan restoran tanpa url (cari berdasarkan nama)")
    ap.add_argument("--limit", type=int, default=None, help="batasi jumlah restoran")
    ap.add_argument("--only", default=None, help="kode restoran, mis. r01,r04")
    ap.add_argument("--pilot", action="store_true", help="2 restoran x 60 ulasan berteks")
    ap.add_argument("--login", action="store_true",
                    help="buka jendela untuk login manual, lalu keluar")
    ap.add_argument("--login-wait", type=int, default=300,
                    help="detik menunggu login selesai (mode --login)")
    ap.add_argument("--profile", default=str(PROFILE_DIR))
    ap.add_argument("--brave", default=None, help="path Brave, mis. /usr/bin/brave-browser")
    ap.add_argument("--cdp", default=None, help="mis. http://127.0.0.1:9222")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--jeda", type=float, default=4.0, help="jeda antar restoran (detik)")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    aturan = {"sampai_tahun": args.sampai_tahun, "maks_kartu": args.maks_kartu,
              "max_scroll": args.max_scroll, "target": 60 if args.pilot else args.target,
              "izinkan_kueri": args.izinkan_kueri or args.pilot}
    only = {s.strip() for s in args.only.split(",")} if args.only else None
    limit = 2 if args.pilot else args.limit
    rows = baca_config(Path(args.config), only, limit)
    if not rows:
        print("Tidak ada restoran pada config.", file=sys.stderr)
        return 1

    ringkasan = {"mulai": now_iso(), "mode": None, "aturan": aturan,
                 "restoran": [], "status": "berjalan"}
    kode_keluar = 0

    with sync_playwright() as pw:
        pastikan_brave(args)
        ctx, page, mode = buka_browser(pw, args)
        ringkasan["mode"] = mode
        print(f"Browser: {mode}", flush=True)

        if args.login:
            page.goto("https://accounts.google.com/ServiceLogin?hl=id"
                      "&continue=https%3A%2F%2Fwww.google.com%2Fmaps%3Fhl%3Did",
                      wait_until="domcontentloaded", timeout=60000)
            print("\n>>> Jendela browser terbuka pada halaman login Google.")
            print(">>> Masukkan email + sandi DI JENDELA ITU (jangan di chat).")
            print(">>> Jendela TIDAK akan tertutup sendiri sampai login terdeteksi.")
            print(f">>> Menunggu maksimum {args.login_wait} detik...\n", flush=True)
            batas = time.time() + args.login_wait
            ok = False
            try:
                while time.time() < batas:
                    if sudah_login(ctx, page):
                        ok = True
                        break
                    page.wait_for_timeout(2500)
            except Exception as exc:  # jendela ditutup pengguna / browser crash
                print(f"Jendela ditutup sebelum login terdeteksi "
                      f"({type(exc).__name__}).", flush=True)
                ok = False
            if ok:
                try:
                    if not buka_maps_cek_akun(page):
                        print(">>> Google meminta PILIH AKUN: klik akun Anda di jendela itu.",
                              flush=True)
                        ok = False
                        while time.time() < batas + 120:
                            page.wait_for_timeout(2500)
                            if not di_halaman_akun(page) and buka_maps_cek_akun(page):
                                ok = True
                                break
                except Exception as exc:
                    print(f"Jendela ditutup sebelum akun dipilih ({type(exc).__name__}).",
                          flush=True)
                    ok = False
            if ok:
                print("Login terdeteksi dan Google Maps terbuka normal. Sesi tersimpan pada profil "
                      f"{Path(args.profile).name}/", flush=True)
            else:
                print("Login belum selesai (belum login atau akun belum dipilih). "
                      "Jalankan --login lagi.", flush=True)
            try:
                ctx.close()
            except Exception:
                pass
            return 0 if ok else 2

        if not sudah_login(ctx, page):
            print("PERINGATAN: sesi belum login — Google membatasi 10 ulasan per tempat.",
                  flush=True)
        if not buka_maps_cek_akun(page):
            print("\nGoogle menampilkan halaman akun (\"Pilih akun\"), bukan Maps.\n"
                  "Jalankan `--login`, pilih akun sampai Maps terbuka, lalu ulangi run ini.",
                  flush=True)
            ringkasan["status"] = "butuh_login"
            kode_keluar = 3
            rows = []

        for i, row in enumerate(rows, 1):
            print(f"\n({i}/{len(rows)}) {row['kode']} — {row['nama']}", flush=True)
            hasil = None
            for percobaan in range(1, 4):
                try:
                    hasil = ambil_restoran(
                        page, row, aturan,
                        simpan_antara=lambda h, r=row: tulis_hasil(
                            r["kode"], r["nama"], {**h, "kota": r.get("kota"),
                                                   "kategori": r.get("kategori")}, aturan))
                    break
                except Exception as exc:  # noqa: BLE001
                    jenis = type(exc).__name__
                    print(f"      error ({percobaan}/3): {jenis}: {str(exc)[:80]}", flush=True)
                    if percobaan == 3:
                        hasil = {"kode": row["kode"], "status": f"error:{jenis}",
                                 "jumlah": 0, "data": [], "info": {}}
                        break
                    try:
                        ctx.close()
                    except Exception:
                        pass
                    if not pastikan_brave(args):
                        hasil = {"kode": row["kode"], "status": "error:browser_mati",
                                 "jumlah": 0, "data": [], "info": {}}
                        break
                    time.sleep(random.uniform(3, 6))
                    try:
                        ctx, page, mode = buka_browser(pw, args)
                    except Exception as exc2:
                        print(f"      (browser) gagal sambung ulang: {type(exc2).__name__}",
                              flush=True)
                        hasil = {"kode": row["kode"], "status": "error:browser_mati",
                                 "jumlah": 0, "data": [], "info": {}}
                        break
            hasil["kota"] = row.get("kota")
            hasil["kategori"] = row.get("kategori")
            path = tulis_hasil(row["kode"], row["nama"], hasil, aturan)
            berhenti = (hasil.get("stat") or {}).get("berhenti")
            print(f"      status={hasil['status']} berhenti={berhenti} "
                  f"jumlah={hasil['jumlah']} -> {path.name}", flush=True)
            ringkasan["restoran"].append({
                "kode": row["kode"], "nama": row["nama"], "status": hasil["status"],
                "berhenti": berhenti, "terkumpul": hasil["jumlah"], "berkas": path.name,
            })
            if hasil["status"] == "perlu_login":
                kode_keluar = 3
                ringkasan["status"] = "butuh_login"
                print("\nSesi perlu login: Google menampilkan dinding login atau \"Pilih akun\".\n"
                      "Jalankan `--login` (pilih akun sampai Maps terbuka), lalu ulangi run ini "
                      "untuk restoran yang belum selesai.", flush=True)
                break
            if i < len(rows):
                jitter(args.jeda, args.jeda + 3)

        try:
            ctx.close()
        except Exception:
            pass

    ringkasan["selesai"] = now_iso()
    ringkasan["total_terkumpul"] = sum(r["terkumpul"] for r in ringkasan["restoran"])
    if ringkasan["status"] == "berjalan":
        ringkasan["status"] = "ok"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = LOG_DIR / f"run_{stamp}.json"
    out.write_text(json.dumps(ringkasan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRingkasan: {out}")
    print(f"Total terkumpul: {ringkasan['total_terkumpul']} ulasan")
    return kode_keluar


if __name__ == "__main__":
    from rra.keluaran import pakai_utf8

    pakai_utf8()
    raise SystemExit(main())

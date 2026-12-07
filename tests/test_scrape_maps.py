"""Aturan berhenti scraper pada panel ulasan tiruan (FR-01, BAB III akuisisi data).

Halaman tiruan meniru struktur kartu ulasan Google Maps: setiap event ``wheel``
memuat 20 kartu berikutnya, urut "Terbaru" dengan tanggal relatif. Selector
Google Maps yang asli tetap perlu dibuktikan dengan uji kecil di mesin yang
sudah login (lihat docs/AKUISISI_DATA.md).
"""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

pytestmark = pytest.mark.kasus("U-09")

ROOT = Path(__file__).resolve().parents[1]
HARI_INI = date(2026, 12, 7)
JEDA = (0.05, 0.08)


def _modul():
    spec = importlib.util.spec_from_file_location(
        "scrape_maps_uji", ROOT / "scripts" / "scraping" / "scrape_maps.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _tanggal(i: int, n_baru: int) -> str:
    """Kartu ke-i: n_baru pertama dalam rentang (urut menurun), sisanya "6 tahun lalu"."""
    if i >= n_baru:
        return "6 tahun lalu"
    if i < 4:
        return f"{i + 1} minggu lalu"
    return f"{1 + (i * 5) // n_baru} tahun lalu"   # 1..5 tahun lalu, menurun


def _kartu(n: int, n_baru: int) -> list[dict]:
    kartu = []
    for i in range(n):
        k = {"id": f"rv{i:04d}", "tgl": _tanggal(i, n_baru), "teks": f"ulasan nomor {i}"}
        if i % 7 == 3:
            k["teks"] = ""                                  # ulasan rating saja
        if i == 2:
            k["teks"], k["penuh"] = "Makanannya enak tapi…", "Makanannya enak tapi parkir sempit sekali"
        if i == 5:
            k["terjemahan"] = True
        kartu.append(k)
    return kartu


HTML = """<!doctype html><html><body>
<div id="panel" style="height:420px; overflow-y:auto; width:600px"></div>
<script>
const KARTU = %s;
let dimuat = 0;
function muat() {
  const panel = document.getElementById('panel');
  for (const k of KARTU.slice(dimuat, dimuat + 20)) {
    const d = document.createElement('div');
    d.setAttribute('data-review-id', k.id);
    d.style.height = '110px';
    d.innerHTML = `<div class="d4r55">Penulis ${k.id}</div>
      <span role="img" aria-label="5 bintang"></span>
      <span class="rsqaWe">${k.tgl}</span>
      <div data-review-id="${k.id}"><span class="wiI7pd">${k.teks}</span></div>
      ${k.penuh ? '<button class="w8nwRe" aria-label="Lihat lainnya">Lainnya</button>' : ''}
      ${k.terjemahan ? '<span>Diterjemahkan oleh Google</span>' : ''}`;
    if (k.penuh) d.querySelector('button').onclick = (e) => {
      d.querySelector('.wiI7pd').innerText = k.penuh; e.target.setAttribute('aria-expanded', 'true');
    };
    panel.appendChild(d);
  }
  dimuat = Math.min(dimuat + 20, KARTU.length);
}
muat();
document.getElementById('panel').addEventListener('wheel', () => setTimeout(muat, 20));
</script></body></html>"""


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as exc:
            pytest.skip(f"Chromium Playwright tidak tersedia: {exc}")
        yield b
        b.close()


def _jalankan(browser, kartu: list[dict], **opsi):
    sm = _modul()
    page = browser.new_page(viewport={"width": 800, "height": 600})
    page.set_content(HTML % json.dumps(kartu))
    bawaan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 200,
              "hari_ini": HARI_INI, "jeda": JEDA, "verbose": False}
    data, stat = sm.kumpulkan(page, **{**bawaan, **opsi})
    page.close()
    return {d["review_id"]: d for d in data}, stat


def test_berhenti_setelah_ulasan_sebelum_2021_dan_simpan_semua_kartu(browser) -> None:
    kartu = _kartu(300, n_baru=150)
    data, stat = _jalankan(browser, kartu)
    assert stat["berhenti"] == "batas_tahun"
    assert 170 <= len(data) < 300                      # tidak menggulir sampai habis
    assert all(f"rv{i:04d}" in data for i in range(150))   # seluruh ulasan dalam rentang terambil
    tanpa_teks = [k for k in data.values() if not k["teks"]]
    assert tanpa_teks and len(tanpa_teks) == sum(1 for k in kartu[:len(data)] if not k["teks"])
    assert data["rv0002"]["teks"] == "Makanannya enak tapi parkir sempit sekali"
    assert data["rv0005"]["terjemahan"] == 1 and data["rv0006"]["terjemahan"] == 0
    assert stat["tanggal_tertua"] < "2021-01-01" and stat["kartu"] == len(data)


def test_batas_pengaman_dan_daftar_habis(browser) -> None:
    _, stat = _jalankan(browser, _kartu(300, n_baru=300), maks_kartu=50)
    assert stat["berhenti"] == "batas_pengaman" and 50 <= stat["kartu"] < 80

    _, stat = _jalankan(browser, _kartu(60, n_baru=60))
    assert stat["berhenti"] == "habis" and stat["kartu"] == 60

    _, stat = _jalankan(browser, _kartu(60, n_baru=60), jumlah_google=500)
    assert stat["berhenti"] == "macet"


def test_mode_pilot_berhenti_di_target_berteks(browser) -> None:
    data, stat = _jalankan(browser, _kartu(300, n_baru=300), target=30)
    assert stat["berhenti"] == "target"
    assert sum(1 for k in data.values() if k["teks"]) >= 30


def test_checkpoint_dipanggil_selama_pengambilan(browser) -> None:
    panggilan = []
    _jalankan(browser, _kartu(120, n_baru=120),
              simpan_antara=lambda data, stat: panggilan.append(len(data)), tiap=40)
    assert panggilan and panggilan == sorted(panggilan)


def test_status_dari_alasan_berhenti() -> None:
    sm = _modul()
    assert sm.status_dari("batas_tahun", [1]) == "ok"
    assert sm.status_dari("habis", [1]) == "ok"
    assert sm.status_dari("batas_pengaman", [1]) == "batas_pengaman"
    assert sm.status_dari("macet", [1]) == "macet"
    assert sm.status_dari("batas_tahun", [1], terurut=False) == "tidak_terurut"
    assert sm.status_dari("habis", []) == "kosong"

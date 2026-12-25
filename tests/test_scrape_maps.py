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
        if i in (3, 4):                                      # 3 tanpa teks, 4 berteks
            k["balasan"] = "Terima kasih atas reviewnya, Bapak/Ibu Fulan."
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
      ${k.terjemahan ? '<span>Diterjemahkan oleh Google</span>' : ''}
      ${k.balasan ? `<div><div><span>Tanggapan dari pemilik</span></div>
        <div class="wiI7pd">${k.balasan}</div></div>` : ''}`;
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
    return data, stat


def test_berhenti_setelah_ulasan_sebelum_2021_dan_simpan_semua_kartu(browser) -> None:
    kartu = _kartu(300, n_baru=150)
    data, stat = _jalankan(browser, kartu)
    assert stat["berhenti"] == "batas_tahun"
    assert 170 <= len(data) < 300                      # tidak menggulir sampai habis
    per_teks = {d["teks"]: d for d in data if d["teks"]}
    # seluruh ulasan berteks dalam rentang terambil
    assert all(k["teks"] in per_teks for k in kartu[:150] if k["teks"] and not k.get("penuh"))
    tanpa_teks = [k for k in data if not k["teks"]]
    assert tanpa_teks and len(tanpa_teks) == sum(1 for k in kartu[:len(data)] if not k["teks"])
    assert "Makanannya enak tapi parkir sempit sekali" in per_teks
    assert per_teks["ulasan nomor 5"]["terjemahan"] == 1 and per_teks["ulasan nomor 6"]["terjemahan"] == 0
    # proposal 3.1.3: hanya teks, rating, tanggal; tanpa nama penulis maupun ID Google
    assert all(set(d) == {"urut", "rating_label", "tanggal_teks", "teks", "terjemahan"} for d in data)
    assert not any("Penulis" in str(v) or "rv0" in str(v) for d in data for v in d.values())
    # balasan pemilik (menyebut nama pelanggan) tidak pernah terbaca sebagai ulasan
    assert not any("Fulan" in d["teks"] for d in data) and data[3]["teks"] == ""
    assert data[4]["teks"] == "ulasan nomor 4"
    assert stat["tanggal_tertua"] < "2021-01-01" and stat["kartu"] == len(data)


def test_batas_pengaman_dan_daftar_habis(browser) -> None:
    _, stat = _jalankan(browser, _kartu(300, n_baru=300), maks_kartu=50)
    assert stat["berhenti"] == "batas_pengaman" and 50 <= stat["kartu"] < 80

    _, stat = _jalankan(browser, _kartu(60, n_baru=60), jumlah_google=60)
    assert stat["berhenti"] == "habis" and stat["kartu"] == 60

    _, stat = _jalankan(browser, _kartu(60, n_baru=60))      # total Google tak terbaca
    assert stat["berhenti"] == "habis_tanpa_total"

    _, stat = _jalankan(browser, _kartu(60, n_baru=60), jumlah_google=500)
    assert stat["berhenti"] == "macet"


def test_mode_pilot_berhenti_di_target_berteks(browser) -> None:
    data, stat = _jalankan(browser, _kartu(300, n_baru=300), target=30)
    assert stat["berhenti"] == "target"
    assert sum(1 for k in data if k["teks"]) >= 30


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



def test_tempat_dicocokkan_dengan_nama_terverifikasi() -> None:
    sm = _modul()
    assert sm.cek_tempat({"nama": "Solaria Grand Indonesia"}, "Leko Grand Indonesia")["cocok"] is False
    assert sm.cek_tempat({"nama": "Bakmi GM Plaza Senayan"}, "Bakmi GM - Plaza Senayan")["cocok"]
    # nama_maps hasil verifikasi menjadi acuan, walau berbeda dari nama di daftar kandidat
    baris = {"nama": "Bebek Kaleyo Bekasi", "nama_maps": "Bebek Kaleyo Jatiasih"}
    assert sm.cek_tempat(baris, "Bebek Kaleyo Jatiasih")["skor"] == 1.0
    assert sm.cek_tempat(baris, "")["cocok"] is False


def test_restoran_tanpa_url_dilewati_tanpa_membuka_halaman() -> None:
    sm = _modul()
    aturan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 10}
    hasil = sm.ambil_restoran(None, {"kode": "r01", "nama": "A", "query": "A", "url": ""}, aturan)
    assert hasil["status"] == "url_belum_diverifikasi" and hasil["data"] == []


def test_halaman_tempat_lain_ditolak(browser) -> None:
    import http.server
    import threading

    halaman = ('<html><body><h1>Leko Grand Indonesia</h1><div role="tab">Ulasan</div>'
               '<div class="F7nice"><span aria-label="1.234 ulasan">(1.234)</span></div></body></html>')

    class Penangan(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(halaman.encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Penangan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        sm = _modul()
        page = browser.new_page()
        aturan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 10}
        baris = {"kode": "r03", "nama": "Solaria Grand Indonesia", "query": "x",
                 "url": f"http://127.0.0.1:{server.server_port}/maps/place/x"}
        hasil = sm.ambil_restoran(page, baris, aturan)
        page.close()
    finally:
        server.shutdown()
    assert hasil["status"] == "tempat_tidak_cocok" and hasil["data"] == []
    assert hasil["info"]["nama"] == "Leko Grand Indonesia"
    assert hasil["info"]["jumlah_ulasan_teks"] == "(1.234)"


def test_tulis_hasil_tidak_mencampur_tempat_dan_tidak_menimpa_saat_gagal(tmp_path: Path) -> None:
    sm = _modul()
    sm.RAW_DIR = tmp_path
    aturan = {"sampai_tahun": 2021, "maks_kartu": 3000}
    lama = [{"review_id": f"x{i}", "nama_tempat_maps": "Leko Grand Indonesia", "teks": "a"} for i in range(3)]
    (tmp_path / "r03_hasil.jsonl").write_text("".join(json.dumps(b) + "\n" for b in lama), encoding="utf-8")

    def kartu(i):
        return {"urut": i, "tanggal_teks": "2 minggu lalu", "teks": f"enak {i}", "rating_label": "5 bintang"}

    baru = {"status": "ok", "data": [kartu(i) for i in range(2)],
            "info": {"nama": "Solaria Grand Indonesia"}, "stat": {"berhenti": "batas_tahun"}}
    jalur = sm.tulis_hasil("r03", "Solaria Grand Indonesia", baru, aturan)
    isi = [json.loads(b) for b in jalur.read_text(encoding="utf-8").splitlines()]
    assert [b["teks"] for b in isi] == ["enak 0", "enak 1"]
    kode = [b["review_id"] for b in isi]
    assert len(set(kode)) == 2 and all(k.startswith("u") and len(k) == 17 for k in kode)
    assert all("penulis" not in b for b in isi)

    gagal = {"status": "tempat_tidak_cocok", "data": [], "info": {"nama": "Lain"}}
    sm.tulis_hasil("r03", "Solaria Grand Indonesia", gagal, aturan)
    assert len(jalur.read_text(encoding="utf-8").splitlines()) == 2
    meta = json.loads(jalur.with_suffix(".meta.json").read_text(encoding="utf-8"))
    assert meta["status"] == "tempat_tidak_cocok"


def _resolve():
    import sys
    sys.path.insert(0, str(ROOT / "scripts" / "scraping"))
    spec = importlib.util.spec_from_file_location(
        "resolve_tempat_uji", ROOT / "scripts" / "scraping" / "resolve_tempat.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_status_resolusi_ok_hanya_untuk_tempat_tunggal_yang_mirip() -> None:
    rt = _resolve()
    assert rt.status_resolusi(0.95, "https://www.google.com/maps/place/Bakmi+GM/data=x") == "OK"
    assert rt.status_resolusi(0.95, "https://www.google.com/maps/search/Bakmi%20GM") == "CEK"
    assert rt.status_resolusi(0.79, "https://www.google.com/maps/place/Leko/data=x") == "CEK"
    assert rt.status_resolusi(0.40, "https://www.google.com/maps/place/Lain/data=x") == "GAGAL"


def test_terapkan_hanya_baris_ok_tanpa_menimpa_url_manual(tmp_path: Path) -> None:
    import csv

    rt = _resolve()
    rt.CONFIG = tmp_path / "restaurants.csv"
    rt.CONFIG.write_text(
        "kode,nama,query,kota,kategori,target_ulasan,url,aktif\n"
        "r02,Bakmi GM Plaza Senayan,q,Jakarta,Mie,280,,1\n"
        "r03,Solaria Grand Indonesia,q,Jakarta,Keluarga,280,,1\n"
        "r07,Sushi Tei Plaza Senayan,q,Jakarta,Jepang,280,https://www.google.com/maps/place/manual,1\n",
        encoding="utf-8")
    baris = list(csv.DictReader(rt.CONFIG.open(encoding="utf-8")))
    keluaran = [
        {"kode": "r02", "status": "OK", "url": "https://www.google.com/maps/place/bakmi", "nama_maps": "Bakmi GM - Plaza Senayan"},
        {"kode": "r03", "status": "CEK", "url": "https://www.google.com/maps/place/leko", "nama_maps": "Leko Grand Indonesia"},
        {"kode": "r07", "status": "OK", "url": "https://www.google.com/maps/place/otomatis", "nama_maps": "Sushi Tei"},
    ]
    assert rt.terapkan(baris, keluaran) == 1
    hasil = {r["kode"]: r for r in csv.DictReader(rt.CONFIG.open(encoding="utf-8"))}
    assert list(hasil["r02"])[:8] == ["kode", "nama", "query", "kota", "kategori", "target_ulasan", "url", "nama_maps"]
    assert hasil["r02"]["url"].endswith("/bakmi") and hasil["r02"]["nama_maps"] == "Bakmi GM - Plaza Senayan"
    assert hasil["r03"]["url"] == "" and hasil["r03"]["nama_maps"] == ""
    assert hasil["r07"]["url"].endswith("/manual")              # verifikasi manual tidak ditimpa
    assert hasil["r07"]["aktif"] == "1"


@pytest.fixture
def situs():
    """Server HTTP lokal: path -> HTML; dipakai untuk halaman akun dan halaman tempat tiruan."""
    import http.server
    import threading

    halaman: dict[str, str] = {}

    class Penangan(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            isi = halaman.get(self.path.split("?")[0], "<html><body><h1>Hasil</h1></body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(isi.encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Penangan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield halaman, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


AKUN = "<html><body><h1>Pilih akun</h1><div>Lanjutkan ke Google Maps</div></body></html>"


def test_halaman_pilih_akun_dikenali_dan_menghentikan_restoran(browser, situs) -> None:
    halaman, dasar = situs
    halaman["/akun"] = AKUN
    halaman["/maps/place/x"] = ('<html><body><h1>Sushi Tei Plaza Senayan</h1>'
                                '<div role="tab">Ulasan</div></body></html>')
    sm = _modul()
    page = browser.new_page()
    page.goto(dasar + "/akun")
    assert sm.di_halaman_akun(page)
    page.goto(dasar + "/maps/place/x")
    assert not sm.di_halaman_akun(page)

    aturan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 10}
    baris = {"kode": "r09", "nama": "HokBen Kelapa Gading", "query": "x", "url": dasar + "/akun"}
    hasil = sm.ambil_restoran(page, baris, aturan)
    page.close()
    assert hasil["status"] == "perlu_login" and hasil["data"] == []


def test_tautan_akun_google_bukan_hasil_tempat(browser, situs) -> None:
    """Saat sudah login, tombol akun berisi continue=.../maps/place/...; itu bukan hasil tempat."""
    halaman, dasar = situs
    halaman["/maps/place/x"] = (
        '<html><body><h1>Pempek Megaria</h1><div role="tab">Ulasan</div>'
        '<a href="https://accounts.google.com/SignOutOptions?continue='
        'https://www.google.com/maps/place/Pempek+Megaria">Akun</a></body></html>')
    sm = _modul()
    page = browser.new_page()
    page.goto(dasar + "/maps/place/x")
    status = page.evaluate(sm.JS_STATUS_HALAMAN)
    url = page.evaluate(sm.JS_URL_HASIL_PERTAMA)
    page.close()
    assert status["hasil"] == 0 and status["tab"] == 1
    assert url is None


def test_resolve_berhenti_di_halaman_akun_dan_menyimpan_catatan(browser, situs, tmp_path: Path) -> None:
    import csv

    halaman, dasar = situs
    halaman["/akun"] = AKUN
    rt = _resolve()
    page = browser.new_page()
    with pytest.raises(rt.HalamanAkun):
        rt._buka(page, dasar + "/akun")
    page.close()

    rt.HASIL = tmp_path / "resolusi_tempat.csv"
    rt.simpan_hasil([{"kode": "r04", "nama_config": "A", "status": "GAGAL", "catatan": "TimeoutError: x"}])
    rt.simpan_hasil([{"kode": "r09", "nama_config": "B", "status": "OK", "url": "u"}])
    isi = {r["kode"]: r for r in csv.DictReader(rt.HASIL.open(encoding="utf-8"))}
    assert set(isi) == {"r04", "r09"} and isi["r04"]["catatan"].startswith("TimeoutError")

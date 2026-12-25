import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, type PrioritasRestoran } from "../api";
import { BelumTersedia } from "../components/BelumTersedia";
import { Kartu, Kepala, Stat } from "../components/Kartu";
import { Muat } from "../components/Muat";
import { angka, skor100, waktu } from "../format";
import { TabelFrasa, TabelPrioritas, TabelRekomendasi } from "./Hasil";

/** Peringatan selalu di atas angka: label tidak final dan data contoh tidak boleh terbaca sebagai hasil Bab IV. */
function Peringatan({ d }: { d: PrioritasRestoran }) {
  if (!d.peringatan.length) return null;
  return (
    <div className="peringatan" role="alert" aria-label="Peringatan asal angka">
      {d.peringatan.map((p, i) => <span key={i}>{i ? " " : ""}{p}</span>)}
    </div>
  );
}

export function IsiPrioritasRestoran({ d }: { d: PrioritasRestoran }) {
  const [pilihan, setPilihan] = useState(d.restoran[0]?.id ?? "");
  const aktif = d.restoran.find((r) => r.id === pilihan) ?? d.restoran[0];
  if (!aktif || !d.run) return <BelumTersedia langkah={d.langkah} />;
  return (
    <>
      <Peringatan d={d} />
      <div className="grid grid-4">
        <Stat nilai={angka(d.restoran.length)} label="Restoran" />
        <Stat nilai={angka(d.run.n_reviews)} label="Ulasan dianalisis" />
        <Stat nilai={angka(d.n_label)} label="Ulasan berlabel (latih)" />
        <Stat nilai={`Nomor ${d.run.run_id}`} label={waktu(d.run.created_at)} />
      </div>

      <Kartu judul="Peringkat aspek per restoran" className="mt"
             sub={<>Skor = 0,4·Volume + 0,4·Keparahan + 0,2·Keragaman, dihitung pada ulasan restoran itu saja; skala 0–100.</>}>
        <label className="kecil" htmlFor="pilih-restoran">Restoran </label>
        <select id="pilih-restoran" value={aktif.id} onChange={(e) => setPilihan(e.target.value)}>
          {d.restoran.map((r) => (
            <option key={r.id} value={r.id}>{r.kode ? `${r.kode} · ` : ""}{r.nama}</option>
          ))}
        </select>
        <p className="kecil">
          {[aktif.kota, aktif.kategori].filter(Boolean).join(" · ")}{aktif.kota || aktif.kategori ? " · " : ""}
          {angka(aktif.n_ulasan)} ulasan
        </p>
        <TabelPrioritas prioritas={aktif.prioritas} />
      </Kartu>

      {aktif.frasa.length ? (
        <div className="grid grid-2 mt">
          <Kartu judul="Frasa keluhan restoran ini" sub="Frasa yang muncul pada minimal tiga ulasan negatif restoran ini.">
            <TabelFrasa frasa={aktif.frasa} />
          </Kartu>
          <Kartu judul="Tindakan yang disarankan" sub="Dari tabel aturan, berdasarkan frasa keluhan restoran ini.">
            <TabelRekomendasi key={aktif.id} daftar={aktif.rekomendasi} />
          </Kartu>
        </div>
      ) : (
        <Kartu judul="Frasa keluhan restoran ini" className="mt">
          <p>Belum ada frasa keluhan yang muncul pada minimal tiga ulasan, sehingga tindakan belum dapat disarankan untuk restoran ini.</p>
        </Kartu>
      )}

      <Kartu judul="Prioritas pertama setiap restoran" className="mt">
        <div className="tabel-wrap"><table>
          <thead><tr><th>Restoran</th><th>Aspek peringkat 1</th><th className="num">Skor</th><th className="num">Ulasan</th></tr></thead>
          <tbody>{d.restoran.map((r) => (
            <tr key={r.id}>
              <td>{r.kode ? `${r.kode} · ` : ""}{r.nama}</td>
              <td>{r.prioritas[0]?.label ?? "—"}</td>
              <td className="num">{r.prioritas[0] ? skor100(r.prioritas[0].priority) : "—"}</td>
              <td className="num">{angka(r.n_ulasan)}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </Kartu>
    </>
  );
}

export function PrioritasRestoranPage() {
  const q = useQuery({ queryKey: ["prioritas-restoran"], queryFn: api.prioritasRestoran });
  return (
    <>
      <Kepala no={6} judul="Prioritas per restoran">
        Urutan lima aspek layanan, frasa keluhan, dan tindakan yang disarankan untuk setiap restoran sampel, dibaca dari hasil analisis yang tersimpan.{" "}
        <Link to="/hasil">Kembali ke hasil gabungan</Link>
      </Kepala>
      <Muat q={q}>{(d) => d.status !== "selesai" ? <BelumTersedia langkah={d.langkah} /> : <IsiPrioritasRestoran d={d} />}</Muat>
    </>
  );
}

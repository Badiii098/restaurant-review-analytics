import { useQuery } from "@tanstack/react-query";
import { api, type Pakar } from "../api";
import { BelumTersedia } from "../components/BelumTersedia";
import { GrafikBatang } from "../components/Grafik";
import { Kartu, Kepala, Stat } from "../components/Kartu";
import { Muat } from "../components/Muat";
import { angka } from "../format";

const nilai = (v: number | null | undefined, digit = 2) => (v === null || v === undefined ? "—" : angka(v, digit));

/** Kesepakatan antarpakar, ρ terhadap tiap pakar, dan pembanding urutan volume (proposal subbab 3.1.7). */
export function RincianPakar({ d }: { d: Pakar }) {
  const bertanda = d.restoran_bertanda ?? [];
  const ulang = d.uji_median_tanpa_bertanda;
  const banding = d.uji_pembanding;
  return (
    <>
      <Kartu judul="Kesepakatan pakar dan ρ setiap restoran" className="mt"
             sub="ρ dihitung antara urutan sistem dan urutan pakar. W mengukur kesepakatan kedua pakar; di bawah 0,70 restoran ditandai.">
        <div className="tabel-wrap"><table>
          <thead><tr><th>Restoran</th><th className="num">Kendall W</th><th className="num rho">ρ praktisi</th>
            <th className="num rho">ρ akademisi</th><th className="num rho">ρ gabungan</th><th className="num rho">ρ volume saja</th></tr></thead>
          <tbody>{Object.keys(d.rho_per_restoran ?? {}).map((r) => (
            <tr key={r}>
              <td>{r}{bertanda.includes(r) ? " (ditandai)" : ""}</td>
              <td className="num">{nilai(d.w_per_restoran?.[r])}</td>
              <td className="num">{nilai(d.rho_per_pakar?.[r]?.praktisi)}</td>
              <td className="num">{nilai(d.rho_per_pakar?.[r]?.akademisi)}</td>
              <td className="num"><b>{nilai(d.rho_per_restoran?.[r])}</b></td>
              <td className="num">{nilai(d.rho_volume_per_restoran?.[r])}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </Kartu>
      {banding ? (
        <Kartu judul="Uji pembanding: skor komposit terhadap volume saja" className="mt"
               sub="Uji tanda berpasangan satu sisi (α = 0,05).">
          <p>Skor komposit lebih dekat dengan pakar pada {angka(banding.s)} dari {angka(banding.n)} restoran yang selisihnya tidak nol;
            median selisih ρ {nilai(banding.median_selisih)}, p = {nilai(banding.p, 4)}.
            H0 {banding.tolak_h0 ? "ditolak" : "tidak ditolak"}.</p>
        </Kartu>
      ) : null}
      {bertanda.length && ulang ? (
        <Kartu judul="Uji utama tanpa restoran bertanda" className="mt">
          <p>{angka(ulang.n)} restoran; median ρ {nilai(ulang.median)}, p = {nilai(ulang.p, 4)}.
            H0 {ulang.tolak_h0 ? "ditolak" : "tidak ditolak"}.</p>
        </Kartu>
      ) : null}
      {d.restoran_dilewati?.length ? (
        <Kartu judul="Restoran yang belum dinilai" className="mt">
          <ul>{d.restoran_dilewati.map((r) => <li key={r.restoran}>{r.restoran}: {r.alasan}</li>)}</ul>
        </Kartu>
      ) : null}
    </>
  );
}

export function PakarPage() {
  const q = useQuery({ queryKey: ["pakar"], queryFn: api.pakar });
  return (
    <>
      <Kepala no={8} judul="Validasi pakar">
        Urutan lima aspek dari sistem dibandingkan dengan urutan gabungan dua pakar (praktisi dan akademisi) per restoran memakai ρ Spearman. Median ρ diuji terhadap 0,60 dengan uji tanda satu sampel satu sisi (α = 0,05); dengan delapan restoran, H0 ditolak bila minimal tujuh restoran memiliki ρ di atas 0,60. Restoran dengan Kendall W antarpakar di bawah 0,70 ditandai.
      </Kepala>
      <Muat q={q}>{(d) => d.status !== "selesai" || !d.uji_median || !d.rho_per_restoran ? <BelumTersedia langkah={d.langkah} /> : (
        <>
          <div className="grid grid-4">
            <Stat nilai={angka(d.uji_median.n)} label="Restoran dinilai" />
            <Stat nilai={d.uji_median.median === null ? "—" : angka(d.uji_median.median, 2)} label="Median ρ" />
            <Stat nilai={d.uji_median.p === null ? "—" : angka(d.uji_median.p, 4)} label="p (uji tanda, satu sisi)" />
            <Stat nilai={`${angka((d.kesesuaian_peringkat_1 ?? 0) * 100, 0)}%`} label="Peringkat 1 sama dengan pakar" />
          </div>
          <Kartu judul="ρ Spearman per restoran" className="mt" sub="Garis putus-putus: ambang 0,60.">
            <GrafikBatang judulAkses="Korelasi Spearman per restoran" seri={[{ nama: "ρ", warna: "series-1" }]} maks={1}
              acuan={{ nilai: 0.6, label: "0,60" }}
              baris={Object.entries(d.rho_per_restoran).map(([r, v]) => ({ label: r.length > 22 ? `${r.slice(0, 21)}…` : r, nilai: [v] }))}
              format={(v) => angka(v, 2)} />
          </Kartu>
          <RincianPakar d={d} />
        </>
      )}</Muat>
    </>
  );
}

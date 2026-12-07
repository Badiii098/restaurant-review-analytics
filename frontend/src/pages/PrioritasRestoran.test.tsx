import { fireEvent, render, screen, within } from "@testing-library/react";
import { IsiPrioritasRestoran } from "./PrioritasRestoran";
import type { Prioritas, PrioritasRestoran } from "../api";

function urutan(pasangan: [string, number][]): Prioritas[] {
  return pasangan.map(([aspect, priority], i) => ({
    aspect, label: aspect[0].toUpperCase() + aspect.slice(1), rank: i + 1, priority,
    volume: 0.5, severity: 0.5, diversity: 0.5, n_negative: 10, n_total: 40,
  }));
}

const data: PrioritasRestoran = {
  status: "selesai", langkah: null,
  run: { run_id: 3, created_at: "2026-12-07T10:00:00+00:00", model_name: "svm", n_reviews: 1200, weights: {} },
  sumber_label: "pilot", n_label: 120, data_contoh: false,
  peringatan: ["Angka model masih dari label pilot (n = 120 ulasan, satu anotator), bukan 500 label final dua anotator. Jangan dikutip sebagai hasil Bab IV."],
  restoran: [
    { id: "r01", kode: "r01", nama: "Sate A", kota: "Jakarta Pusat", kategori: "Sate", n_ulasan: 625,
      prioritas: urutan([["pelayanan", 0.81], ["makanan", 0.5], ["harga", 0.4], ["suasana", 0.3], ["fasilitas", 0.1]]) },
    { id: "r02", kode: "r02", nama: "Bakmi B", kota: "Bogor", kategori: "Mie", n_ulasan: 575,
      prioritas: urutan([["harga", 0.72], ["fasilitas", 0.6], ["makanan", 0.4], ["pelayanan", 0.2], ["suasana", 0.1]]) },
  ],
};

test("spanduk label pilot tampil di atas angka", () => {
  render(<IsiPrioritasRestoran d={data} />);
  const spanduk = screen.getByRole("alert", { name: "Peringatan asal angka" });
  expect(spanduk).toHaveTextContent("label pilot");
  expect(spanduk).toHaveTextContent("bukan 500 label final");
  expect(screen.getByText("Pilot · 120")).toBeInTheDocument();
});

test("memilih restoran mengganti tabel peringkat", () => {
  render(<IsiPrioritasRestoran d={data} />);
  const tabel = () => screen.getAllByRole("table")[0];
  expect(within(within(tabel()).getAllByRole("row")[1]).getByText("Pelayanan")).toBeInTheDocument();
  expect(within(tabel()).getByText("81,0")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Restoran"), { target: { value: "r02" } });
  expect(within(within(tabel()).getAllByRole("row")[1]).getByText("Harga")).toBeInTheDocument();
  expect(within(tabel()).getByText("72,0")).toBeInTheDocument();
});

test("tanpa label pilot tidak ada spanduk", () => {
  render(<IsiPrioritasRestoran d={{ ...data, sumber_label: "final", n_label: 500, peringatan: [] }} />);
  expect(screen.queryByRole("alert")).toBeNull();
});

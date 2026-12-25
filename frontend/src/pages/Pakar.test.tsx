import { render, screen, within } from "@testing-library/react";
import { RincianPakar } from "./Pakar";
import type { Pakar } from "../api";

const data: Pakar = {
  status: "selesai",
  rho_per_restoran: { "Sate A": 0.9, "Bakmi B": 0.3 },
  rho_per_pakar: { "Sate A": { praktisi: 0.8, akademisi: 1 }, "Bakmi B": { praktisi: 0.5, akademisi: -0.1 } },
  rho_volume_per_restoran: { "Sate A": 0.7, "Bakmi B": 0.4 },
  w_per_restoran: { "Sate A": 0.95, "Bakmi B": 0.45 },
  restoran_bertanda: ["Bakmi B"],
  uji_median_tanpa_bertanda: { n: 1, s: 1, median: 0.9, p: 0.5, tolak_h0: false },
  uji_pembanding: { n: 2, s: 1, median_selisih: 0.05, p: 0.75, tolak_h0: false },
};

test("W, rho tiap pakar, dan tanda restoran tampil", () => {
  render(<RincianPakar d={data} />);
  const baris = screen.getAllByRole("row");
  expect(within(baris[1]).getByText("0,95")).toBeInTheDocument();
  expect(within(baris[1]).getByText("0,80")).toBeInTheDocument();
  expect(within(baris[2]).getByText("Bakmi B (ditandai)")).toBeInTheDocument();
});

test("uji pembanding dan uji tanpa restoran bertanda tampil", () => {
  render(<RincianPakar d={data} />);
  expect(screen.getByText(/pada 1 dari 2 restoran/)).toHaveTextContent("H0 tidak ditolak");
  expect(screen.getByText("Uji utama tanpa restoran bertanda")).toBeInTheDocument();
});

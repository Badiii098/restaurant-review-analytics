# Desain: Website Portfolio Pribadi — "Deep Ocean Glass"

## Konteks
Pemilik ingin website portfolio untuk **personal branding** yang sekaligus dipakai untuk **melamar kerja** dan **mencari klien freelance**. Positioning: **Web Developer × Data Scientist** ("saya membangun produk web yang digerakkan data"). Gaya: modern, minimalis, animasi halus. Palet: **biru laut dalam ala DeepSeek dengan efek kaca (glassmorphism)**.
Proyek unggulan: skripsi **Restaurant Review Analytics** (ABSA + skor prioritas + klien web React, repo ini). Ditambah 2–4 proyek lain. Ada blog sejak awal. Dua bahasa: ID + EN.

Keberhasilan: dalam ±10 detik, rekruter maupun klien paham siapa pemilik situs, melihat bukti kerja yang kuat, dan bisa langsung **Unduh CV** atau **Hubungi**. Skor Lighthouse ≥ 95 di semua kategori.

## Goals / Non-goals / Anti-goals
- **Goals:** satu identitas, dua jalur CTA (CV & kontak); studi kasus RRA yang mendalam; blog MDX bilingual yang SEO-friendly; animasi halus tapi ringan; mudah diperbarui lewat file konten.
- **Non-goals (v1):** CMS/dashboard admin, komentar blog, mode terang (dark-first saja, *keputusan saya*), demo ABSA live (disiapkan slotnya, dibangun belakangan).
- **Anti-goals:** situs "template" yang generik; efek kaca yang membuat teks sulit dibaca (kontras harus lolos WCAG AA); animasi yang membuat halaman berat atau memusingkan (wajib menghormati `prefers-reduced-motion`).

## Pendekatan (dipilih: B)
| | Pendekatan | Trade-off |
|---|---|---|
| A | Astro + Tailwind + MDX + React islands | Paling cepat/SEO terbaik; perlu belajar `.astro` |
| **B ✅** | **Next.js App Router + Tailwind + MDX + next-intl + Motion** | Full React (sesuai skill di repo RRA), siap untuk fitur dinamis (API kontak, demo ABSA nanti); JS lebih berat → diimbangi dengan Server Components |
| C | Next.js + Sanity CMS | Edit via dashboard, tapi ada layanan eksternal; berlebihan untuk satu penulis |

Pemilik memilih **B**.

## Arsitektur
**Stack** (versi stabil terbaru saat implementasi): Next.js (App Router, TypeScript strict), Tailwind CSS v4, `next-intl` (routing `/id` & `/en`, default `id`), **Velite** untuk konten MDX bertipe (skema zod) *(keputusan saya)*, `motion` untuk animasi, Lenis untuk smooth scroll (mati saat reduced-motion), `next/og` untuk gambar OG, Vercel untuk hosting + Web Analytics.

**Struktur folder**
```
app/[locale]/
  layout.tsx            # font, provider intl, navbar kaca, footer
  page.tsx              # Home
  projects/page.tsx     # grid + filter Web / Data
  projects/[slug]/page.tsx
  blog/page.tsx         # daftar + tag
  blog/[slug]/page.tsx
  about/page.tsx        # cerita, timeline, tombol CV
app/api/contact/route.ts  # validasi zod + honeypot + rate limit → Resend
app/sitemap.ts, app/robots.ts, app/[locale]/rss.xml/route.ts
content/
  projects/{id,en}/*.mdx  # frontmatter: title, summary, role, stack[], category(web|data), cover, featured, links
  blog/{id,en}/*.mdx      # frontmatter: title, description, date, tags[], draft
messages/{id,en}.json     # teks UI
components/ui/            # GlassCard, Button, Badge, Section, Reveal (animasi)
components/sections/      # Hero, FeaturedCaseStudy, ProjectGrid, Skills, Timeline, LatestPosts, ContactCTA
public/cv/cv-{id,en}.pdf
```

**Halaman Home (urutan):**
```
[Navbar kaca melayang: Logo · Proyek · Blog · Tentang · ID/EN]
HERO   — "Web Developer & Data Scientist" + 1 kalimat value
         [Unduh CV]  [Diskusi Proyek →]     (latar gradien laut + glow biru bergerak pelan)
UNGGULAN — Studi kasus RRA: masalah → pendekatan → hasil (angka Macro-F1, ρ pakar), stack
PROYEK — 2–4 GlassCard, filter Web / Data
KEAHLIAN — dua kolom: Web | Data Science
PERJALANAN — timeline singkat (pendidikan, pengalaman)
BLOG   — 3 tulisan terbaru
KONTAK — form singkat + email/LinkedIn/GitHub, CTA CV diulang
```
Halaman studi kasus memakai template tetap: Ringkasan · Masalah · Peran Saya · Pendekatan · Hasil & Angka · Pelajaran · Tautan.

**Design tokens: "Deep Ocean Glass"** (CSS variables di `@theme` Tailwind)
| Token | Nilai | Pakai |
|---|---|---|
| `abyss` | `#050B1A` | latar dasar |
| `deep` | `#0A1530` | latar section / gradien |
| `primary` | `#4D6BFE` | biru khas DeepSeek: tombol utama, link |
| `aqua` | `#38BDF8` | aksen glow, highlight |
| `foam` | `#E6EDFF` | teks utama |
| `mist` | `#8FA3C7` | teks sekunder |
| `glass` | `rgba(255,255,255,0.06)` + `backdrop-blur(16px)` + border `rgba(148,180,255,0.14)` | kartu, navbar |
Font: Inter / Geist (UI), JetBrains Mono (angka & kode). Radius 16–24px, banyak ruang kosong, grid 12 kolom, maksimal lebar 1200px.

**Animasi (halus, hemat):** reveal fade+naik 12px saat scroll (stagger 60ms); hover kartu: angkat 2px + border menyala; transisi halaman lewat View Transitions API; gradien hero bergerak lambat (CSS saja, tanpa canvas). Durasi 200–600ms, easing `cubic-bezier(.22,1,.36,1)`. Semua dimatikan saat `prefers-reduced-motion`.

**SEO & i18n:** Metadata API per halaman, `alternates.languages` (hreflang id/en), `sitemap.ts`, `robots.ts`, gambar OG dinamis, JSON-LD `Person` (home) dan `BlogPosting` (artikel), RSS per bahasa. Artikel yang hanya ada dalam satu bahasa tetap tampil dengan label bahasanya.

**Kontak:** Route Handler + zod + honeypot + rate limit sederhana → kirim via **Resend** (API key diminta lewat form kredensial yang aman saat implementasi, bukan ditaruh di kode). Fallback: tautan `mailto`.

**Kualitas:** Vitest + Testing Library (unit komponen & skema konten), Playwright (smoke: ganti bahasa, navigasi, kirim form), Lighthouse CI dengan batas ≥ 95, cek kontras AA. GitHub Actions: lint → typecheck → test → build → e2e.

## Lokasi kode
Portfolio adalah produk terpisah dari skripsi, jadi kodenya akan ada di **repo privat baru `portfolio`** di akun GitHub pemilik. Sampai repo itu dibuat oleh pemilik, dokumen desain ini disimpan sementara di repo skripsi (`docs/superpowers/specs/2026-12-04-portfolio-design.md`) dan dipindahkan ke repo `portfolio` saat implementasi dimulai. Ikuti aturan git: commit atomik `tipe(scope): pesan`, kerja di branch fitur, jalankan test sebelum commit.

## Tahapan implementasi (rinci menyusul lewat skill writing-plans)
1. Scaffold Next.js + Tailwind + tokens + font + lint/test/CI
2. i18n routing (`next-intl`) + layout, navbar kaca, footer, pengalih bahasa
3. Lapisan konten Velite (skema proyek & blog) + contoh MDX
4. Section Home + komponen UI kaca + animasi Reveal
5. Halaman proyek (grid, filter, detail studi kasus RRA)
6. Blog (daftar, tag, artikel, RSS)
7. About + CV + form kontak (Resend)
8. SEO (metadata, OG, sitemap, JSON-LD) + audit aksesibilitas & Lighthouse
9. Deploy ke Vercel + domain

## Diserahkan ke builder / konten dari pemilik
- Nama, foto, bio singkat, dan file CV (ID & EN). Sementara pakai placeholder.
- Materi 2–4 proyek lain (judul, ringkasan, stack, gambar, tautan).
- Domain (opsional; sementara pakai subdomain Vercel, `metadataBase` lewat env).
- **Keputusan saya** yang bisa dikoreksi: dark-first tanpa mode terang, Velite, Resend, Vercel, Bahasa Indonesia sebagai bahasa default.

## Verifikasi
- `npm run lint && npm run typecheck && npm test && npm run build` lolos
- `npx playwright test --trace off`: rute `/id` dan `/en` tampil, pengalih bahasa menjaga halaman yang sama, form kontak tervalidasi
- Lighthouse CI ≥ 95 (Performance, Accessibility, Best Practices, SEO) untuk Home, satu proyek, dan satu artikel
- Cek visual dengan Playwright (screenshot desktop & mobile) dan reduced-motion
- Validasi sitemap, hreflang, dan JSON-LD lewat build output

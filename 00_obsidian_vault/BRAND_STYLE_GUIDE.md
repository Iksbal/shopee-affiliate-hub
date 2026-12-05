---
title: Brand Style Guide - Pilih Rapi
project: 03_PROJECT_AFFILIATE_AUTOMATION
brand: Pilih Rapi
channels:
  - Threads
  - Pinterest
  - Telegram Bot (Cloudflare Workers)
status: active
tags:
  - brand-bible
  - affiliate
  - anti-slop
  - halal-thoyib
---

# Brand Style Guide: Pilih Rapi

Panduan resmi konsistensi visual, nada bahasa, dan kurasi produk untuk ekosistem [[03_PROJECT_AFFILIATE_AUTOMATION]]. Dokumen ini menjadi acuan tunggal untuk penulisan naskah Gemini API, pembuatan visual Cloudflare Workers AI (Flux), dan kurasi manual.

## 1. Prinsip Kurasi: Filter Halal & Thoyib

Setiap produk yang masuk ke antrean wajib memenuhi empat syarat berikut tanpa pengecualian:

1. **100% halal secara zat dan guna:** buku original, perlengkapan kerja dan desk setup, gadget produktivitas, organizer dan dekorasi kamar minimalis, perlengkapan ibadah muslim, serta pakaian atau tas harian yang sopan.
2. **Bebas syubhat dan penipuan:** tolak produk bajakan (khususnya buku atau Al-Quran non-resmi), produk dengan klaim medis palsu, produk terkait judi atau alkohol, serta visual yang membuka aurat.
3. **Jujur dalam klaim:** tidak boleh menulis klaim berlebihan seperti "dijamin 100% berhasil", "paling laris nomor 1", atau mengarang angka terjual dan testimoni fiktif.
4. **Rentang harga rasional:** prioritaskan kisaran Rp 20.000 sampai Rp 150.000 untuk dorongan beli cepat di Threads, dan hingga Rp 250.000 untuk item dekorasi atau perlengkapan kerja yang awet.

## 2. Identitas Visual & Palet Warna (Pinterest 2:3)

Gaya visual mengikuti estetika editorial kertas hangat yang tenang dan rapi. Dilarang memakai gradient biru-ungu, warna neon, efek glow berlebihan, atau ornamen AI generik.

| Nama Tema | Latar (`bg`) | Permukaan (`surface`) | Teks Utama (`ink`) | Teks Sekunder (`muted`) | Aksen (`accent`) | Kategori Cocok |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `warm_paper` | `#F6F1E7` | `#EFE7D8` | `#1F1D1A` | `#5E584F` | `#8C4A27` | Buku original, alas meja |
| `sage_editorial` | `#F2F4EE` | `#E3E8DC` | `#1B241E` | `#4F5D53` | `#3A5A40` | Perlengkapan ibadah, organizer |
| `espresso_linen` | `#F5F2EC` | `#E9E3D7` | `#221C17` | `#61564B` | `#5C3D2E` | Desk setup, tote bag harian |
| `terracotta_sand` | `#F8F3EC` | `#EFE4D6` | `#261E19` | `#6A5A4E` | `#A44A3F` | Lampu tidur, kamar kos hangat |
| `slate_ivory` | `#F4F5F6` | `#E6E9EC` | `#1B2026` | `#535D68` | `#2E4756` | Stand laptop, pegboard dinding |

### Aturan Komposisi & Pencahayaan Pin 2:3

- **Rasio wajib:** 2:3 vertikal (`1000x1500` px untuk foto/editorial, atau `768x1152` px untuk generasi Flux).
- **Prioritas foto:** Mode A (foto produk asli dari pengguna) selalu menjadi pilihan utama karena akurasi barang 100%. Mode B (Workers AI Flux) dipakai sebagai pelengkap visual suasana lifestyle.
- **Pencahayaan:** cahaya alami pagi/sore dari sisi jendela atau cahaya lampu kuning hangat (*warm white* 2700K-3000K). Hindari lampu kilat keras atau latar polos steril tanpa konteks ruang.
- **Tipografi:** gunakan huruf Serif untuk judul produk dan Sans-serif *sentence case* untuk kategori atau harga. Hindari huruf kapital penuh dengan spasi lebar.
- **Zona aman Pinterest:** biarkan pojok kanan bawah gambar bersih dari teks penting agar tidak tertutup tombol perbesar milik antarmuka Pinterest.

## 3. Aturan Copywriting Anti-Slop (Threads & Pinterest)

Semua teks yang dikirim ke Telegram untuk approval wajib mematuhi aturan [[stop-slop]], [[no-ai-slop]], dan [[antislop-copywriting]].

### Struktur Wajib Threads (Aman Algoritma)

1. **Post Utama (maksimal 450 karakter, TANPA LINK):**
   - Mulai langsung dari pengalaman atau masalah kecil sehari-hari yang dekat dengan pembaca.
   - Jelaskan satu solusi nyata dari produk dengan bahasa obrolan wajar.
   - Tutup dengan satu pertanyaan santai untuk memancing komentar.
   - Dilarang menaruh URL atau mention link Shopee di Post Utama.
2. **Reply Komentar Pertama (diterbitkan otomatis setelah jeda):**
   - Satu kalimat pendek, sopan, dan langsung menyertakan tautan `https://s.shopee.co.id/...`.

### Struktur Wajib Pinterest SEO

- **Judul SEO:** maksimal 95 karakter, memuat kata kunci pencarian berbahasa Indonesia yang jelas (contoh: *Lampu Tidur Meja Minimalis Warm Light untuk Kamar Estetik*).
- **Deskripsi SEO:** maksimal 420 karakter, menjelaskan manfaat nyata dan konteks pemakaian, diakhiri 3 sampai 4 tagar relevan.

### Daftar Pola yang Dilarang Keras

- Tanda baca em-dash (`—`) dan double hyphen (`--`).
- Emoji dekoratif pada judul atau tiap poin.
- Kata dan frasa klise AI: *game-changer*, *revolusioner*, *elevate*, *unlock*, *seamless*, *di era digital*, *tak bisa dipungkiri*, *bukan sekadar X melainkan Y*, *mari kita selami*, *tanpa basa-basi*, *kesimpulannya*.
- Kalimat pasif tanpa pelaku yang jelas atau klaim angka tanpa bukti.

### Contoh Perbandingan Copy Threads

**Hindari (Slop AI):**
> Di era digital saat ini, lampu meja bukan sekadar penerangan — ini adalah game-changer revolusioner untuk kamar Anda! Cek link di bio sekarang!

**Gunakan (Pilih Rapi):**
> Salah satu kebiasaan kecil yang bikin tidur lebih cepat nyenyak: matikan lampu plafon putih 30 menit sebelum tidur, lalu ganti ke lampu meja warna warm.
>
> Cahaya kuning hangat bikin mata lebih rileks pas lagi baca buku di kasur. Kamar kos ukuran 3x3 pun terasa lebih tenang.
>
> Kalian tim tidur gelap total atau tetap nyalain lampu tidur redup?

## 4. Template Prompt Visual AI (Cloudflare Flux-1-Schnell)

Saat Mode B dipilih di Telegram, Worker membangun prompt dengan struktur berikut:

- **Subjek:** produk yang diminta pengguna ditempatkan secara natural di atas meja kayu oak muda atau nakas kamar minimalis.
- **Suasana:** pencahayaan jendela pagi lembut atau warm ambient lamp, latar belakang dinding krem linen hangat (`#F6F1E7`), komposisi editorial bersih rasio vertikal 2:3.
- **Larangan visual:** tanpa teks di dalam gambar, tanpa watermark, tanpa logo toko, tanpa orang atau bagian tubuh tidak sopan, tanpa warna neon.

## 5. Jadwal Operasional Harian (WIB)

- **08:00 WIB:** Pengingat stok pagi via Telegram (jika antrean kosong) + slot publikasi pagi.
- **13:00 WIB:** Slot publikasi siang (istirahat kerja/kuliah).
- **19:00 WIB:** Slot publikasi malam (waktu santai belanja impulsif).

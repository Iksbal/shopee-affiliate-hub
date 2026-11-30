# Shopee Affiliate Automation Hub (`03_PROJECT_AFFILIATE_AUTOMATION`)

Sistem otomasi gratis tanpa API dan tanpa sewa VPS untuk mengelola konten **Shopee Affiliate** di **Threads** dan **Pinterest Auto-Publish RSS**, dengan filter **Halal & Thoyib** serta **Anti-Slop**.

## Tautan Penting

- **Dashboard Pemantauan (Web):** `https://iksbal.github.io/shopee-affiliate-hub/`
- **URL RSS Pinterest (Auto-Publish):** `https://iksbal.github.io/shopee-affiliate-hub/pinterest_rss_feed.xml`
- **File Bulk CSV Pinterest:** `https://iksbal.github.io/shopee-affiliate-hub/pinterest_bulk_upload.csv`
- **Edit Data Produk (Master CSV):** `01_input_sheet/SHOPEE_AFFILIATE_MASTER.csv`

## Cara Kerja Harian (Tanpa Coding)

1. Buka `01_input_sheet/SHOPEE_AFFILIATE_MASTER.csv` di GitHub (klik ikon pensil *Edit*) atau di Google Drive.
2. Isi kolom `link_shopee_affiliate` dengan link `s.shopee.co.id/...` milik Anda, tambahkan URL foto produk di `link_gambar_produk` (opsional), lalu ubah kolom `status` dari `NEEDS_LINK` menjadi `READY`.
3. Simpan perubahan (*Commit changes*).
4. Dalam waktu sekitar 30 sampai 60 detik, **GitHub Actions** otomatis:
   - Memeriksa filter Halal & Anti-Slop.
   - Merender gambar Pin Pinterest 2:3 (`1000x1500` px).
   - Memperbarui `pinterest_rss_feed.xml` dan `pinterest_bulk_upload.csv`.
   - Memperbarui halaman Dashboard Web.
5. **Pinterest:** Cukup sambungkan URL `pinterest_rss_feed.xml` sekali di *Pinterest Business -> Settings -> Bulk create Pins / Auto-publish*.
6. **Threads:** Buka Dashboard Web dari HP/laptop, klik **Salin Post Utama** lalu tempel ke Threads, kemudian klik **Salin Reply Link** untuk komentar pertama.

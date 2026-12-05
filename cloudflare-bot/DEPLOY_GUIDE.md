# Panduan Deploy Bot Telegram 24/7 di Cloudflare Workers (Paket Free Rp 0/bulan)

Panduan langkah demi langkah untuk menjalankan bot `Pilih Rapi` secara otomatis 24/7 dengan biaya Rp 0/bulan memakai Cloudflare Workers, KV, R2, Workers AI (Flux-1-Schnell), dan Gemini API Free Tier.

## Prasyarat yang Perlu Disiapkan

1. **Akun Cloudflare Gratis:** Daftar di `https://dash.cloudflare.com/sign-up`.
2. **Node.js versi 20+** terpasang di komputer/terminal.
3. **Token & Kunci Rahasia** (jangan pernah ditulis di dalam kode):
   - `TELEGRAM_BOT_TOKEN` (dari `@BotFather` — Anda sudah punya `@rapiin_id_bot`).
   - `ALLOWED_TELEGRAM_USER_ID` (ID Telegram pribadi Anda, bisa cek lewat `@userinfobot` — milik Anda: `8551058297`).
   - `GEMINI_API_KEY` (gratis di `https://aistudio.google.com/apikey`).
   - `THREADS_ACCESS_TOKEN` (dari Meta Developer -> *Akses Threads API* -> *Generator Token Pengguna*).
   - `THREADS_USER_ID` (opsional, cukup isi `me`).

---

## Langkah 1: Bikin Bot di `@BotFather` (Lewati jika memakai `@rapiin_id_bot`)

1. Buka Telegram, cari **`@BotFather`**, klik **Start**, lalu ketik `/newbot`.
2. Masukkan nama tampilan bot (contoh: `Pilih Rapi Bot`).
3. Masukkan username bot tanpa spasi diakhiri `bot` (contoh: `pilihrapi_bot`).
4. Salin **HTTP API Token** yang muncul dan simpan sementara di catatan aman.
5. Cari **`@userinfobot`**, klik **Start**, dan catat angka **`Id`** Telegram Anda untuk whitelist keamanan.

---

## Langkah 2: Siapkan Proyek & Login Cloudflare

Buka terminal di dalam folder `cloudflare-bot/`:

```bash
cd cloudflare-bot
npm install
npx wrangler login
```

Browser akan terbuka. Klik **Allow** agar Wrangler tersambung ke akun Cloudflare Free Anda.

---

## Langkah 3: Buat Cloudflare KV & R2 (Gratis)

Jalankan dua perintah berikut:

```bash
# 1. Buat database KV untuk menyimpan Draft, APPROVED_QUEUE, & Riwayat RSS
npx wrangler kv namespace create AFFILIATE_KV

# 2. Buat R2 Bucket untuk menyimpan foto produk asli & gambar Flux 2:3 (Gratis 10 GB)
npx wrangler r2 bucket create pilih-rapi-media
```

*(Catatan: Saat pertama kali membuat R2 Bucket, Cloudflare kadang meminta aktivasi menu **R2 Object Storage** di dashboard Cloudflare. Paket gratis menyediakan 10 GB penyimpanan/bulan dengan kuota gratis tanpa biaya selama dalam batas Free Tier.)*

Salin nilai `id = "..."` yang muncul dari perintah `kv namespace create`, lalu buka `wrangler.toml` dan ganti `ISI_KV_NAMESPACE_ID` dengan ID tersebut.

---

## Langkah 4: Pasang Semua Rahasia (Cloudflare Secrets)

Jalankan satu per satu perintah berikut di terminal (tempel nilainya saat diminta, lalu tekan Enter):

```bash
npx wrangler secret put TELEGRAM_BOT_TOKEN
npx wrangler secret put ALLOWED_TELEGRAM_USER_ID
npx wrangler secret put GEMINI_API_KEY
npx wrangler secret put THREADS_ACCESS_TOKEN
npx wrangler secret put THREADS_USER_ID
npx wrangler secret put TELEGRAM_WEBHOOK_SECRET
```

Catatan pengisian:
- `THREADS_USER_ID`: ketik `me` lalu Enter.
- `TELEGRAM_WEBHOOK_SECRET`: ketik kode rahasia bebas tanpa spasi (contoh: `pilihrapi2026rahasia`) untuk melindungi endpoint webhook.

---

## Langkah 5: Deploy ke Cloudflare Workers

Jalankan pengecekan tipe TypeScript lalu deploy:

```bash
npm run typecheck
npm run deploy
```

Setelah sukses, Wrangler akan menampilkan URL Worker publik Anda, misalnya:
`https://pilih-rapi-affiliate-bot.<subdomain-anda>.workers.dev`

Buka `wrangler.toml`, isi `PUBLIC_BASE_URL` dengan URL Worker tersebut, lalu jalankan `npm run deploy` satu kali lagi agar URL media dan RSS selalu akurat.

---

## Langkah 6: Pasang Webhook Telegram (Agar Bot Merespons 24/7 Instan)

Ganti `<TOKEN_BOT>`, `<URL_WORKER>`, dan `<WEBHOOK_SECRET>` sesuai milik Anda, lalu jalankan perintah ini di terminal:

```bash
curl -X POST "https://api.telegram.org/bot<TOKEN_BOT>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "<URL_WORKER>/telegram-webhook",
    "secret_token": "<WEBHOOK_SECRET>"
  }'
```

Jika muncul `{"ok":true,"result":true,"description":"Webhook was set"}`, bot 24/7 Anda sudah aktif penuh!

*(Catatan penting: Setelah Webhook aktif di Cloudflare Workers, nonaktifkan workflow polling lama `telegram_assistant.yml` di GitHub Actions agar tidak bentrok dengan Webhook Telegram.)*

---

## Langkah 7: Sambungkan Pinterest Business RSS (Tanpa Daftar API Pinterest)

1. Buka akun **Pinterest Business** -> **Settings** -> **Link to Pinterest** -> **Claim Website** pada `<URL_WORKER>`.
   - Ambil kode `<meta name="p:domain_verify" content="..."/>`, masukkan nilai `content`-nya ke `PINTEREST_DOMAIN_VERIFY` di `wrangler.toml`, lalu `npm run deploy` -> klik **Claim**.
2. Masuk ke **Settings** -> **Import content** -> **Auto-publish**.
3. Tempel URL RSS Worker Anda:
   `<URL_WORKER>/pinterest-rss.xml`
4. Pilih Board tujuan lalu klik **Save**.

---

## Langkah 8: Tes Kirim 1 Foto Produk Pertama di Telegram

1. Buka chat bot Anda di Telegram (`@rapiin_id_bot`), ketik `/start`.
2. Kirim **1 foto produk asli** dari galeri HP dengan caption:
   ```text
   https://s.shopee.co.id/3qP6k8koCx Lampu Tidur Meja Minimalis Warm Rp 65.000
   ```
3. Dalam beberapa detik, bot akan membalas dengan:
   - **Preview Gambar** (Mode A: foto asli di R2)
   - **Draf Threads** (Post Utama tanpa link + Reply Link Shopee)
   - **Draf Pinterest SEO**
   - Tombol inline:
     - **`✅ APPROVE & ANTRIKAN`** -> masuk `APPROVED_QUEUE` (terbit otomatis jam 08:00, 13:00, atau 19:00 WIB).
     - **`🔄 REVISI`** -> Gemini AI menulis ulang dengan angle berbeda.
     - **`🎨 VISUAL AI FLUX`** -> generate visual lifestyle 2:3 baru via Cloudflare Workers AI (Mode B).
     - **`✖️ TOLAK`** -> hapus draft.
4. Untuk mengetes publikasi langsung tanpa menunggu jam cron, ketik **`/publish_now`** di chat Telegram.

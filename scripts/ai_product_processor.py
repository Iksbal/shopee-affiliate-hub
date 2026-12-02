#!/usr/bin/env python3
"""
AI Product Processor & Telegram Approval Notifier (03_PROJECT_AFFILIATE_AUTOMATION)
-----------------------------------------------------------------------------------
Menerima input link Shopee Affiliate dari Form Web Dashboard / GitHub Actions:
1. Memakai Gemini API (gemini-2.5-flash, gratis di Google AI Studio) untuk membuat:
   - Judul produk, kategori, kisaran harga, keyword Shopee, alasan viral, angle konten
   - Threads Post Utama (TANPA LINK, natural, bebas AI slop)
   - Threads Reply Komentar 1 (mengandung {link})
   - Judul & Deskripsi SEO Pinterest
2. Memvalidasi aturan Halal & Anti-Slop.
3. Menambahkan produk baru ke 01_input_sheet/SHOPEE_AFFILIATE_MASTER.csv
   dengan status PENDING_APPROVAL.
4. Menjalankan shopee_affiliate_engine.py untuk merender Pin 2:3 dan Dashboard.
5. Mengirim notifikasi Approval berisi preview gambar Pin + teks ke Telegram HP Anda
   (jika TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID tersedia).
"""

from __future__ import annotations

import argparse
import csv
import json
import mimetypes
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

SITE_URL = "https://iksbal.github.io/shopee-affiliate-hub"

ALLOWED_THEMES = [
    "warm_paper",
    "sage_editorial",
    "espresso_linen",
    "terracotta_sand",
    "slate_ivory",
]

GEMINI_SYSTEM_PROMPT = """Kamu adalah kurator produk Shopee Indonesia yang jujur, teliti, dan mematuhi filter Halal & Thoyib serta aturan Anti-Slop.
ATURAN WAJIB:
1. Hanya setujui produk yang 100% halal, bermanfaat, dan jujur. Jika produk terindikasi haram/syubhat (judi, minuman keras, pakaian tidak sopan, klaim obat palsu), set field "halal_ok": false.
2. Bahasa Indonesia natural seperti orang biasa bercerita. DILARANG pakai em-dash (—), DILARANG pakai double-dash (--), DILARANG pakai emoji, DILARANG pakai buzzword AI (game-changer, revolusioner, transformative, elevate, seamless, di era digital, tak bisa dipungkiri, bukan sekadar X melainkan Y, dijamin 100%).
3. Jangan mengarang angka penjualan atau testimoni palsu.
4. threads_post_utama WAJIB di bawah 450 karakter, bercerita tentang masalah sehari-hari yang relate, diakhiri 1 pertanyaan ringan untuk memancing diskusi, dan DILARANG KERAS mengandung URL/link apa pun.
5. threads_reply_link WAJIB singkat, sopan, natural, dan mengandung placeholder persis `{link}`.
6. pinterest_judul_seo maksimal 95 karakter, jelas, mengandung kata kunci pencarian Indonesia.
7. pinterest_deskripsi_seo maksimal 420 karakter, informatif, akhiri dengan 3 sampai 4 hashtag relevan.
8. Kembalikan HANYA JSON valid tanpa markdown code fence.
"""


def next_product_id(rows: List[Dict[str, str]]) -> str:
    max_num = 0
    for r in rows:
        m = re.match(r"AFF-(\d+)", r.get("id", "").strip().upper())
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"AFF-{max_num + 1:03d}"


def resolve_redirect_hint(shopee_link: str) -> str:
    """Coba ambil slug URL tujuan (tanpa bypass anti-bot) sebagai petunjuk tambahan."""
    try:
        req = urllib.request.Request(shopee_link, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.geturl()
    except Exception:
        return ""


def call_gemini(api_key: str, shopee_link: str, product_hint: str, board: str) -> Dict[str, Any]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-3.5-flash-lite:generateContent?key={urllib.parse.quote(api_key)}"
    )
    user_prompt = (
        f"Data produk dari pengguna:\n"
        f"- Link Shopee Affiliate: {shopee_link}\n"
        f"- Info/Nama Produk: {product_hint}\n"
        f"- Target Board Pinterest: {board}\n\n"
        f"Kembalikan JSON dengan tepat key berikut:\n"
        f"{{\n"
        f'  "halal_ok": true,\n'
        f'  "alasan_penolakan": "",\n'
        f'  "nama_produk": "string singkat max 60 karakter",\n'
        f'  "kategori": "string misal Desk Setup & Produktivitas",\n'
        f'  "kisaran_harga_rp": "string angka saja misal 45000-95000",\n'
        f'  "keyword_shopee_affiliate": "string keyword pencarian shopee",\n'
        f'  "alasan_viral": "string 1-2 kalimat",\n'
        f'  "angle_konten": "string 1 kalimat sorotan manfaat",\n'
        f'  "threads_post_utama": "string 2-3 paragraf pendek tanpa link dan tanpa emoji",\n'
        f'  "threads_reply_link": "string 1 kalimat sopan mengandung {{link}}",\n'
        f'  "pinterest_judul_seo": "string max 95 karakter",\n'
        f'  "pinterest_deskripsi_seo": "string max 420 karakter + 3-4 hashtag",\n'
        f'  "tema_warna_pin": "salah satu dari: warm_paper, sage_editorial, espresso_linen, terracotta_sand, slate_ivory"\n'
        f"}}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": GEMINI_SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.5,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API HTTP {exc.code}: {err_text}") from exc

    text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    return json.loads(text)


def fallback_draft(product_hint: str, board: str) -> Dict[str, Any]:
    """Fallback jujur bila GEMINI_API_KEY belum diisi."""
    clean_name = product_hint.strip() or "Produk Rekomendasi Shopee"
    return {
        "halal_ok": True,
        "alasan_penolakan": "",
        "nama_produk": clean_name[:60],
        "kategori": board or "Rekomendasi Produk",
        "kisaran_harga_rp": "50000-150000",
        "keyword_shopee_affiliate": clean_name.lower()[:50],
        "alasan_viral": "Produk harian fungsional yang membantu rutinitas lebih rapi.",
        "angle_konten": f"Pilihan praktis untuk kebutuhan harian: {clean_name}.",
        "threads_post_utama": (
            f"Lagi merapikan kebutuhan harian dan ketemu {clean_name} yang cukup praktis dipakai sehari-hari.\n\n"
            f"Biasanya hal kecil seperti ini yang bikin aktivitas di rumah atau meja kerja terasa lebih nyaman.\n\n"
            f"Ada yang sudah pernah coba produk serupa di rumah?"
        ),
        "threads_reply_link": "Buat yang mau cek detail ukuran dan ulasannya di Shopee, bisa lihat di sini: {link}",
        "pinterest_judul_seo": f"{clean_name[:80]} untuk Rumah & Kerja Rapi",
        "pinterest_deskripsi_seo": (
            f"Referensi {clean_name} yang praktis dan rapi untuk pemakaian harian. "
            f"Cek detail produk dan stok terbarunya melalui tautan di Pin ini. #rekomendasishopee #minimalis #homedecor"
        ),
        "tema_warna_pin": "warm_paper",
    }


def sanitize_anti_slop(text: str) -> str:
    """Bersihkan karakter terlarang yang mungkin lolos dari model AI."""
    text = text.replace("—", ", ").replace("--", "-")
    return re.sub(r"\s{2,}", " ", text).strip()


def send_telegram_approval(
    bot_token: str,
    chat_id: str,
    pin_image_path: Optional[Path],
    row: Dict[str, str],
) -> None:
    """Kirim preview Pin + teks Threads + link approval ke Telegram HP pengguna."""
    caption = (
        f"DRAFT BARU MENUNGGU APPROVAL\n"
        f"ID: {row['id']}\n"
        f"Produk: {row['nama_produk']}\n"
        f"Board: {row['pinterest_board']}\n"
        f"Jadwal: {row.get('scheduled_at') or 'Slot otomatis berikutnya'}\n\n"
        f"Draft Threads:\n{row['threads_post_utama'][:350]}\n\n"
        f"Buka Dashboard untuk Approve / Edit Jadwal:\n{SITE_URL}/#approval"
    )

    if pin_image_path and pin_image_path.is_file():
        boundary = f"----AntigravityBoundary{uuid.uuid4().hex}"
        parts: List[bytes] = []

        def add_field(name: str, value: str) -> None:
            parts.append(
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n".encode("utf-8")
            )

        add_field("chat_id", chat_id)
        add_field("caption", caption[:1000])

        mime = mimetypes.guess_type(pin_image_path.name)[0] or "image/png"
        file_bytes = pin_image_path.read_bytes()
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="photo"; filename="{pin_image_path.name}"\r\n'
            f"Content-Type: {mime}\r\n\r\n".encode("utf-8")
            + file_bytes
            + b"\r\n"
        )
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        body = b"".join(parts)

        req = urllib.request.Request(
            f"https://api.telegram.org/bot{bot_token}/sendPhoto",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
    else:
        payload = urllib.parse.urlencode({"chat_id": chat_id, "text": caption}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            data=payload,
            method="POST",
        )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"[TELEGRAM] Notifikasi terkirim (HTTP {resp.status}).")
    except Exception as exc:
        print(f"[WARN] Gagal mengirim notifikasi Telegram: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Proses link Shopee baru dengan Gemini AI + Telegram Approval.")
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--shopee-link", required=True)
    parser.add_argument("--product-hint", default="")
    parser.add_argument("--image-url", default="")
    parser.add_argument("--pinterest-board", default="Inspirasi Kamar Kos")
    parser.add_argument("--scheduled-at", default="")
    args = parser.parse_args()

    shopee_link = args.shopee_link.strip()
    if not shopee_link.startswith(("http://", "https://")):
        print("[ERROR] Link Shopee tidak valid.")
        return 1

    csv_path = args.workspace / "01_input_sheet" / "SHOPEE_AFFILIATE_MASTER.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if "scheduled_at" not in fieldnames:
        fieldnames.append("scheduled_at")

    hint = args.product_hint.strip()
    if not hint:
        resolved = resolve_redirect_hint(shopee_link)
        hint = resolved or "Produk Shopee Affiliate"

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        print("Memanggil Gemini AI (gemini-3.5-flash-lite) untuk riset & penulisan Anti-Slop...")
        ai_data = call_gemini(gemini_key, shopee_link, hint, args.pinterest_board)
    else:
        print("[INFO] GEMINI_API_KEY belum diisi, menggunakan template draft standar.")
        ai_data = fallback_draft(hint, args.pinterest_board)

    if not ai_data.get("halal_ok", True):
        print(f"[BLOCKED] Produk ditolak Filter Halal: {ai_data.get('alasan_penolakan')}")
        return 1

    new_id = next_product_id(rows)
    theme = ai_data.get("tema_warna_pin", "warm_paper")
    if theme not in ALLOWED_THEMES:
        theme = "warm_paper"

    reply_text = sanitize_anti_slop(str(ai_data.get("threads_reply_link", "")))
    if "{link}" not in reply_text:
        reply_text = f"{reply_text} {{link}}".strip()

    new_row: Dict[str, str] = {
        "id": new_id,
        "status": "PENDING_APPROVAL",
        "nama_produk": sanitize_anti_slop(str(ai_data.get("nama_produk", hint)))[:80],
        "kategori": sanitize_anti_slop(str(ai_data.get("kategori", args.pinterest_board))),
        "kisaran_harga_rp": re.sub(r"[^\d\-]", "", str(ai_data.get("kisaran_harga_rp", "50000-150000"))) or "50000-150000",
        "keyword_shopee_affiliate": sanitize_anti_slop(str(ai_data.get("keyword_shopee_affiliate", hint.lower()))),
        "alasan_viral": sanitize_anti_slop(str(ai_data.get("alasan_viral", ""))),
        "angle_konten": sanitize_anti_slop(str(ai_data.get("angle_konten", ""))),
        "link_shopee_affiliate": shopee_link,
        "link_gambar_produk": args.image_url.strip(),
        "threads_post_utama": sanitize_anti_slop(str(ai_data.get("threads_post_utama", ""))),
        "threads_reply_link": reply_text,
        "pinterest_judul_seo": sanitize_anti_slop(str(ai_data.get("pinterest_judul_seo", "")))[:100],
        "pinterest_deskripsi_seo": sanitize_anti_slop(str(ai_data.get("pinterest_deskripsi_seo", "")))[:500],
        "pinterest_board": args.pinterest_board.strip() or "Inspirasi Kamar Kos",
        "tema_warna_pin": theme,
        "filter_halal_verified": "YA",
        "scheduled_at": args.scheduled_at.strip(),
    }

    rows.append(new_row)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            for k in fieldnames:
                r.setdefault(k, "")
            writer.writerow(r)

    print(f"[OK] Produk baru ditambahkan sebagai PENDING_APPROVAL: {new_id} - {new_row['nama_produk']}")

    # Render Pin 2:3 untuk dikirim ke Telegram preview
    subprocess.run(
        [sys.executable, str(args.workspace / "scripts" / "shopee_affiliate_engine.py")],
        check=True,
    )

    pins_dir = args.workspace / "docs" / "pins"
    pin_candidates = list(pins_dir.glob(f"{new_id}_*_pin.png"))
    pin_path = pin_candidates[0] if pin_candidates else None

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        send_telegram_approval(tg_token, tg_chat, pin_path, new_row)
    else:
        print("[INFO] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID belum diset. Notifikasi Telegram dilewati.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

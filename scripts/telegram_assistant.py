#!/usr/bin/env python3
"""
Telegram Full-Auto Assistant (@rapiin_id_bot)
---------------------------------------------
Menangani operasional harian Shopee Affiliate langsung dari chat Telegram HP:
1. --mode daily-reminder (otomatis jam 08.00 WIB):
   Mengirim laporan status antrean + meminta link & foto produk Shopee hari ini.
2. --mode poll (otomatis berkala via GitHub Actions):
   Membaca pesan terbaru dari pemilik bot (TELEGRAM_CHAT_ID):
   - Kirim foto/pesan berisi link https://s.shopee.co.id/... (+ nama/harga produk)
     -> unduh foto ke assets/products/, proses pakai Gemini AI (ai_product_processor.py),
        render Pin 2:3, kirim balik preview Pin + draft Threads ke Telegram!
   - Balas `/ok AFF-011` atau `/ok AFF-011 2026-12-03 19:00`
     -> set status READY + jadwal WIB, rebuild Dashboard & RSS Pinterest!
   - Balas `/tolak AFF-011`
     -> set status REJECTED.
   - Balas `/status`
     -> kirim ringkasan antrean + link Dashboard Web.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

SITE_URL = "https://iksbal.github.io/shopee-affiliate-hub"
SHOPEE_URL_RE = re.compile(r"https?://(?:s\.)?shopee\.co\.id/\S+", re.IGNORECASE)


def tg_request(bot_token: str, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    data = urllib.parse.urlencode(params or {}).encode("utf-8") if params else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_message(bot_token: str, chat_id: str, text: str) -> None:
    tg_request(bot_token, "sendMessage", {"chat_id": chat_id, "text": text})


def download_telegram_photo(bot_token: str, file_id: str, dest_path: Path) -> bool:
    try:
        info = tg_request(bot_token, "getFile", {"file_id": file_id})
        file_path = info.get("result", {}).get("file_path")
        if not file_path:
            return False
        file_url = f"https://api.telegram.org/file/bot{bot_token}/{file_path}"
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(file_url, timeout=30) as resp:
            dest_path.write_bytes(resp.read())
        return True
    except Exception as exc:
        print(f"[WARN] Gagal unduh foto Telegram: {exc}")
        return False


def load_state(state_path: Path) -> Dict[str, Any]:
    if state_path.is_file():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {"last_update_id": 0}


def save_state(state_path: Path, state: Dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def summarize_queue(workspace: Path) -> str:
    csv_path = workspace / "01_input_sheet" / "SHOPEE_AFFILIATE_MASTER.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    posted_path = workspace / "data" / "threads_posted_log.json"
    posted_count = 0
    if posted_path.is_file():
        posted_count = len(json.loads(posted_path.read_text(encoding="utf-8")).get("posted", {}))

    pending = [r["id"] for r in rows if r.get("status", "").upper() == "PENDING_APPROVAL"]
    ready = [
        r["id"]
        for r in rows
        if r.get("status", "").upper() == "READY"
        and "ISI_LINK_AFFILIATE" not in r.get("link_shopee_affiliate", "")
    ]
    needs = [r["id"] for r in rows if r.get("status", "").upper() == "NEEDS_LINK"]

    return (
        f"Status Antrean Pilih Rapi:\n"
        f"- Menunggu Approval: {len(pending)} ({', '.join(pending) if pending else '-'})\n"
        f"- Siap Tayang (READY): {len(ready)} ({', '.join(ready) if ready else '-'})\n"
        f"- Belum Isi Link: {len(needs)}\n"
        f"- Sudah Tayang Threads: {posted_count}\n\n"
        f"Dashboard Tracker:\n{SITE_URL}/"
    )


def handle_daily_reminder(bot_token: str, chat_id: str, workspace: Path) -> int:
    summary = summarize_queue(workspace)
    msg = (
        f"Selamat pagi! Waktunya isi stok konten hari ini.\n\n"
        f"{summary}\n\n"
        f"Cara input cepat dari HP:\n"
        f"Kirim 1 FOTO PRODUK dengan caption berisi link Shopee + nama produk & harga.\n"
        f"Contoh caption:\n"
        f"https://s.shopee.co.id/xxxx Rak Bumbu Kayu 2 Susun Rp 55rb #Inspirasi Kamar Kos\n\n"
        f"Perintah cepat:\n"
        f"- /ok AFF-011 (approve langsung)\n"
        f"- /ok AFF-011 2026-12-03 19:00 (approve + jadwal WIB)\n"
        f"- /tolak AFF-011 (tolak draft)\n"
        f"- /status (cek ringkasan antrean)"
    )
    send_message(bot_token, chat_id, msg)
    print("[TELEGRAM] Pengingat harian terkirim.")
    return 0


def parse_board_from_text(text: str) -> str:
    lowered = text.lower()
    if "desk" in lowered or "laptop" in lowered or "meja kerja" in lowered:
        return "Desk Setup Minimalis"
    if "buku" in lowered:
        return "Rekomendasi Buku"
    if "ibadah" in lowered or "sajadah" in lowered or "quran" in lowered or "mukena" in lowered:
        return "Perlengkapan Ibadah"
    if "outfit" in lowered or "tas" in lowered or "tote" in lowered or "baju" in lowered:
        return "Outfit & Harian"
    return "Inspirasi Kamar Kos"


def handle_poll(bot_token: str, allowed_chat_id: str, workspace: Path) -> int:
    state_path = workspace / "data" / "telegram_state.json"
    state = load_state(state_path)
    offset = int(state.get("last_update_id", 0)) + 1

    resp = tg_request(bot_token, "getUpdates", {"offset": offset, "timeout": 1})
    updates: List[Dict[str, Any]] = resp.get("result", [])
    if not updates:
        print("[TELEGRAM] Tidak ada pesan baru.")
        return 0

    changed = False
    for upd in updates:
        update_id = int(upd.get("update_id", 0))
        state["last_update_id"] = max(int(state.get("last_update_id", 0)), update_id)

        msg = upd.get("message") or upd.get("edited_message")
        if not msg:
            continue

        chat_id = str(msg.get("chat", {}).get("id", ""))
        if allowed_chat_id and chat_id != allowed_chat_id:
            print(f"[SKIP] Pesan dari chat_id tidak dikenal: {chat_id}")
            continue

        text = (msg.get("text") or msg.get("caption") or "").strip()
        photos = msg.get("photo") or []

        if not text and not photos:
            continue

        # 1. Perintah /start atau /status
        if text.lower().startswith(("/start", "/status", "/help")):
            send_message(
                bot_token,
                chat_id,
                f"Halo! Bot Asisten Pilih Rapi aktif.\n\n{summarize_queue(workspace)}\n\n"
                f"Kirim foto + link https://s.shopee.co.id/... untuk diproses AI, atau balas /ok <ID> untuk approve.",
            )
            continue

        # 2. Perintah /ok AFF-011 [YYYY-MM-DD HH:MM]
        ok_match = re.match(r"^/(?:ok|approve)\s+(AFF-\d+)(?:\s+(.+))?$", text, re.IGNORECASE)
        if ok_match:
            pid = ok_match.group(1).upper()
            sched = (ok_match.group(2) or "").strip()
            cmd = [
                sys.executable,
                str(workspace / "scripts" / "approve_and_schedule.py"),
                "--product-id",
                pid,
                "--decision",
                "READY",
            ]
            if sched:
                cmd.extend(["--scheduled-at", sched])
            subprocess.run(cmd, check=True)
            subprocess.run([sys.executable, str(workspace / "scripts" / "shopee_affiliate_engine.py")], check=True)
            changed = True
            continue

        # 3. Perintah /tolak AFF-011
        rej_match = re.match(r"^/(?:tolak|reject)\s+(AFF-\d+)$", text, re.IGNORECASE)
        if rej_match:
            pid = rej_match.group(1).upper()
            subprocess.run(
                [
                    sys.executable,
                    str(workspace / "scripts" / "approve_and_schedule.py"),
                    "--product-id",
                    pid,
                    "--decision",
                    "REJECTED",
                ],
                check=True,
            )
            subprocess.run([sys.executable, str(workspace / "scripts" / "shopee_affiliate_engine.py")], check=True)
            changed = True
            continue

        # 4. Input Link Shopee baru (+ foto produk opsional langsung dari Telegram!)
        url_match = SHOPEE_URL_RE.search(text)
        if url_match:
            shopee_link = url_match.group(0).rstrip(".,)")
            hint = SHOPEE_URL_RE.sub("", text).strip() or "Produk Shopee Affiliate"
            board = parse_board_from_text(hint)

            local_img_rel = ""
            if photos:
                # Ambil resolusi terbesar (elemen terakhir)
                best_file_id = photos[-1]["file_id"]
                img_filename = f"tg_{update_id}.jpg"
                img_path = workspace / "assets" / "products" / img_filename
                if download_telegram_photo(bot_token, best_file_id, img_path):
                    local_img_rel = str(img_path.relative_to(workspace))

            send_message(bot_token, chat_id, f"Siap! Sedang memproses '{hint[:50]}' dengan AI...")
            proc_cmd = [
                sys.executable,
                str(workspace / "scripts" / "ai_product_processor.py"),
                "--shopee-link",
                shopee_link,
                "--product-hint",
                hint,
                "--pinterest-board",
                board,
            ]
            if local_img_rel:
                proc_cmd.extend(["--image-url", local_img_rel])
            subprocess.run(proc_cmd, check=True)
            changed = True
            continue

        send_message(
            bot_token,
            chat_id,
            "Pesan diterima, tapi belum ada link Shopee (`https://s.shopee.co.id/...`) atau perintah (/status, /ok AFF-011, /tolak AFF-011).",
        )

    save_state(state_path, state)
    print(f"[TELEGRAM] Polling selesai. Changed={changed}, last_update_id={state['last_update_id']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Telegram Assistant untuk Shopee Affiliate Hub.")
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--mode", choices=["poll", "daily-reminder"], required=True)
    args = parser.parse_args()

    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not bot_token or not chat_id:
        print("[SETUP BELUM LENGKAP] TELEGRAM_BOT_TOKEN atau TELEGRAM_CHAT_ID belum diset di GitHub Secrets.")
        return 0

    if args.mode == "daily-reminder":
        return handle_daily_reminder(bot_token, chat_id, args.workspace)
    return handle_poll(bot_token, chat_id, args.workspace)


if __name__ == "__main__":
    sys.exit(main())

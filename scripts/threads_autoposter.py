#!/usr/bin/env python3
"""
Threads Auto-Poster (03_PROJECT_AFFILIATE_AUTOMATION)
-----------------------------------------------------
Memposting 1 produk berstatus READY dari SHOPEE_AFFILIATE_MASTER.csv ke Threads
secara otomatis melalui Threads Graph API resmi (gratis):
  1. Kirim Post Utama (TANPA LINK agar akun aman dari penalti spam algoritma).
  2. Tunggu 25 detik agar Threads selesai mengindeks post utama.
  3. Kirim Reply Komentar Pertama berisi link Shopee Affiliate (reply_to_id).
  4. Simpan ID produk ke data/threads_posted_log.json agar tidak pernah posting dobel.

Membutuhkan 2 GitHub Secrets / Environment Variables:
  - THREADS_USER_ID
  - THREADS_ACCESS_TOKEN
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

GRAPH_BASE = "https://graph.threads.net/v1.0"


def api_post(endpoint: str, params: Dict[str, str]) -> Dict[str, Any]:
    url = f"{GRAPH_BASE}/{endpoint.lstrip('/')}"
    encoded = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=encoded, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Threads API HTTP {exc.code} pada {endpoint}: {body}") from exc


def publish_text_post(
    user_id: str,
    access_token: str,
    text: str,
    reply_to_id: Optional[str] = None,
) -> str:
    create_params: Dict[str, str] = {
        "media_type": "TEXT",
        "text": text,
        "access_token": access_token,
    }
    if reply_to_id:
        create_params["reply_to_id"] = reply_to_id

    created = api_post(f"{user_id}/threads", create_params)
    creation_id = created.get("id")
    if not creation_id:
        raise RuntimeError(f"Gagal membuat container Threads: {created}")

    # Jeda singkat sebelum publish sesuai anjuran Threads API
    time.sleep(3)

    published = api_post(
        f"{user_id}/threads_publish",
        {
            "creation_id": str(creation_id),
            "access_token": access_token,
        },
    )
    post_id = published.get("id")
    if not post_id:
        raise RuntimeError(f"Gagal mem-publish container Threads: {published}")
    return str(post_id)


def load_posted_log(log_path: Path) -> Dict[str, Any]:
    if log_path.is_file():
        return json.loads(log_path.read_text(encoding="utf-8"))
    return {"posted": {}}


def save_posted_log(log_path: Path, data: Dict[str, Any]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def is_schedule_due(scheduled_at: str) -> bool:
    """Kembalikan True jika jadwal kosong atau sudah melewati waktu WIB saat ini."""
    clean = scheduled_at.strip()
    if not clean:
        return True
    wib_tz = dt.timezone(dt.timedelta(hours=7))
    now_wib = dt.datetime.now(wib_tz)
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            parsed = dt.datetime.strptime(clean, fmt).replace(tzinfo=wib_tz)
            return now_wib >= parsed
        except ValueError:
            continue
    return True


def pick_next_product(rows: List[Dict[str, str]], posted_ids: set[str], target_id: Optional[str]) -> Optional[Dict[str, str]]:
    for row in rows:
        item_id = row.get("id", "").strip()
        status = row.get("status", "").strip().upper()
        link = row.get("link_shopee_affiliate", "").strip()
        halal = row.get("filter_halal_verified", "").strip().upper()
        scheduled_at = row.get("scheduled_at", "").strip()

        if target_id and item_id.upper() != target_id.upper():
            continue
        if not target_id and item_id in posted_ids:
            continue
        if status != "READY":
            continue
        if halal != "YA":
            continue
        if not link or "ISI_LINK_AFFILIATE" in link or not link.startswith(("http://", "https://")):
            continue
        if not target_id and not is_schedule_due(scheduled_at):
            print(f"[WAIT] {item_id} dijadwalkan untuk {scheduled_at} WIB (belum waktunya).")
            continue
        return row
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-poster Threads (Post Utama + Reply Link Shopee).")
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Root folder repositori.",
    )
    parser.add_argument(
        "--product-id",
        default="",
        help="Opsional: paksa posting ID produk tertentu (contoh: AFF-006).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulasikan tanpa benar-benar mengirim ke Threads API.",
    )
    parser.add_argument(
        "--reply-delay",
        type=int,
        default=25,
        help="Jeda detik antara Post Utama dan Reply Link (default: 25 detik).",
    )
    args = parser.parse_args()

    csv_path = args.workspace / "01_input_sheet" / "SHOPEE_AFFILIATE_MASTER.csv"
    log_path = args.workspace / "data" / "threads_posted_log.json"

    if not csv_path.is_file():
        print(f"[ERROR] CSV tidak ditemukan: {csv_path}")
        return 1

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    log_data = load_posted_log(log_path)
    posted_ids = set(log_data.get("posted", {}).keys())

    target_id = args.product_id.strip() or None
    product = pick_next_product(rows, posted_ids, target_id)
    if not product:
        print("[INFO] Tidak ada produk READY baru yang belum diposting ke Threads.")
        return 0

    item_id = product["id"].strip()
    post_text = product["threads_post_utama"].strip()
    link = product["link_shopee_affiliate"].strip()
    reply_text = product["threads_reply_link"].replace("{link}", link).strip()

    # Pengaman wajib: Post Utama TIDAK BOLEH mengandung URL
    if re.search(r"https?://|s\.shopee\.co\.id|shopee\.co\.id", post_text, re.IGNORECASE):
        print(f"[BLOCKED] {item_id}: threads_post_utama mengandung URL. Dibatalkan demi keamanan akun.")
        return 1

    print(f"Produk terpilih: {item_id} - {product['nama_produk'].strip()}")
    print("\n--- POST UTAMA (TANPA LINK) ---")
    print(post_text)
    print("\n--- REPLY KOMENTAR 1 (LINK SHOPEE) ---")
    print(reply_text)

    if args.dry_run:
        print("\n[DRY-RUN] Simulasi selesai. Tidak ada yang dikirim ke Threads.")
        return 0

    user_id = os.environ.get("THREADS_USER_ID", "").strip() or "me"
    access_token = os.environ.get("THREADS_ACCESS_TOKEN", "").strip()
    if not access_token:
        print(
            "\n[SETUP BELUM LENGKAP] THREADS_ACCESS_TOKEN belum diisi di GitHub Secrets.\n"
            "Tambahkan secret tersebut di: GitHub Repo -> Settings -> Secrets and variables -> Actions."
        )
        return 1

    print("\n1/2 Mengirim Post Utama ke Threads...")
    main_post_id = publish_text_post(user_id, access_token, post_text)
    print(f"[OK] Post Utama tayang! ID: {main_post_id}")

    print(f"Menunggu {args.reply_delay} detik sebelum mengirim Reply Link...")
    time.sleep(max(5, args.reply_delay))

    print("2/2 Mengirim Reply Komentar Pertama (Link Shopee)...")
    reply_post_id = publish_text_post(user_id, access_token, reply_text, reply_to_id=main_post_id)
    print(f"[OK] Reply Link tayang! ID: {reply_post_id}")

    log_data.setdefault("posted", {})[item_id] = {
        "nama_produk": product["nama_produk"].strip(),
        "main_post_id": main_post_id,
        "reply_post_id": reply_post_id,
        "posted_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    save_posted_log(log_path, log_data)
    print(f"[LOG] Tersimpan di {log_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

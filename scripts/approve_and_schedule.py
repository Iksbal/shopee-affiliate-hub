#!/usr/bin/env python3
"""
Approve & Schedule Handler (03_PROJECT_AFFILIATE_AUTOMATION)
------------------------------------------------------------
Memperbarui status Approval, jadwal tayang (WIB), dan/atau URL foto produk
untuk sebuah ID di 01_input_sheet/SHOPEE_AFFILIATE_MASTER.csv.
Dipicu dari tombol Approve / Jadwalkan / Tolak di Dashboard Web melalui GitHub Actions.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path


def notify_telegram(message: str) -> None:
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not bot_token or not chat_id:
        return
    payload = urllib.parse.urlencode({"chat_id": chat_id, "text": message}).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data=payload,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20):
            print("[TELEGRAM] Konfirmasi terkirim.")
    except Exception as exc:
        print(f"[WARN] Gagal mengirim konfirmasi Telegram: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Approve, jadwalkan, atau tolak produk di Master CSV.")
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--decision", choices=["READY", "REJECTED", "PENDING_APPROVAL", "PUBLISHED"], required=True)
    parser.add_argument("--scheduled-at", default="")
    parser.add_argument("--image-url", default="")
    parser.add_argument("--shopee-link", default="")
    args = parser.parse_args()

    csv_path = args.workspace / "01_input_sheet" / "SHOPEE_AFFILIATE_MASTER.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if "scheduled_at" not in fieldnames:
        fieldnames.append("scheduled_at")

    target = args.product_id.strip().upper()
    updated_row = None
    for r in rows:
        for k in fieldnames:
            r.setdefault(k, "")
        if r.get("id", "").strip().upper() == target:
            r["status"] = args.decision
            if args.scheduled_at.strip():
                r["scheduled_at"] = args.scheduled_at.strip()
            if args.image_url.strip():
                r["link_gambar_produk"] = args.image_url.strip()
            if args.shopee_link.strip():
                r["link_shopee_affiliate"] = args.shopee_link.strip()
            updated_row = r
            break

    if not updated_row:
        print(f"[ERROR] Produk {target} tidak ditemukan di CSV.")
        return 1

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(
        f"[OK] {target} ({updated_row['nama_produk']}) -> status={updated_row['status']}, "
        f"scheduled_at='{updated_row['scheduled_at']}'"
    )
    notify_telegram(
        f"UPDATE ANTREAN ({target})\n"
        f"Produk: {updated_row['nama_produk']}\n"
        f"Status: {updated_row['status']}\n"
        f"Jadwal: {updated_row['scheduled_at'] or 'Slot otomatis berikutnya'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

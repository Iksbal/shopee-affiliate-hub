#!/usr/bin/env python3
"""
Shopee Affiliate Automation Engine (03_PROJECT_AFFILIATE_AUTOMATION)
--------------------------------------------------------------------
Memproses SHOPEE_AFFILIATE_MASTER.csv menjadi:
1. Utas Threads siap posting (Post Utama tanpa link + Reply Komentar 1 berisi link Shopee)
2. Gambar Pin Pinterest 2:3 (1000x1500 px) bergaya editorial bersih (Anti-Slop UI & Hallmark)
   + file teks judul/deskripsi SEO
3. File RSS Feed XML (pinterest_rss_feed.xml) & Bulk CSV (pinterest_bulk_upload.csv)
   untuk Auto-Publish Pinterest tanpa mendaftar Pinterest Developer API.
   (Hanya memasukkan baris berstatus READY dengan link Shopee asli agar link placeholder
   tidak pernah ter-publish otomatis ke Pinterest.)
4. Dashboard Web Pemantauan (docs/index.html) untuk GitHub Pages agar pengguna dapat
   memantau status, menyalin konten Threads/Pinterest, dan menyalin URL RSS dari browser.

Dilengkapi:
- Filter Halal & Thoyib wajib (kolom filter_halal_verified == YA)
- Anti-Slop Linter otomatis (memblokir em-dash, buzzword AI, dan link di Post Utama Threads)
- Integrasi opsional Google Drive CLI (--pull-drive / --upload-drive)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import email.utils
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageFont, ImageOps

# ==============================================================================
# KONFIGURASI FOLDER GOOGLE DRIVE & GITHUB PAGES RESMI
# ==============================================================================
DRIVE_FOLDERS = {
    "root": "1IU0ulPc0OinSpRbMx8lGn7SpFot0g5Rz",
    "01_input_sheet": "1gz1AEjGH8upzF7yRcpPTrs1w8rhfSOtW",
    "02_output_threads": "13zTz8j1c8K6PAuGCUYkFQqoDRUQxWyfT",
    "03_output_pinterest_pins": "13gsgVrETpIxsb3fCXKIeiOa2w8B4Xktc",
    "04_rss_dan_scheduler": "1HCkRsAY1XxURIxdejgFwUIwVxD6LhG-0",
    "scripts": "1AAOHM0DI9Hg598K7D33LkzQ_tIS2FT_F",
}

DEFAULT_SITE_URL = "https://iksbal.github.io/shopee-affiliate-hub"
DEFAULT_MEDIA_URL = f"{DEFAULT_SITE_URL}/pins"
DEFAULT_REPO_CSV_URL = "https://github.com/Iksbal/shopee-affiliate-hub/edit/main/01_input_sheet/SHOPEE_AFFILIATE_MASTER.csv"
DEFAULT_ACTIONS_URL = "https://github.com/Iksbal/shopee-affiliate-hub/actions"

# ==============================================================================
# PALET WARNA EDITORIAL (HALLMARK + ANTI-SLOP UI: NO BLUE-PURPLE GRADIENT, NO NEON)
# ==============================================================================
PIN_PALETTES: Dict[str, Dict[str, str]] = {
    "warm_paper": {
        "bg": "#F6F1E7",
        "surface": "#EFE7D8",
        "ink": "#1F1D1A",
        "muted": "#5E584F",
        "accent": "#8C4A27",
        "rule": "#D5C9B6",
    },
    "sage_editorial": {
        "bg": "#F2F4EE",
        "surface": "#E3E8DC",
        "ink": "#1B241E",
        "muted": "#4F5D53",
        "accent": "#3A5A40",
        "rule": "#C8D2C0",
    },
    "espresso_linen": {
        "bg": "#F5F2EC",
        "surface": "#E9E3D7",
        "ink": "#221C17",
        "muted": "#61564B",
        "accent": "#5C3D2E",
        "rule": "#D4C9B8",
    },
    "terracotta_sand": {
        "bg": "#F8F3EC",
        "surface": "#EFE4D6",
        "ink": "#261E19",
        "muted": "#6A5A4E",
        "accent": "#A44A3F",
        "rule": "#DECBB8",
    },
    "slate_ivory": {
        "bg": "#F4F5F6",
        "surface": "#E6E9EC",
        "ink": "#1B2026",
        "muted": "#535D68",
        "accent": "#2E4756",
        "rule": "#CCD3DA",
    },
}

# ==============================================================================
# ANTI-SLOP LINTER RULES (stop-slop + no-ai-slop + antislop-copywriting)
# ==============================================================================
BANNED_SLOP_PHRASES = [
    "—",
    "--",
    "game-changer",
    "game changer",
    "revolusioner",
    "transformative",
    "elevate",
    "unlock",
    "delve",
    "seamless",
    "cutting-edge",
    "di era digital",
    "tak bisa dipungkiri",
    "tidak bisa dipungkiri",
    "bukan sekadar",
    "mari kita selami",
    "tanpa basa-basi",
    "kesimpulannya",
    "dijamin 100%",
    "paling laris nomor 1",
]

EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F900-\U0001F9FF"
    "\U00002600-\U000027BF"
    "]+",
    flags=re.UNICODE,
)


def find_font_path(candidates: List[str]) -> Optional[str]:
    """Cari file font TTF yang tersedia di sistem Linux/macOS/Windows."""
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


SERIF_BOLD = find_font_path([
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "C:/Windows/Fonts/georgiab.ttf",
])
SERIF_REGULAR = find_font_path([
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "C:/Windows/Fonts/georgia.ttf",
])
SANS_REGULAR = find_font_path([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
])
SANS_BOLD = find_font_path([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
])


def load_font(path: Optional[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path:
        return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def format_rupiah_range(raw: str) -> str:
    """Format '85000-145000' menjadi 'Rp 85.000 - Rp 145.000'."""
    parts = [p.strip() for p in raw.split("-") if p.strip()]
    formatted = []
    for p in parts:
        digits = re.sub(r"[^\d]", "", p)
        if digits:
            val = int(digits)
            formatted.append(f"Rp {val:,}".replace(",", "."))
    if len(formatted) == 2:
        return f"{formatted[0]} - {formatted[1]}"
    if len(formatted) == 1:
        return formatted[0]
    return raw


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60]


def is_placeholder_link(link: str) -> bool:
    clean = link.strip()
    return (not clean) or ("ISI_LINK_AFFILIATE" in clean) or (not clean.startswith(("http://", "https://")))


def lint_row(row: Dict[str, str]) -> Tuple[List[str], List[str]]:
    """
    Validasi baris produk terhadap aturan Halal, Anti-Slop, dan keamanan Threads.
    Mengembalikan (errors, warnings).
    """
    errors: List[str] = []
    warnings: List[str] = []

    if row.get("filter_halal_verified", "").strip().upper() != "YA":
        errors.append("Kolom filter_halal_verified harus bernilai 'YA'.")

    post_utama = row.get("threads_post_utama", "")
    reply_link = row.get("threads_reply_link", "")
    pin_title = row.get("pinterest_judul_seo", "")
    pin_desc = row.get("pinterest_deskripsi_seo", "")
    link = row.get("link_shopee_affiliate", "").strip()

    if re.search(r"https?://|s\.shopee\.co\.id|shopee\.co\.id", post_utama, re.IGNORECASE):
        errors.append("threads_post_utama mengandung URL/link. Pindahkan semua link ke threads_reply_link.")

    if is_placeholder_link(link):
        warnings.append("link_shopee_affiliate masih berupa placeholder. Ganti dengan link s.shopee.co.id asli sebelum publish.")

    fields_to_check = {
        "threads_post_utama": post_utama,
        "threads_reply_link": reply_link,
        "pinterest_judul_seo": pin_title,
        "pinterest_deskripsi_seo": pin_desc,
    }
    for field_name, text in fields_to_check.items():
        lowered = text.lower()
        for phrase in BANNED_SLOP_PHRASES:
            if phrase in lowered:
                errors.append(f"Anti-Slop violation di {field_name}: ditemukan frasa terlarang '{phrase}'.")
        if EMOJI_PATTERN.search(text):
            warnings.append(f"Ditemukan emoji dekoratif di {field_name}. Pertimbangkan menghapusnya sesuai aturan Anti-Slop.")

    if len(pin_title) > 100:
        warnings.append(f"pinterest_judul_seo melebihi 100 karakter ({len(pin_title)} karakter).")
    if len(pin_desc) > 500:
        warnings.append(f"pinterest_deskripsi_seo melebihi 500 karakter ({len(pin_desc)} karakter).")

    return errors, warnings


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> List[str]:
    """Bungkus teks berdasarkan lebar piksel aktual."""
    words = text.split()
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def load_product_image(source: str) -> Optional[Image.Image]:
    """Muat gambar produk dari path lokal atau URL HTTP/HTTPS jika tersedia."""
    source = source.strip()
    if not source:
        return None
    try:
        if source.startswith(("http://", "https://")):
            req = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            return Image.open(io.BytesIO(data)).convert("RGB")
        if os.path.isfile(source):
            return Image.open(source).convert("RGB")
    except Exception as exc:
        print(f"  [WARN] Gagal memuat gambar '{source}': {exc}")
    return None


def generate_pinterest_pin(row: Dict[str, str], output_path: Path) -> None:
    """
    Buat gambar Pin Pinterest rasio 2:3 (1000x1500 px) dengan desain editorial bersih.
    """
    width, height = 1000, 1500
    margin_x = 72
    content_w = width - (margin_x * 2)

    palette_name = row.get("tema_warna_pin", "warm_paper").strip()
    pal = PIN_PALETTES.get(palette_name, PIN_PALETTES["warm_paper"])

    img = Image.new("RGB", (width, height), pal["bg"])
    draw = ImageDraw.Draw(img)

    font_meta_bold = load_font(SANS_BOLD, 25)
    font_title = load_font(SERIF_BOLD, 52)
    font_body = load_font(SANS_REGULAR, 29)
    font_price = load_font(SERIF_BOLD, 34)
    font_brand = load_font(SANS_REGULAR, 24)

    kategori = row.get("kategori", "Rekomendasi Produk").strip()
    headline = row.get("nama_produk", "").strip()
    price_text = f"Kisaran {format_rupiah_range(row.get('kisaran_harga_rp', ''))}"

    product_img = load_product_image(row.get("link_gambar_produk", ""))
    if product_img is not None:
        # Layout High-CTR Pinterest: 71% foto produk penuh di atas + blok editorial bersih di bawah
        photo_h = 1050
        fitted = ImageOps.fit(product_img, (width, photo_h), method=Image.Resampling.LANCZOS)
        img.paste(fitted, (0, 0))
        draw.line([(0, photo_h), (width, photo_h)], fill=pal["rule"], width=3)

        y = photo_h + 44
        draw.text((margin_x, y), kategori, font=font_meta_bold, fill=pal["accent"])
        y += 44

        title_lines = wrap_text(draw, headline, font_title, content_w)[:2]
        for line in title_lines:
            draw.text((margin_x, y), line, font=font_title, fill=pal["ink"])
            y += 64

        # Harga & info ditaruh di kiri bawah (pojok kanan bawah dibiarkan lega dari ikon Pinterest)
        footer_y = height - 118
        draw.line([(margin_x, footer_y - 24), (width - margin_x, footer_y - 24)], fill=pal["rule"], width=2)
        draw.text((margin_x, footer_y), price_text, font=font_price, fill=pal["ink"])
        draw.text((margin_x, footer_y + 46), "Pilih Rapi  |  Cek tautan produk di Pin ini", font=font_brand, fill=pal["muted"])
    else:
        # Layout Editorial Tipografi bersih (tanpa teks internal/placeholder)
        y = 84
        draw.text((margin_x, y), kategori, font=font_meta_bold, fill=pal["accent"])
        y += 46
        draw.line([(margin_x, y), (width - margin_x, y)], fill=pal["rule"], width=2)

        y += 52
        title_lines = wrap_text(draw, headline, load_font(SERIF_BOLD, 60), content_w)[:3]
        for line in title_lines:
            draw.text((margin_x, y), line, font=load_font(SERIF_BOLD, 60), fill=pal["ink"])
            y += 74

        y += 44
        card_top = y
        card_h = 560
        draw.rectangle((margin_x, card_top, width - margin_x, card_top + card_h), fill=pal["surface"], outline=pal["rule"], width=2)

        inner_x = margin_x + 54
        inner_w = content_w - 108
        inner_y = card_top + 68
        angle = row.get("angle_konten", "").strip()
        angle_font = load_font(SERIF_REGULAR, 46)
        for line in wrap_text(draw, angle, angle_font, inner_w)[:4]:
            draw.text((inner_x, inner_y), line, font=angle_font, fill=pal["ink"])
            inner_y += 62

        inner_y += 30
        draw.line([(inner_x, inner_y), (inner_x + 110, inner_y)], fill=pal["accent"], width=3)
        inner_y += 36

        desc_short = row.get("pinterest_deskripsi_seo", "").split("#")[0].strip()
        for line in wrap_text(draw, desc_short, font_body, inner_w)[:3]:
            draw.text((inner_x, inner_y), line, font=font_body, fill=pal["muted"])
            inner_y += 42

        footer_y = height - 134
        draw.line([(margin_x, footer_y - 24), (width - margin_x, footer_y - 24)], fill=pal["rule"], width=2)
        draw.text((margin_x, footer_y), price_text, font=font_price, fill=pal["ink"])
        draw.text((margin_x, footer_y + 48), "Pilih Rapi  |  Cek tautan produk di Pin ini", font=font_brand, fill=pal["muted"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)


def write_threads_output(row: Dict[str, str], out_dir: Path) -> Path:
    """Simpan satu file Markdown bersih siap copy-paste per produk untuk Threads."""
    out_dir.mkdir(parents=True, exist_ok=True)
    item_id = row["id"].strip()
    slug = slugify(row["nama_produk"])
    file_path = out_dir / f"{item_id}_{slug}_threads.md"

    link = row.get("link_shopee_affiliate", "").strip()
    reply_text = row.get("threads_reply_link", "").replace("{link}", link).strip()
    post_text = row.get("threads_post_utama", "").strip()

    content = f"""# {item_id} - {row['nama_produk'].strip()}

- Kategori: {row['kategori'].strip()}
- Kisaran harga: {format_rupiah_range(row['kisaran_harga_rp'])}
- Keyword Shopee Affiliate: `{row['keyword_shopee_affiliate'].strip()}`
- Status Halal & Thoyib: Terverifikasi ({row['filter_halal_verified'].strip()})

## 1. Post Utama Threads (Tanpa Link - Aman Algoritma)

```text
{post_text}
```

## 2. Reply Komentar Pertama (Tempel Segera Setelah Post Tayang)

```text
{reply_text}
```
"""
    file_path.write_text(content, encoding="utf-8")
    return file_path


def write_pinterest_seo_text(row: Dict[str, str], pin_filename: str, out_dir: Path) -> Path:
    """Simpan teks judul, deskripsi SEO, board, dan link tujuan untuk setiap Pin."""
    out_dir.mkdir(parents=True, exist_ok=True)
    item_id = row["id"].strip()
    slug = slugify(row["nama_produk"])
    file_path = out_dir / f"{item_id}_{slug}_pinterest_seo.txt"

    content = (
        f"ID Produk       : {item_id}\n"
        f"File Gambar Pin : {pin_filename}\n"
        f"Board Pinterest : {row.get('pinterest_board', '').strip()}\n"
        f"Judul SEO       : {row.get('pinterest_judul_seo', '').strip()}\n"
        f"Link Tujuan     : {row.get('link_shopee_affiliate', '').strip()}\n\n"
        f"Deskripsi SEO:\n{row.get('pinterest_deskripsi_seo', '').strip()}\n"
    )
    file_path.write_text(content, encoding="utf-8")
    return file_path


def generate_rss_feed(
    items: List[Dict[str, str]],
    out_path: Path,
    base_media_url: str,
    site_url: str,
    channel_title: str,
) -> None:
    """
    Buat file RSS 2.0 valid dengan namespace media:content & enclosure
    yang kompatibel dengan Pinterest Auto-Publish from RSS Feed (tanpa API Developer).
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rss = ET.Element(
        "rss",
        attrib={
            "version": "2.0",
            "xmlns:media": "http://search.yahoo.com/mrss/",
            "xmlns:atom": "http://www.w3.org/2005/Atom",
        },
    )
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = channel_title
    ET.SubElement(channel, "link").text = site_url
    ET.SubElement(channel, "description").text = (
        "Kurasi produk halal, fungsional, dan estetik untuk meja kerja, rumah, buku original, dan perlengkapan ibadah."
    )
    ET.SubElement(channel, "language").text = "id-ID"
    now_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    ET.SubElement(channel, "lastBuildDate").text = now_rfc

    atom_link = ET.SubElement(
        channel,
        "atom:link",
        attrib={
            "href": f"{site_url.rstrip('/')}/pinterest_rss_feed.xml",
            "rel": "self",
            "type": "application/rss+xml",
        },
    )
    _ = atom_link

    base_clean = base_media_url.rstrip("/")
    start_time = dt.datetime.now(dt.timezone.utc)

    for idx, entry in enumerate(items):
        item_el = ET.SubElement(channel, "item")
        ET.SubElement(item_el, "title").text = entry["title"]
        ET.SubElement(item_el, "link").text = entry["link"]
        guid = ET.SubElement(item_el, "guid", attrib={"isPermaLink": "false"})
        guid.text = f"shopee-aff-{entry['id'].lower()}"

        pub_dt = start_time - dt.timedelta(hours=idx * 4)
        ET.SubElement(item_el, "pubDate").text = email.utils.format_datetime(pub_dt)

        media_url = f"{base_clean}/{entry['pin_filename']}"
        desc_html = (
            f'<p><img src="{html.escape(media_url)}" alt="{html.escape(entry["title"])}" /></p>'
            f"<p>{html.escape(entry['description'])}</p>"
        )
        ET.SubElement(item_el, "description").text = desc_html
        ET.SubElement(
            item_el,
            "enclosure",
            attrib={"url": media_url, "type": "image/png", "length": str(entry["file_size"])},
        )
        ET.SubElement(
            item_el,
            "media:content",
            attrib={
                "url": media_url,
                "medium": "image",
                "type": "image/png",
                "width": "1000",
                "height": "1500",
            },
        )
        ET.SubElement(item_el, "category").text = entry["board"]

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    tree.write(out_path, encoding="utf-8", xml_declaration=True)


def generate_pinterest_bulk_csv(
    items: List[Dict[str, str]],
    out_path: Path,
    base_media_url: str,
    pins_per_day: int = 2,
) -> None:
    """Buat file Bulk Upload CSV sesuai standar Pinterest Bulk Create / scheduler gratis."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    base_clean = base_media_url.rstrip("/")
    schedule_start = dt.datetime.now(dt.timezone.utc).replace(hour=2, minute=0, second=0, microsecond=0) + dt.timedelta(days=1)

    fieldnames = [
        "Title",
        "Media URL",
        "Pinterest board",
        "Thumbnail",
        "Description",
        "Link",
        "Publish date",
        "Keywords",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for idx, entry in enumerate(items):
            day_offset = idx // max(1, pins_per_day)
            slot_in_day = idx % max(1, pins_per_day)
            pub_dt = schedule_start + dt.timedelta(days=day_offset, hours=slot_in_day * 6)
            media_url = f"{base_clean}/{entry['pin_filename']}"
            writer.writerow(
                {
                    "Title": entry["title"][:100],
                    "Media URL": media_url,
                    "Pinterest board": entry["board"],
                    "Thumbnail": "",
                    "Description": entry["description"][:500],
                    "Link": entry["link"],
                    "Publish date": pub_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                    "Keywords": entry["keywords"],
                }
            )


def generate_dashboard_site(
    all_records: List[Dict[str, object]],
    rss_count: int,
    docs_dir: Path,
    site_url: str,
    repo_csv_url: str,
    actions_url: str,
) -> None:
    """
    Bangun halaman dashboard web statis (docs/index.html) untuk GitHub Pages.
    Mematuhi Hallmark & Anti-Slop UI:
    - Seluruh warna dan font melalui token CSS :root
    - Palet kertas hangat editorial, tanpa gradient biru-ungu dan tanpa emoji dekoratif
    - Angka nyata dari CSV, tanpa angka rekaan
    - Kontrol interaktif nyata: filter status, pencarian, dan tombol salin 1 klik
    """
    docs_dir.mkdir(parents=True, exist_ok=True)
    wib_tz = dt.timezone(dt.timedelta(hours=7))
    now_wib = dt.datetime.now(wib_tz).strftime("%d %b %Y, %H:%M WIB")

    total_count = len(all_records)
    ready_count = sum(1 for r in all_records if r["status"] == "READY" and not r["is_placeholder"])
    needs_link_count = sum(1 for r in all_records if r["status"] == "NEEDS_LINK" or r["is_placeholder"])
    published_count = sum(1 for r in all_records if r["status"] == "PUBLISHED")

    rss_url = f"{site_url.rstrip('/')}/pinterest_rss_feed.xml"
    bulk_csv_url = f"{site_url.rstrip('/')}/pinterest_bulk_upload.csv"
    records_json = json.dumps(all_records, ensure_ascii=False)

    html_content = f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="p:domain_verify" content="8bafc77fc3d9bbe5bfee0edecee8c184"/>
  <title>Dashboard Shopee Affiliate Hub</title>
  <style>
    /* hallmark: editorial-dashboard | warm-paper palette | zero-api rss hub */
    :root {{
      --bg: #F6F1E7;
      --surface: #EFE7D8;
      --surface-strong: #FFFFFF;
      --ink: #1F1D1A;
      --muted: #5E584F;
      --accent: #8C4A27;
      --accent-ink: #FFFFFF;
      --ok: #2D5A3D;
      --ok-bg: #E4EFE7;
      --warn: #8A5314;
      --warn-bg: #F6E9D5;
      --rule: #D5C9B6;
      --font-serif: Georgia, "Liberation Serif", serif;
      --font-sans: system-ui, -apple-system, "Segoe UI", "Liberation Sans", sans-serif;
      --radius-sm: 6px;
      --radius-md: 10px;
      --max-w: 1180px;
    }}

    *, *::before, *::after {{
      box-sizing: border-box;
    }}

    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-sans);
      font-size: 16px;
      line-height: 1.55;
      overflow-x: clip;
    }}

    a {{
      color: var(--accent);
      text-decoration: underline;
      text-underline-offset: 3px;
    }}

    button:focus-visible,
    a:focus-visible,
    input:focus-visible {{
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }}

    .wrap {{
      max-width: var(--max-w);
      margin: 0 auto;
      padding: 28px 20px 64px;
    }}

    header {{
      border-bottom: 1px solid var(--rule);
      padding-bottom: 24px;
      margin-bottom: 28px;
    }}

    .top-bar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      margin-bottom: 14px;
    }}

    .brand {{
      font-weight: 700;
      color: var(--accent);
      font-size: 15px;
    }}

    .updated {{
      color: var(--muted);
      font-size: 14px;
    }}

    h1 {{
      font-family: var(--font-serif);
      font-size: clamp(28px, 4vw, 42px);
      line-height: 1.18;
      margin: 0 0 10px;
      font-weight: 700;
      overflow-wrap: break-word;
      min-width: 0;
    }}

    .lead {{
      margin: 0 0 20px;
      color: var(--muted);
      max-width: 68ch;
    }}

    .action-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }}

    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 42px;
      padding: 9px 16px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--rule);
      background: var(--surface-strong);
      color: var(--ink);
      font-family: var(--font-sans);
      font-size: 14px;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      transition: background-color 120ms ease, border-color 120ms ease;
    }}

    .btn:hover {{
      border-color: var(--accent);
      background: var(--surface);
    }}

    .btn-primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: var(--accent-ink);
    }}

    .btn-primary:hover {{
      background: #733B1E;
      border-color: #733B1E;
    }}

    .btn-sm {{
      min-height: 36px;
      padding: 6px 12px;
      font-size: 13px;
    }}

    .summary-strip {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 14px;
      margin-bottom: 24px;
    }}

    .metric {{
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      padding: 16px 18px;
    }}

    .metric-label {{
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 4px;
    }}

    .metric-val {{
      font-family: var(--font-serif);
      font-size: 30px;
      font-weight: 700;
      line-height: 1.1;
    }}

    .rss-box {{
      background: var(--surface-strong);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      padding: 18px 20px;
      margin-bottom: 28px;
    }}

    .rss-box h2 {{
      font-family: var(--font-serif);
      font-size: 20px;
      margin: 0 0 8px;
    }}

    .rss-url-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-top: 10px;
    }}

    .rss-code {{
      flex: 1 1 320px;
      padding: 10px 12px;
      background: var(--bg);
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      font-family: ui-monospace, "Liberation Mono", monospace;
      font-size: 13px;
      color: var(--ink);
      overflow-x: auto;
    }}

    .notice {{
      margin-top: 12px;
      font-size: 14px;
      color: var(--muted);
    }}

    .controls {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 20px;
    }}

    .filter-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}

    .filter-btn {{
      min-height: 38px;
      padding: 7px 14px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--rule);
      background: var(--surface-strong);
      color: var(--ink);
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
    }}

    .filter-btn.active {{
      background: var(--ink);
      border-color: var(--ink);
      color: var(--bg);
    }}

    .search-input {{
      min-height: 38px;
      min-width: 240px;
      padding: 7px 12px;
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      background: var(--surface-strong);
      color: var(--ink);
      font-size: 14px;
    }}

    .product-list {{
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}

    .product-item {{
      display: grid;
      grid-template-columns: 220px minmax(0, 1fr);
      gap: 22px;
      background: var(--surface-strong);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      padding: 20px;
    }}

    .pin-col img {{
      width: 100%;
      height: auto;
      aspect-ratio: 2 / 3;
      object-fit: cover;
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      display: block;
      background: var(--surface);
    }}

    .pin-actions {{
      margin-top: 10px;
      display: flex;
      gap: 8px;
    }}

    .item-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 10px;
      margin-bottom: 8px;
    }}

    .item-title {{
      font-family: var(--font-serif);
      font-size: 22px;
      margin: 0;
      line-height: 1.25;
      overflow-wrap: break-word;
      min-width: 0;
    }}

    .status-tag {{
      display: inline-block;
      padding: 3px 10px;
      border-radius: var(--radius-sm);
      font-size: 13px;
      font-weight: 600;
    }}

    .status-ready {{
      background: var(--ok-bg);
      color: var(--ok);
    }}

    .status-needs {{
      background: var(--warn-bg);
      color: var(--warn);
    }}

    .status-pub {{
      background: var(--surface);
      color: var(--muted);
    }}

    .meta-line {{
      font-size: 14px;
      color: var(--muted);
      margin-bottom: 14px;
    }}

    .copy-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 14px;
    }}

    .copy-block {{
      background: var(--bg);
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
    }}

    .copy-label {{
      font-size: 13px;
      font-weight: 700;
      color: var(--accent);
      margin-bottom: 6px;
    }}

    .copy-text {{
      margin: 0;
      font-size: 14px;
      white-space: pre-wrap;
      word-break: break-word;
      color: var(--ink);
    }}

    .empty-state {{
      padding: 36px 20px;
      text-align: center;
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      color: var(--muted);
    }}

    @media (max-width: 760px) {{
      .product-item {{
        grid-template-columns: minmax(0, 1fr);
      }}
      .pin-col {{
        max-width: 240px;
      }}
    }}

    @media (prefers-reduced-motion: reduce) {{
      * {{
        transition: none !important;
      }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="top-bar">
        <span class="brand">03_PROJECT_AFFILIATE_AUTOMATION</span>
        <span class="updated">Diperbarui: {html.escape(now_wib)}</span>
      </div>
      <h1>Dashboard Shopee Affiliate Hub</h1>
      <p class="lead">Pantau antrean konten Threads dan Pinterest Auto-Publish RSS dalam satu layar. Semua produk melalui verifikasi Halal dan filter Anti-Slop.</p>
      <div class="action-row">
        <a class="btn btn-primary" href="{html.escape(repo_csv_url)}" target="_blank" rel="noopener">Edit Master CSV di GitHub</a>
        <a class="btn" href="{html.escape(actions_url)}" target="_blank" rel="noopener">Buka Log GitHub Actions</a>
        <a class="btn" href="{html.escape(bulk_csv_url)}" download>Unduh Pinterest Bulk CSV</a>
      </div>
    </header>

    <section class="summary-strip" aria-label="Ringkasan status produk">
      <div class="metric">
        <div class="metric-label">Total produk di CSV</div>
        <div class="metric-val">{total_count}</div>
      </div>
      <div class="metric">
        <div class="metric-label">Siap tayang (READY)</div>
        <div class="metric-val">{ready_count}</div>
      </div>
      <div class="metric">
        <div class="metric-label">Menunggu link Shopee</div>
        <div class="metric-val">{needs_link_count}</div>
      </div>
      <div class="metric">
        <div class="metric-label">Aktif di RSS Pinterest</div>
        <div class="metric-val">{rss_count}</div>
      </div>
    </section>

    <section class="rss-box" aria-label="Tautan RSS Pinterest">
      <h2>URL Auto-Publish RSS Pinterest (Tanpa API)</h2>
      <div class="rss-url-row">
        <code class="rss-code" id="rssUrl">{html.escape(rss_url)}</code>
        <button class="btn btn-primary btn-sm" type="button" data-copy-target="rssUrl">Salin URL RSS</button>
        <a class="btn btn-sm" href="{html.escape(rss_url)}" target="_blank" rel="noopener">Buka XML</a>
      </div>
      <p class="notice">Tempel URL di atas ke Pinterest Business &gt; Settings &gt; Bulk create Pins / Auto-publish. Hanya produk berstatus <strong>READY</strong> dengan link Shopee asli yang masuk ke RSS agar link placeholder tidak pernah ter-publish otomatis.</p>
    </section>

    <section aria-label="Daftar produk affiliate">
      <div class="controls">
        <div class="filter-group" role="tablist" aria-label="Filter status">
          <button class="filter-btn active" type="button" data-filter="ALL">Semua ({total_count})</button>
          <button class="filter-btn" type="button" data-filter="READY">Siap tayang ({ready_count})</button>
          <button class="filter-btn" type="button" data-filter="NEEDS_LINK">Butuh link ({needs_link_count})</button>
          <button class="filter-btn" type="button" data-filter="PUBLISHED">Sudah tayang ({published_count})</button>
        </div>
        <input class="search-input" id="searchInput" type="search" placeholder="Cari produk, board, atau keyword..." aria-label="Cari produk">
      </div>
      <div class="product-list" id="productList"></div>
    </section>
  </div>

  <script>
    const RECORDS = {records_json};
    let activeFilter = "ALL";
    let searchQuery = "";

    function escapeHtml(str) {{
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function statusMeta(item) {{
      if (item.status === "PUBLISHED") return {{ cls: "status-pub", text: "Sudah tayang", bucket: "PUBLISHED" }};
      if (item.status === "READY" && !item.is_placeholder) return {{ cls: "status-ready", text: "Siap tayang", bucket: "READY" }};
      return {{ cls: "status-needs", text: "Butuh link Shopee", bucket: "NEEDS_LINK" }};
    }}

    async function copyText(text, btn) {{
      try {{
        await navigator.clipboard.writeText(text);
        const orig = btn.textContent;
        btn.textContent = "Tersalin";
        setTimeout(() => {{ btn.textContent = orig; }}, 1400);
      }} catch (_) {{
        btn.textContent = "Gagal menyalin";
      }}
    }}

    function render() {{
      const list = document.getElementById("productList");
      const q = searchQuery.trim().toLowerCase();
      const filtered = RECORDS.filter((item) => {{
        const st = statusMeta(item).bucket;
        if (activeFilter !== "ALL" && st !== activeFilter) return false;
        if (!q) return true;
        const hay = [item.id, item.nama_produk, item.kategori, item.pinterest_board, item.keyword_shopee_affiliate].join(" ").toLowerCase();
        return hay.includes(q);
      }});

      if (!filtered.length) {{
        list.innerHTML = '<div class="empty-state">Tidak ada produk yang cocok dengan filter ini. Ubah filter atau isi link Shopee di Master CSV.</div>';
        return;
      }}

      list.innerHTML = filtered.map((item, idx) => {{
        const st = statusMeta(item);
        const pinUrl = "pins/" + encodeURIComponent(item.pin_filename);
        const seoCombined = item.pinterest_judul_seo + "\\n\\n" + item.pinterest_deskripsi_seo;
        return `
          <article class="product-item">
            <div class="pin-col">
              <img src="${{pinUrl}}" alt="${{escapeHtml(item.nama_produk)}}" width="1000" height="1500" loading="${{idx < 2 ? 'eager' : 'lazy'}}">
              <div class="pin-actions">
                <a class="btn btn-sm" href="${{pinUrl}}" target="_blank" rel="noopener">Lihat Pin Penuh</a>
              </div>
            </div>
            <div>
              <div class="item-head">
                <h2 class="item-title">${{escapeHtml(item.id)}}: ${{escapeHtml(item.nama_produk)}}</h2>
                <span class="status-tag ${{st.cls}}">${{st.text}}</span>
              </div>
              <div class="meta-line">
                ${{escapeHtml(item.kategori)}} | Kisaran ${{escapeHtml(item.harga_formatted)}} | Board: ${{escapeHtml(item.pinterest_board)}} | Keyword: <code>${{escapeHtml(item.keyword_shopee_affiliate)}}</code>
              </div>
              <div class="copy-grid">
                <div class="copy-block">
                  <div>
                    <div class="copy-label">1. Threads Post Utama (Tanpa Link)</div>
                    <p class="copy-text">${{escapeHtml(item.threads_post_utama)}}</p>
                  </div>
                  <button class="btn btn-sm" type="button" data-copy-field="post" data-id="${{escapeHtml(item.id)}}">Salin Post Utama</button>
                </div>
                <div class="copy-block">
                  <div>
                    <div class="copy-label">2. Threads Reply Komentar 1 (Link Shopee)</div>
                    <p class="copy-text">${{escapeHtml(item.threads_reply_resolved)}}</p>
                  </div>
                  <button class="btn btn-sm" type="button" data-copy-field="reply" data-id="${{escapeHtml(item.id)}}">Salin Reply Link</button>
                </div>
                <div class="copy-block">
                  <div>
                    <div class="copy-label">3. Pinterest SEO (Judul &amp; Deskripsi)</div>
                    <p class="copy-text">${{escapeHtml(seoCombined)}}</p>
                  </div>
                  <button class="btn btn-sm" type="button" data-copy-field="seo" data-id="${{escapeHtml(item.id)}}">Salin Teks Pinterest</button>
                </div>
              </div>
            </div>
          </article>
        `;
      }}).join("");

      list.querySelectorAll("button[data-copy-field]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const item = RECORDS.find((r) => r.id === btn.dataset.id);
          if (!item) return;
          if (btn.dataset.copyField === "post") copyText(item.threads_post_utama, btn);
          if (btn.dataset.copyField === "reply") copyText(item.threads_reply_resolved, btn);
          if (btn.dataset.copyField === "seo") copyText(item.pinterest_judul_seo + "\\n\\n" + item.pinterest_deskripsi_seo, btn);
        }});
      }});
    }}

    document.querySelectorAll(".filter-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeFilter = btn.dataset.filter;
        render();
      }});
    }});

    document.getElementById("searchInput").addEventListener("input", (e) => {{
      searchQuery = e.target.value;
      render();
    }});

    document.querySelectorAll("button[data-copy-target]").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        const target = document.getElementById(btn.dataset.copyTarget);
        if (target) copyText(target.textContent.trim(), btn);
      }});
    }});

    render();
  </script>
</body>
</html>
"""
    (docs_dir / "index.html").write_text(html_content, encoding="utf-8")


def generate_product_landing_page(
    row: Dict[str, str],
    pin_filename: str,
    docs_dir: Path,
    site_url: str,
) -> str:
    """
    Buat halaman produk mini di domain GitHub Pages (docs/p/<id>.html).
    Ini memenuhi syarat domain Pinterest Auto-Publish RSS dan melindungi akun dari
    blokir tautan pendek afiliasi langsung.
    """
    pages_dir = docs_dir / "p"
    pages_dir.mkdir(parents=True, exist_ok=True)

    item_id = row["id"].strip()
    slug_id = item_id.lower()
    page_url = f"{site_url.rstrip('/')}/p/{slug_id}.html"
    pin_url = f"{site_url.rstrip('/')}/pins/{pin_filename}"
    shopee_link = row.get("link_shopee_affiliate", "").strip()
    title = row.get("pinterest_judul_seo", row.get("nama_produk", "")).strip()
    desc = row.get("pinterest_deskripsi_seo", "").split("#")[0].strip()
    harga = format_rupiah_range(row.get("kisaran_harga_rp", ""))
    kategori = row.get("kategori", "").strip()

    page_html = f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="p:domain_verify" content="8bafc77fc3d9bbe5bfee0edecee8c184"/>
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(desc)}">
  <meta property="og:image" content="{html.escape(pin_url)}">
  <meta property="og:url" content="{html.escape(page_url)}">
  <meta property="og:type" content="product">
  <style>
    :root {{
      --bg: #F6F1E7;
      --surface: #FFFFFF;
      --ink: #1F1D1A;
      --muted: #5E584F;
      --accent: #8C4A27;
      --accent-ink: #FFFFFF;
      --rule: #D5C9B6;
      --font-serif: Georgia, "Liberation Serif", serif;
      --font-sans: system-ui, -apple-system, "Segoe UI", "Liberation Sans", sans-serif;
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-sans);
      line-height: 1.55;
      overflow-x: clip;
    }}
    .wrap {{
      max-width: 780px;
      margin: 0 auto;
      padding: 28px 18px 56px;
    }}
    .card {{
      display: grid;
      grid-template-columns: 260px minmax(0, 1fr);
      gap: 24px;
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: 10px;
      padding: 22px;
      align-items: start;
    }}
    .card img {{
      width: 100%;
      height: auto;
      aspect-ratio: 2 / 3;
      object-fit: cover;
      border-radius: 6px;
      border: 1px solid var(--rule);
      display: block;
    }}
    .cat {{
      font-size: 14px;
      font-weight: 700;
      color: var(--accent);
      margin-bottom: 8px;
    }}
    h1 {{
      font-family: var(--font-serif);
      font-size: 26px;
      line-height: 1.25;
      margin: 0 0 12px;
    }}
    .desc {{
      color: var(--muted);
      margin: 0 0 16px;
    }}
    .price {{
      font-family: var(--font-serif);
      font-size: 20px;
      font-weight: 700;
      margin-bottom: 20px;
    }}
    .cta {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 46px;
      padding: 10px 20px;
      border-radius: 6px;
      background: var(--accent);
      color: var(--accent-ink);
      font-weight: 700;
      text-decoration: none;
    }}
    .cta:hover {{ background: #733B1E; }}
    .cta:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
    .note {{
      margin-top: 16px;
      font-size: 13px;
      color: var(--muted);
    }}
    .back {{
      display: inline-block;
      margin-top: 18px;
      font-size: 14px;
      color: var(--accent);
    }}
    @media (max-width: 680px) {{
      .card {{ grid-template-columns: minmax(0, 1fr); }}
      .card img {{ max-width: 260px; }}
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <article class="card">
      <img src="../pins/{html.escape(pin_filename)}" alt="{html.escape(title)}" width="1000" height="1500">
      <div>
        <div class="cat">{html.escape(kategori)}</div>
        <h1>{html.escape(title)}</h1>
        <p class="desc">{html.escape(desc)}</p>
        <div class="price">Kisaran {html.escape(harga)}</div>
        <a class="cta" href="{html.escape(shopee_link)}" rel="nofollow sponsored noopener" target="_blank">Cek Produk di Shopee</a>
        <p class="note">Tautan di atas adalah tautan Shopee Affiliate resmi. Harga dan stok mengikuti toko Shopee saat ini.</p>
        <a class="back" href="../">Lihat katalog produk lainnya</a>
      </div>
    </article>
  </main>
</body>
</html>
"""
    (pages_dir / f"{slug_id}.html").write_text(page_html, encoding="utf-8")
    return page_url


def upload_file_to_drive(local_file: Path, folder_id: str) -> None:
    """Upload atau perbarui file ke Google Drive menggunakan gdrive CLI."""
    check_cmd = [
        "gdrive",
        "readonly",
        "search",
        "--parent-id",
        folder_id,
        "--name-exact",
        local_file.name,
        "--json",
    ]
    proc = subprocess.run(check_cmd, capture_output=True, text=True)
    existing_id = None
    if proc.returncode == 0 and proc.stdout.strip():
        try:
            data = json.loads(proc.stdout)
            files = data if isinstance(data, list) else data.get("files", [])
            if files:
                existing_id = files[0].get("id")
        except json.JSONDecodeError:
            pass

    if existing_id:
        cmd = ["gdrive", "mutate", "update", existing_id, str(local_file)]
    else:
        cmd = ["gdrive", "mutate", "upload", str(local_file), "--parent", folder_id]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"  [ERROR] Gagal upload {local_file.name} ke Drive: {res.stderr.strip()}")
    else:
        action = "Updated" if existing_id else "Uploaded"
        print(f"  [DRIVE] {action}: {local_file.name}")


def pull_csv_from_drive(target_csv: Path) -> None:
    """Unduh SHOPEE_AFFILIATE_MASTER.csv terbaru dari Google Drive 01_input_sheet."""
    cmd = [
        "gdrive",
        "readonly",
        "search",
        "--parent-id",
        DRIVE_FOLDERS["01_input_sheet"],
        "--name-exact",
        "SHOPEE_AFFILIATE_MASTER.csv",
        "--json",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Gagal mencari CSV di Drive: {proc.stderr.strip()}")

    data = json.loads(proc.stdout)
    files = data if isinstance(data, list) else data.get("files", [])
    if not files:
        raise FileNotFoundError("SHOPEE_AFFILIATE_MASTER.csv belum ditemukan di folder Drive 01_input_sheet.")

    file_id = files[0]["id"]
    target_csv.parent.mkdir(parents=True, exist_ok=True)
    dl = subprocess.run(
        ["gdrive", "readonly", "download", file_id, "--out", str(target_csv)],
        capture_output=True,
        text=True,
    )
    if dl.returncode != 0:
        raise RuntimeError(f"Gagal mengunduh CSV dari Drive: {dl.stderr.strip()}")
    print(f"[DRIVE] Berhasil mengunduh SHOPEE_AFFILIATE_MASTER.csv ke {target_csv}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Shopee Affiliate Automation Engine untuk Threads & Pinterest (Halal + Anti-Slop + Dashboard GitHub Pages)."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Folder root lokal proyek.",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Path kustom ke SHOPEE_AFFILIATE_MASTER.csv.",
    )
    parser.add_argument(
        "--include-placeholder-in-rss",
        action="store_true",
        help="Masukkan juga baris placeholder ke RSS XML (hanya untuk pengujian, jangan aktifkan saat produksi).",
    )
    parser.add_argument(
        "--base-media-url",
        default=DEFAULT_MEDIA_URL,
        help="URL publik tempat file PNG Pin di-host untuk RSS Feed & Bulk CSV Pinterest.",
    )
    parser.add_argument(
        "--site-url",
        default=DEFAULT_SITE_URL,
        help="URL halaman Dashboard GitHub Pages.",
    )
    parser.add_argument(
        "--channel-title",
        default="Kurasi Produk Halal, Desk Setup & Rumah Minimalis",
        help="Judul channel di dalam pinterest_rss_feed.xml.",
    )
    parser.add_argument(
        "--pull-drive",
        action="store_true",
        help="Unduh SHOPEE_AFFILIATE_MASTER.csv terbaru dari Google Drive sebelum memproses.",
    )
    parser.add_argument(
        "--upload-drive",
        action="store_true",
        help="Unggah seluruh hasil Threads, Pin Pinterest, RSS XML, dan Bulk CSV ke Google Drive.",
    )

    args = parser.parse_args()
    workspace: Path = args.workspace
    csv_path = args.csv or (workspace / "01_input_sheet" / "SHOPEE_AFFILIATE_MASTER.csv")
    threads_dir = workspace / "02_output_threads"
    pins_dir = workspace / "03_output_pinterest_pins"
    rss_dir = workspace / "04_rss_dan_scheduler"
    docs_dir = workspace / "docs"
    docs_pins_dir = docs_dir / "pins"

    if args.pull_drive:
        pull_csv_from_drive(csv_path)

    if not csv_path.is_file():
        print(f"[ERROR] File CSV tidak ditemukan: {csv_path}")
        return 1

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    rss_items: List[Dict[str, str]] = []
    threads_batch: List[Dict[str, str]] = []
    dashboard_records: List[Dict[str, object]] = []
    generated_threads_files: List[Path] = []
    generated_pin_files: List[Path] = []

    docs_pins_dir.mkdir(parents=True, exist_ok=True)
    print(f"Membaca {len(rows)} baris dari {csv_path}...\n")

    for row in rows:
        item_id = row.get("id", "").strip()
        status = row.get("status", "").strip().upper() or "NEEDS_LINK"

        errors, warnings = lint_row(row)
        for w in warnings:
            print(f"  [WARN] {item_id}: {w}")
        if errors:
            for e in errors:
                print(f"  [FAIL] {item_id}: {e}")
            print(f"[BLOCKED] {item_id} dilewati karena tidak lolos Halal/Anti-Slop Gate.\n")
            continue

        # 1. Output Threads (untuk semua baris lolos linter agar mudah dilihat & dicopy)
        threads_file = write_threads_output(row, threads_dir)
        generated_threads_files.append(threads_file)
        link = row.get("link_shopee_affiliate", "").strip()
        reply_resolved = row["threads_reply_link"].replace("{link}", link).strip()
        placeholder = is_placeholder_link(link)

        if status == "READY" and not placeholder:
            threads_batch.append(
                {
                    "id": item_id,
                    "nama_produk": row["nama_produk"].strip(),
                    "post_utama": row["threads_post_utama"].strip(),
                    "reply_pertama": reply_resolved,
                }
            )

        # 2. Output Visual Pin Pinterest 2:3 (1000x1500) + salin ke docs/pins untuk Dashboard & RSS
        slug = slugify(row["nama_produk"])
        pin_filename = f"{item_id}_{slug}_pin.png"
        pin_path = pins_dir / pin_filename
        generate_pinterest_pin(row, pin_path)
        shutil.copy2(pin_path, docs_pins_dir / pin_filename)
        seo_path = write_pinterest_seo_text(row, pin_filename, pins_dir)
        generated_pin_files.extend([pin_path, seo_path])

        # 3. Masukkan ke RSS Feed & Bulk CSV hanya jika READY + link asli (aman untuk auto-publish!)
        if (status == "READY" and not placeholder) or args.include_placeholder_in_rss:
            landing_page_url = generate_product_landing_page(row, pin_filename, docs_dir, args.site_url)
            rss_items.append(
                {
                    "id": item_id,
                    "title": row["pinterest_judul_seo"].strip(),
                    "description": row["pinterest_deskripsi_seo"].strip(),
                    "board": row.get("pinterest_board", "Rekomendasi Produk").strip(),
                    "link": landing_page_url,
                    "keywords": row.get("keyword_shopee_affiliate", "").strip(),
                    "pin_filename": pin_filename,
                    "file_size": pin_path.stat().st_size,
                }
            )

        dashboard_records.append(
            {
                "id": item_id,
                "status": status,
                "is_placeholder": placeholder,
                "has_real_photo": bool(row.get("link_gambar_produk", "").strip()),
                "link_gambar_produk": row.get("link_gambar_produk", "").strip(),
                "scheduled_at": row.get("scheduled_at", "").strip(),
                "nama_produk": row["nama_produk"].strip(),
                "kategori": row["kategori"].strip(),
                "harga_formatted": format_rupiah_range(row.get("kisaran_harga_rp", "")),
                "keyword_shopee_affiliate": row.get("keyword_shopee_affiliate", "").strip(),
                "pinterest_board": row.get("pinterest_board", "").strip(),
                "pinterest_judul_seo": row.get("pinterest_judul_seo", "").strip(),
                "pinterest_deskripsi_seo": row.get("pinterest_deskripsi_seo", "").strip(),
                "threads_post_utama": row.get("threads_post_utama", "").strip(),
                "threads_reply_resolved": reply_resolved,
                "pin_filename": pin_filename,
            }
        )
        print(f"[OK] {item_id} ({row['nama_produk'].strip()}) -> status={status}, Pin 2:3 selesai.")

    # 4. Batch Queue Threads
    threads_dir.mkdir(parents=True, exist_ok=True)
    batch_json_path = threads_dir / "THREADS_QUEUE_BATCH.json"
    batch_json_path.write_text(json.dumps(threads_batch, ensure_ascii=False, indent=2), encoding="utf-8")
    generated_threads_files.append(batch_json_path)

    # 5. RSS Feed XML & Bulk CSV (simpan di 04_rss_dan_scheduler/ DAN docs/)
    rss_xml_path = rss_dir / "pinterest_rss_feed.xml"
    bulk_csv_path = rss_dir / "pinterest_bulk_upload.csv"
    generate_rss_feed(
        rss_items,
        rss_xml_path,
        base_media_url=args.base_media_url,
        site_url=args.site_url,
        channel_title=args.channel_title,
    )
    generate_pinterest_bulk_csv(
        rss_items,
        bulk_csv_path,
        base_media_url=args.base_media_url,
    )
    shutil.copy2(rss_xml_path, docs_dir / "pinterest_rss_feed.xml")
    shutil.copy2(bulk_csv_path, docs_dir / "pinterest_bulk_upload.csv")

    # 6. Baca riwayat tayang Threads & bangun Dashboard Control Center (docs/index.html)
    threads_posted: Dict[str, object] = {}
    posted_log_path = workspace / "data" / "threads_posted_log.json"
    if posted_log_path.is_file():
        try:
            threads_posted = json.loads(posted_log_path.read_text(encoding="utf-8")).get("posted", {})
        except Exception:
            threads_posted = {}

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from dashboard_builder import build_control_center_html

    build_control_center_html(
        all_records=dashboard_records,
        threads_posted=threads_posted,
        rss_count=len(rss_items),
        docs_dir=docs_dir,
        site_url=args.site_url,
        repo_csv_url=DEFAULT_REPO_CSV_URL,
        actions_url=DEFAULT_ACTIONS_URL,
    )

    print("\nRingkasan Build:")
    print(f"- Total produk diproses : {len(dashboard_records)}")
    print(f"- Aktif di RSS Pinterest: {len(rss_items)} item")
    print(f"- Dashboard Web         : {docs_dir / 'index.html'}")
    print(f"- RSS Feed Publik       : {docs_dir / 'pinterest_rss_feed.xml'}")
    print(f"- Bulk CSV Publik       : {docs_dir / 'pinterest_bulk_upload.csv'}")

    if args.upload_drive:
        print("\nMengunggah hasil ke Google Drive...")
        for fpath in generated_threads_files:
            upload_file_to_drive(fpath, DRIVE_FOLDERS["02_output_threads"])
        for fpath in generated_pin_files:
            upload_file_to_drive(fpath, DRIVE_FOLDERS["03_output_pinterest_pins"])
        upload_file_to_drive(rss_xml_path, DRIVE_FOLDERS["04_rss_dan_scheduler"])
        upload_file_to_drive(bulk_csv_path, DRIVE_FOLDERS["04_rss_dan_scheduler"])
        print("Sinkronisasi Google Drive selesai.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

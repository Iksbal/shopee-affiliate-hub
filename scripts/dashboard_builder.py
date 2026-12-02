#!/usr/bin/env python3
"""
Dashboard Builder (03_PROJECT_AFFILIATE_AUTOMATION)
---------------------------------------------------
Menghasilkan website Control Center statis (docs/index.html) untuk GitHub Pages:
- Tab 1: Tracker Progres & Log Tayang (Threads + Pinterest RSS)
- Tab 2: Antrean, Approval & Atur Jadwal Upload (WIB)
- Tab 3: Input Link Shopee Baru -> Trigger AI Generator & Notif Telegram

Mematuhi Hallmark & Anti-Slop UI:
- Token CSS :root, palet kertas hangat editorial, tanpa gradient biru-ungu dan tanpa emoji dekoratif
- Seluruh angka nyata dari CSV dan data/threads_posted_log.json
- Kontrol interaktif nyata menggunakan GitHub Actions workflow_dispatch API (PAT disimpan lokal di browser pengguna)
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path
from typing import Any, Dict, List


def build_control_center_html(
    all_records: List[Dict[str, Any]],
    threads_posted: Dict[str, Any],
    rss_count: int,
    docs_dir: Path,
    site_url: str,
    repo_csv_url: str,
    actions_url: str,
    repo_slug: str = "Iksbal/shopee-affiliate-hub",
) -> None:
    docs_dir.mkdir(parents=True, exist_ok=True)
    wib_tz = dt.timezone(dt.timedelta(hours=7))
    now_wib = dt.datetime.now(wib_tz).strftime("%d %b %Y, %H:%M WIB")

    total_count = len(all_records)
    pending_count = sum(1 for r in all_records if r["status"] == "PENDING_APPROVAL")
    ready_count = sum(1 for r in all_records if r["status"] == "READY" and not r["is_placeholder"])
    needs_link_count = sum(1 for r in all_records if r["status"] == "NEEDS_LINK" or (r["status"] == "READY" and r["is_placeholder"]))
    published_count = sum(1 for r in all_records if r["status"] == "PUBLISHED" or r["id"] in threads_posted)
    rejected_count = sum(1 for r in all_records if r["status"] == "REJECTED")
    with_photo_count = sum(1 for r in all_records if r.get("has_real_photo"))

    rss_url = f"{site_url.rstrip('/')}/pinterest_rss_feed.xml"
    bulk_csv_url = f"{site_url.rstrip('/')}/pinterest_bulk_upload.csv"

    # Hitung progres milestone nyata (10 tahap sistem)
    milestones = [
        ("Riset 10 produk halal & thoyib", total_count >= 10),
        ("Master CSV & sinkronisasi GitHub/Drive", total_count > 0),
        ("Mesin Halal Gate, Anti-Slop & Generator Pin 2:3", True),
        ("Dashboard Web + GitHub Actions aktif", True),
        ("Pinterest Business Claim Website & RSS tersambung", True),
        ("Threads Auto-Post (Post + Reply Link) tersambung", True),
        ("Uji coba tayang perdana (Pinterest + Threads)", len(threads_posted) > 0),
        ("Desain Pin 71% foto asli & Form Input AI + Approval Web", True),
        ("Stok batch pertama terisi link & foto asli (minimal 5 produk)", with_photo_count >= 5 and (ready_count + published_count) >= 5),
        ("Minimal 5 produk sudah tayang otomatis di Threads", len(threads_posted) >= 5),
    ]
    done_milestones = sum(1 for _, ok in milestones if ok)
    progress_pct = round((done_milestones / len(milestones)) * 100)

    records_json = json.dumps(all_records, ensure_ascii=False)
    posted_json = json.dumps(threads_posted, ensure_ascii=False)
    milestones_json = json.dumps([{"label": m[0], "done": m[1]} for m in milestones], ensure_ascii=False)

    html_content = f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="p:domain_verify" content="8bafc77fc3d9bbe5bfee0edecee8c184"/>
  <title>Pilih Rapi — Shopee Affiliate Control Center</title>
  <style>
    /* hallmark: editorial-control-center | warm-paper palette | zero-vps automation */
    :root {{
      --bg: #F6F1E7;
      --surface: #EFE7D8;
      --surface-strong: #FFFFFF;
      --ink: #1F1D1A;
      --muted: #5E584F;
      --accent: #8C4A27;
      --accent-hover: #733B1E;
      --accent-ink: #FFFFFF;
      --ok: #2D5A3D;
      --ok-bg: #E4EFE7;
      --warn: #8A5314;
      --warn-bg: #F6E9D5;
      --danger: #8E2A2A;
      --danger-bg: #F7E4E4;
      --rule: #D5C9B6;
      --font-serif: Georgia, "Liberation Serif", serif;
      --font-sans: system-ui, -apple-system, "Segoe UI", "Liberation Sans", sans-serif;
      --font-mono: ui-monospace, "Liberation Mono", monospace;
      --radius-sm: 6px;
      --radius-md: 10px;
      --max-w: 1180px;
    }}

    *, *::before, *::after {{ box-sizing: border-box; }}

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

    a {{ color: var(--accent); text-underline-offset: 3px; }}

    button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {{
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }}

    .wrap {{
      max-width: var(--max-w);
      margin: 0 auto;
      padding: 24px 20px 64px;
    }}

    header {{
      border-bottom: 1px solid var(--rule);
      padding-bottom: 20px;
      margin-bottom: 24px;
    }}

    .top-bar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
    }}

    .brand {{
      font-weight: 700;
      color: var(--accent);
      font-size: 15px;
    }}

    .top-right {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 12px;
      font-size: 14px;
      color: var(--muted);
    }}

    h1 {{
      font-family: var(--font-serif);
      font-size: clamp(26px, 3.8vw, 40px);
      line-height: 1.18;
      margin: 0 0 8px;
      overflow-wrap: break-word;
      min-width: 0;
    }}

    .lead {{
      margin: 0 0 18px;
      color: var(--muted);
      max-width: 68ch;
    }}

    .nav-tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}

    .tab-btn {{
      min-height: 42px;
      padding: 9px 18px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--rule);
      background: var(--surface-strong);
      color: var(--ink);
      font-family: var(--font-sans);
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
    }}

    .tab-btn.active {{
      background: var(--ink);
      border-color: var(--ink);
      color: var(--bg);
    }}

    .tab-panel {{ display: none; }}
    .tab-panel.active {{ display: block; }}

    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 40px;
      padding: 8px 15px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--rule);
      background: var(--surface-strong);
      color: var(--ink);
      font-family: var(--font-sans);
      font-size: 14px;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
    }}

    .btn:hover {{ border-color: var(--accent); background: var(--surface); }}
    .btn-primary {{ background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }}
    .btn-primary:hover {{ background: var(--accent-hover); border-color: var(--accent-hover); }}
    .btn-ok {{ background: var(--ok); border-color: var(--ok); color: #FFFFFF; }}
    .btn-ok:hover {{ background: #22462F; border-color: #22462F; }}
    .btn-danger {{ background: var(--danger-bg); border-color: #D8B4B4; color: var(--danger); }}
    .btn-sm {{ min-height: 35px; padding: 6px 11px; font-size: 13px; }}

    .summary-strip {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 14px;
      margin-bottom: 22px;
    }}

    .metric {{
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      padding: 15px 17px;
    }}

    .metric-label {{ font-size: 13px; color: var(--muted); margin-bottom: 4px; }}
    .metric-val {{ font-family: var(--font-serif); font-size: 28px; font-weight: 700; line-height: 1.1; }}

    .panel-box {{
      background: var(--surface-strong);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      padding: 20px 22px;
      margin-bottom: 22px;
    }}

    .panel-box h2 {{
      font-family: var(--font-serif);
      font-size: 21px;
      margin: 0 0 12px;
    }}

    .progress-track {{
      width: 100%;
      height: 12px;
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: 999px;
      overflow: hidden;
      margin: 10px 0 18px;
    }}

    .progress-fill {{
      height: 100%;
      background: var(--ok);
      width: {progress_pct}%;
    }}

    .milestone-list {{
      list-style: none;
      padding: 0;
      margin: 0;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 10px 18px;
    }}

    .milestone-list li {{
      display: flex;
      align-items: flex-start;
      gap: 10px;
      font-size: 14px;
    }}

    .check-box {{
      flex: 0 0 auto;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 20px;
      height: 20px;
      margin-top: 2px;
      border-radius: 4px;
      font-size: 12px;
      font-weight: 700;
      border: 1px solid var(--rule);
      background: var(--bg);
      color: var(--muted);
    }}

    .check-box.done {{
      background: var(--ok-bg);
      border-color: var(--ok);
      color: var(--ok);
    }}

    .rss-url-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-top: 8px;
    }}

    .rss-code {{
      flex: 1 1 320px;
      padding: 10px 12px;
      background: var(--bg);
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      font-family: var(--font-mono);
      font-size: 13px;
      overflow-x: auto;
    }}

    .controls {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 18px;
    }}

    .filter-group {{ display: flex; flex-wrap: wrap; gap: 8px; }}

    .filter-btn {{
      min-height: 36px;
      padding: 6px 13px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--rule);
      background: var(--surface-strong);
      color: var(--ink);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }}

    .filter-btn.active {{
      background: var(--ink);
      border-color: var(--ink);
      color: var(--bg);
    }}

    .field-input {{
      width: 100%;
      min-height: 40px;
      padding: 8px 12px;
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      background: var(--surface-strong);
      color: var(--ink);
      font-family: var(--font-sans);
      font-size: 14px;
    }}

    .search-input {{
      min-height: 36px;
      min-width: 240px;
      padding: 6px 12px;
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      background: var(--surface-strong);
      color: var(--ink);
      font-size: 14px;
    }}

    .product-list {{ display: flex; flex-direction: column; gap: 18px; }}

    .product-item {{
      display: grid;
      grid-template-columns: 210px minmax(0, 1fr);
      gap: 20px;
      background: var(--surface-strong);
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      padding: 18px;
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

    .item-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 10px;
      margin-bottom: 6px;
    }}

    .item-title {{
      font-family: var(--font-serif);
      font-size: 21px;
      margin: 0;
      line-height: 1.25;
      overflow-wrap: break-word;
      min-width: 0;
    }}

    .status-tag {{
      display: inline-block;
      padding: 3px 10px;
      border-radius: var(--radius-sm);
      font-size: 12px;
      font-weight: 700;
    }}

    .st-pending {{ background: var(--warn-bg); color: var(--warn); }}
    .st-ready {{ background: var(--ok-bg); color: var(--ok); }}
    .st-needs {{ background: var(--surface); color: var(--muted); }}
    .st-pub {{ background: #E4ECEF; color: #264653; }}
    .st-rej {{ background: var(--danger-bg); color: var(--danger); }}

    .meta-line {{ font-size: 13px; color: var(--muted); margin-bottom: 12px; }}

    .approval-bar {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 10px;
      padding: 12px;
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      margin-bottom: 14px;
      align-items: end;
    }}

    .approval-bar label {{
      display: block;
      font-size: 12px;
      font-weight: 600;
      color: var(--muted);
      margin-bottom: 4px;
    }}

    .approval-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}

    .copy-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 12px;
    }}

    .copy-block {{
      background: var(--bg);
      border: 1px solid var(--rule);
      border-radius: var(--radius-sm);
      padding: 12px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
    }}

    .copy-label {{ font-size: 12px; font-weight: 700; color: var(--accent); margin-bottom: 5px; }}
    .copy-text {{ margin: 0; font-size: 13px; white-space: pre-wrap; word-break: break-word; }}

    .form-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 16px;
      margin-bottom: 18px;
    }}

    .form-group label {{
      display: block;
      font-size: 14px;
      font-weight: 600;
      margin-bottom: 6px;
    }}

    .form-help {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}

    .feedback-box {{
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: var(--radius-sm);
      font-size: 14px;
      display: none;
    }}

    .feedback-box.show {{ display: block; }}
    .feedback-ok {{ background: var(--ok-bg); color: var(--ok); border: 1px solid #B9D4C0; }}
    .feedback-err {{ background: var(--danger-bg); color: var(--danger); border: 1px solid #DFBABA; }}

    .table-simple {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }}

    .table-simple th, .table-simple td {{
      text-align: left;
      padding: 10px 12px;
      border-bottom: 1px solid var(--rule);
    }}

    .table-simple th {{ color: var(--muted); font-weight: 600; }}

    dialog {{
      border: 1px solid var(--rule);
      border-radius: var(--radius-md);
      background: var(--surface-strong);
      color: var(--ink);
      max-width: 520px;
      width: calc(100% - 32px);
      padding: 22px;
    }}

    dialog::backdrop {{ background: rgba(31, 29, 26, 0.45); }}

    @media (max-width: 760px) {{
      .product-item {{ grid-template-columns: minmax(0, 1fr); }}
      .pin-col {{ max-width: 230px; }}
    }}

    @media (prefers-reduced-motion: reduce) {{
      * {{ transition: none !important; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="top-bar">
        <span class="brand">Pilih Rapi — Shopee Affiliate Control Center</span>
        <div class="top-right">
          <span>Diperbarui: {html.escape(now_wib)}</span>
          <button class="btn btn-sm" type="button" id="openTokenModal">Koneksi GitHub: <span id="tokenStatus">Cek...</span></button>
        </div>
      </div>
      <h1>Tracker, Input AI, &amp; Approval Antrean</h1>
      <p class="lead">Tempel link Shopee baru agar AI membuat draft Threads dan Pin Pinterest, terima notifikasi approval di Telegram, lalu atur jadwal upload otomatis.</p>
      <nav class="nav-tabs" role="tablist" aria-label="Menu utama">
        <button class="tab-btn active" type="button" data-tab="tracker">1. Tracker &amp; Progres</button>
        <button class="tab-btn" type="button" data-tab="approval">2. Antrean &amp; Approval ({pending_count} baru)</button>
        <button class="tab-btn" type="button" data-tab="input">3. Input Link Shopee (AI)</button>
      </nav>
    </header>

    <!-- TAB 1: TRACKER -->
    <section class="tab-panel active" id="tab-tracker">
      <div class="summary-strip">
        <div class="metric">
          <div class="metric-label">Progres Sistem</div>
          <div class="metric-val">{progress_pct}%</div>
        </div>
        <div class="metric">
          <div class="metric-label">Menunggu Approval</div>
          <div class="metric-val">{pending_count}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Antrean Siap Tayang</div>
          <div class="metric-val">{ready_count}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Sudah Tayang (Threads)</div>
          <div class="metric-val">{len(threads_posted)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Aktif di RSS Pinterest</div>
          <div class="metric-val">{rss_count}</div>
        </div>
      </div>

      <div class="panel-box">
        <h2>Checklist Progres Proyek ({done_milestones} dari {len(milestones)} tahap)</h2>
        <div class="progress-track" role="progressbar" aria-valuenow="{progress_pct}" aria-valuemin="0" aria-valuemax="100">
          <div class="progress-fill"></div>
        </div>
        <ul class="milestone-list" id="milestoneList"></ul>
      </div>

      <div class="panel-box">
        <h2>Riwayat Tayang Otomatis Threads</h2>
        <div id="threadsLogWrap"></div>
      </div>

      <div class="panel-box">
        <h2>Koneksi Pinterest RSS &amp; Tautan Cepat</h2>
        <div class="rss-url-row">
          <code class="rss-code" id="rssUrl">{html.escape(rss_url)}</code>
          <button class="btn btn-primary btn-sm" type="button" data-copy-target="rssUrl">Salin URL RSS</button>
          <a class="btn btn-sm" href="{html.escape(actions_url)}" target="_blank" rel="noopener">Log GitHub Actions</a>
          <a class="btn btn-sm" href="{html.escape(repo_csv_url)}" target="_blank" rel="noopener">Edit CSV Manual</a>
          <a class="btn btn-sm" href="{html.escape(bulk_csv_url)}" download>Unduh Bulk CSV</a>
        </div>
      </div>
    </section>

    <!-- TAB 2: ANTREAN & APPROVAL -->
    <section class="tab-panel" id="tab-approval">
      <div class="controls">
        <div class="filter-group">
          <button class="filter-btn active" type="button" data-filter="ALL">Semua ({total_count})</button>
          <button class="filter-btn" type="button" data-filter="PENDING_APPROVAL">Menunggu Approval ({pending_count})</button>
          <button class="filter-btn" type="button" data-filter="READY">Siap Tayang ({ready_count})</button>
          <button class="filter-btn" type="button" data-filter="NEEDS_LINK">Butuh Link ({needs_link_count})</button>
          <button class="filter-btn" type="button" data-filter="PUBLISHED">Sudah Tayang ({published_count})</button>
          <button class="filter-btn" type="button" data-filter="REJECTED">Ditolak ({rejected_count})</button>
        </div>
        <input class="search-input" id="searchInput" type="search" placeholder="Cari produk, board, ID..." aria-label="Cari produk">
      </div>
      <div class="feedback-box" id="approvalFeedback"></div>
      <div class="product-list" id="productList"></div>
    </section>

    <!-- TAB 3: INPUT LINK SHOPEE BARU (AI) -->
    <section class="tab-panel" id="tab-input">
      <div class="panel-box">
        <h2>Input Produk Shopee Baru untuk Diproses AI</h2>
        <p class="lead">Tempel link Shopee Affiliate Anda. Gemini AI akan menulis copy Anti-Slop (Threads + Pinterest SEO), merender Pin 2:3, lalu mengirim preview ke Telegram Anda untuk Approval sebelum masuk antrean tayang.</p>
        <form id="newProductForm">
          <div class="form-grid">
            <div class="form-group">
              <label for="inLink">Link Shopee Affiliate (wajib)</label>
              <input class="field-input" id="inLink" type="url" required placeholder="https://s.shopee.co.id/...">
              <div class="form-help">Salin tautan pendek dari aplikasi Shopee Affiliate.</div>
            </div>
            <div class="form-group">
              <label for="inHint">Nama / Info Singkat Produk + Harga (wajib)</label>
              <input class="field-input" id="inHint" type="text" required placeholder="Contoh: Rak Bumbu Dapur Kayu 2 Susun Rp 55.000">
              <div class="form-help">Karena Shopee membatasi bot, tulis nama singkat &amp; kisaran harga agar hasil AI akurat.</div>
            </div>
            <div class="form-group">
              <label for="inImage">URL Foto Produk Asli (sangat disarankan)</label>
              <input class="field-input" id="inImage" type="url" placeholder="https://... (klik kanan gambar produk -> Copy image address)">
              <div class="form-help">Jika diisi, gambar Pin Pinterest otomatis menampilkan foto produk besar 71% layar.</div>
            </div>
            <div class="form-group">
              <label for="inBoard">Board Pinterest Tujuan</label>
              <select class="field-input" id="inBoard">
                <option value="Inspirasi Kamar Kos">Inspirasi Kamar Kos</option>
                <option value="Desk Setup Minimalis">Desk Setup Minimalis</option>
                <option value="Rekomendasi Buku">Rekomendasi Buku</option>
                <option value="Perlengkapan Ibadah">Perlengkapan Ibadah</option>
                <option value="Outfit &amp; Harian">Outfit &amp; Harian</option>
              </select>
            </div>
            <div class="form-group">
              <label for="inSchedule">Rencana Jadwal Upload WIB (opsional)</label>
              <input class="field-input" id="inSchedule" type="datetime-local">
              <div class="form-help">Bisa juga diatur nanti saat Approval.</div>
            </div>
          </div>
          <button class="btn btn-primary" type="submit" id="submitNewBtn">Proses dengan AI &amp; Kirim Notif Approval</button>
          <div class="feedback-box" id="inputFeedback"></div>
        </form>
      </div>
    </section>
  </div>

  <!-- MODAL KONEKSI GITHUB PAT -->
  <dialog id="tokenDialog">
    <h2 style="font-family: var(--font-serif); margin-top: 0;">Koneksi Browser ke GitHub Actions</h2>
    <p style="font-size: 14px; color: var(--muted);">Agar tombol <strong>Proses AI</strong> dan <strong>Approve / Atur Jadwal</strong> di website ini bisa memicu mesin GitHub Actions secara langsung, simpan GitHub Personal Access Token (izin: <code>Actions: Read and write</code>) di browser Anda. Token ini hanya tersimpan di <code>localStorage</code> HP/laptop Anda sendiri.</p>
    <div class="form-group" style="margin-bottom: 14px;">
      <label for="patInput">GitHub Personal Access Token (Fine-Grained PAT)</label>
      <input class="field-input" id="patInput" type="password" placeholder="github_pat_...">
    </div>
    <div style="display: flex; flex-wrap: wrap; gap: 10px; justify-content: flex-end;">
      <button class="btn btn-sm" type="button" id="clearPatBtn">Hapus Token</button>
      <button class="btn btn-sm" type="button" id="closeTokenModal">Tutup</button>
      <button class="btn btn-primary btn-sm" type="button" id="savePatBtn">Simpan di Browser</button>
    </div>
  </dialog>

  <script>
    const REPO = "{repo_slug}";
    const RECORDS = {records_json};
    const THREADS_POSTED = {posted_json};
    const MILESTONES = {milestones_json};
    const TOKEN_KEY = "pilih_rapi_gh_pat";

    let activeFilter = "ALL";
    let searchQuery = "";

    function escapeHtml(str) {{
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function getPat() {{
      return (localStorage.getItem(TOKEN_KEY) || "").trim();
    }}

    function refreshTokenStatus() {{
      const el = document.getElementById("tokenStatus");
      el.textContent = getPat() ? "Tersambung" : "Belum diset";
    }}

    function showFeedback(elId, msg, isError) {{
      const box = document.getElementById(elId);
      box.textContent = msg;
      box.className = "feedback-box show " + (isError ? "feedback-err" : "feedback-ok");
    }}

    async function triggerWorkflow(workflowFile, inputs) {{
      const pat = getPat();
      if (!pat) {{
        document.getElementById("tokenDialog").showModal();
        throw new Error("Silakan isi GitHub Token di tombol 'Koneksi GitHub' pojok kanan atas terlebih dahulu.");
      }}
      const res = await fetch(`https://api.github.com/repos/${{REPO}}/actions/workflows/${{workflowFile}}/dispatches`, {{
        method: "POST",
        headers: {{
          "Accept": "application/vnd.github+json",
          "Authorization": `Bearer ${{pat}}`,
          "Content-Type": "application/json"
        }},
        body: JSON.stringify({{ ref: "main", inputs }})
      }});
      if (!res.ok) {{
        const errText = await res.text();
        throw new Error(`GitHub API error (${{res.status}}): ${{errText}}`);
      }}
    }}

    function switchTab(tabName) {{
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + tabName));
    }}

    document.querySelectorAll(".tab-btn").forEach((btn) => {{
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    }});

    if (window.location.hash === "#approval") switchTab("approval");
    if (window.location.hash === "#input") switchTab("input");

    function renderTracker() {{
      document.getElementById("milestoneList").innerHTML = MILESTONES.map((m) => `
        <li>
          <span class="check-box ${{m.done ? 'done' : ''}}">${{m.done ? 'v' : ''}}</span>
          <span>${{escapeHtml(m.label)}}</span>
        </li>
      `).join("");

      const entries = Object.entries(THREADS_POSTED);
      const wrap = document.getElementById("threadsLogWrap");
      if (!entries.length) {{
        wrap.innerHTML = '<p style="color: var(--muted); margin: 0;">Belum ada produk yang tayang otomatis di Threads.</p>';
        return;
      }}
      wrap.innerHTML = `
        <table class="table-simple">
          <thead>
            <tr><th>ID</th><th>Produk</th><th>Post ID</th><th>Reply Link ID</th><th>Waktu Tayang (UTC)</th></tr>
          </thead>
          <tbody>
            ${{entries.map(([id, info]) => `
              <tr>
                <td><strong>${{escapeHtml(id)}}</strong></td>
                <td>${{escapeHtml(info.nama_produk || '')}}</td>
                <td><code>${{escapeHtml(info.main_post_id || '')}}</code></td>
                <td><code>${{escapeHtml(info.reply_post_id || '')}}</code></td>
                <td>${{escapeHtml((info.posted_at_utc || '').slice(0, 19).replace('T', ' '))}}</td>
              </tr>
            `).join("")}}
          </tbody>
        </table>
      `;
    }}

    function statusMeta(item) {{
      if (item.status === "PUBLISHED" || THREADS_POSTED[item.id]) return {{ cls: "st-pub", text: "Sudah tayang", bucket: "PUBLISHED" }};
      if (item.status === "PENDING_APPROVAL") return {{ cls: "st-pending", text: "Menunggu Approval", bucket: "PENDING_APPROVAL" }};
      if (item.status === "REJECTED") return {{ cls: "st-rej", text: "Ditolak", bucket: "REJECTED" }};
      if (item.status === "READY" && !item.is_placeholder) return {{ cls: "st-ready", text: "Siap tayang", bucket: "READY" }};
      return {{ cls: "st-needs", text: "Butuh link Shopee", bucket: "NEEDS_LINK" }};
    }}

    async function copyText(text, btn) {{
      try {{
        await navigator.clipboard.writeText(text);
        const orig = btn.textContent;
        btn.textContent = "Tersalin";
        setTimeout(() => {{ btn.textContent = orig; }}, 1400);
      }} catch (_) {{
        btn.textContent = "Gagal";
      }}
    }}

    function renderProducts() {{
      const list = document.getElementById("productList");
      const q = searchQuery.trim().toLowerCase();
      const filtered = RECORDS.filter((item) => {{
        const st = statusMeta(item).bucket;
        if (activeFilter !== "ALL" && st !== activeFilter) return false;
        if (!q) return true;
        return [item.id, item.nama_produk, item.kategori, item.pinterest_board, item.keyword_shopee_affiliate].join(" ").toLowerCase().includes(q);
      }});

      if (!filtered.length) {{
        list.innerHTML = '<div class="panel-box" style="text-align:center; color: var(--muted);">Tidak ada produk pada filter ini.</div>';
        return;
      }}

      list.innerHTML = filtered.map((item, idx) => {{
        const st = statusMeta(item);
        const pinUrl = "pins/" + encodeURIComponent(item.pin_filename);
        const schedVal = (item.scheduled_at || "").replace(" ", "T");
        const photoBadge = item.has_real_photo ? "Foto asli terpasang" : "Belum ada foto produk asli";
        const seoCombined = item.pinterest_judul_seo + "\\n\\n" + item.pinterest_deskripsi_seo;
        return `
          <article class="product-item">
            <div class="pin-col">
              <img src="${{pinUrl}}" alt="${{escapeHtml(item.nama_produk)}}" width="1000" height="1500" loading="${{idx < 2 ? 'eager' : 'lazy'}}">
              <div style="margin-top:8px; font-size:12px; color:var(--muted);">${{photoBadge}}</div>
              <div style="margin-top:8px;">
                <a class="btn btn-sm" href="${{pinUrl}}" target="_blank" rel="noopener">Lihat Pin Penuh</a>
              </div>
            </div>
            <div>
              <div class="item-head">
                <h2 class="item-title">${{escapeHtml(item.id)}}: ${{escapeHtml(item.nama_produk)}}</h2>
                <span class="status-tag ${{st.cls}}">${{st.text}}</span>
              </div>
              <div class="meta-line">
                ${{escapeHtml(item.kategori)}} | Kisaran ${{escapeHtml(item.harga_formatted)}} | Board: ${{escapeHtml(item.pinterest_board)}} | Jadwal: <strong>${{escapeHtml(item.scheduled_at || 'Otomatis berikutnya')}}</strong>
              </div>

              <div class="approval-bar">
                <div>
                  <label for="sched-${{item.id}}">Jadwal Upload (WIB)</label>
                  <input class="field-input" id="sched-${{item.id}}" type="datetime-local" value="${{escapeHtml(schedVal)}}">
                </div>
                <div>
                  <label for="img-${{item.id}}">URL Foto Produk (opsional)</label>
                  <input class="field-input" id="img-${{item.id}}" type="url" value="${{escapeHtml(item.link_gambar_produk || '')}}" placeholder="https://...">
                </div>
                <div class="approval-actions">
                  <button class="btn btn-ok btn-sm" type="button" data-approve="READY" data-id="${{item.id}}">Approve &amp; Jadwalkan</button>
                  <button class="btn btn-danger btn-sm" type="button" data-approve="REJECTED" data-id="${{item.id}}">Tolak</button>
                </div>
              </div>

              <div class="copy-grid">
                <div class="copy-block">
                  <div>
                    <div class="copy-label">1. Threads Post Utama (Tanpa Link)</div>
                    <p class="copy-text">${{escapeHtml(item.threads_post_utama)}}</p>
                  </div>
                  <button class="btn btn-sm" type="button" data-copy-field="post" data-id="${{item.id}}">Salin Post</button>
                </div>
                <div class="copy-block">
                  <div>
                    <div class="copy-label">2. Threads Reply Komentar 1</div>
                    <p class="copy-text">${{escapeHtml(item.threads_reply_resolved)}}</p>
                  </div>
                  <button class="btn btn-sm" type="button" data-copy-field="reply" data-id="${{item.id}}">Salin Reply</button>
                </div>
                <div class="copy-block">
                  <div>
                    <div class="copy-label">3. Pinterest SEO</div>
                    <p class="copy-text">${{escapeHtml(seoCombined)}}</p>
                  </div>
                  <button class="btn btn-sm" type="button" data-copy-field="seo" data-id="${{item.id}}">Salin SEO</button>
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

      list.querySelectorAll("button[data-approve]").forEach((btn) => {{
        btn.addEventListener("click", async () => {{
          const id = btn.dataset.id;
          const decision = btn.dataset.approve;
          const schedRaw = (document.getElementById("sched-" + id)?.value || "").replace("T", " ");
          const imgVal = (document.getElementById("img-" + id)?.value || "").trim();
          btn.disabled = true;
          try {{
            await triggerWorkflow("approve_product.yml", {{
              product_id: id,
              decision: decision,
              scheduled_at: schedRaw,
              image_url: imgVal,
              shopee_link: ""
            }});
            showFeedback("approvalFeedback", `Perintah ${{decision}} untuk ${{id}} dikirim ke GitHub Actions. Refresh halaman dalam ~40 detik untuk melihat pembaruan.`, false);
          }} catch (err) {{
            showFeedback("approvalFeedback", err.message, true);
          }} finally {{
            btn.disabled = false;
          }}
        }});
      }});
    }}

    document.getElementById("newProductForm").addEventListener("submit", async (e) => {{
      e.preventDefault();
      const btn = document.getElementById("submitNewBtn");
      btn.disabled = true;
      try {{
        const schedRaw = (document.getElementById("inSchedule").value || "").replace("T", " ");
        await triggerWorkflow("process_new_product.yml", {{
          shopee_link: document.getElementById("inLink").value.trim(),
          product_hint: document.getElementById("inHint").value.trim(),
          image_url: document.getElementById("inImage").value.trim(),
          pinterest_board: document.getElementById("inBoard").value,
          scheduled_at: schedRaw
        }});
        showFeedback("inputFeedback", "Berhasil dikirim ke AI! Dalam 30-60 detik, draft & preview Pin akan muncul di tab 'Antrean & Approval' dan dikirim ke Telegram Anda.", false);
        e.target.reset();
      }} catch (err) {{
        showFeedback("inputFeedback", err.message, true);
      }} finally {{
        btn.disabled = false;
      }}
    }});

    document.querySelectorAll(".filter-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeFilter = btn.dataset.filter;
        renderProducts();
      }});
    }});

    document.getElementById("searchInput").addEventListener("input", (e) => {{
      searchQuery = e.target.value;
      renderProducts();
    }});

    document.querySelectorAll("button[data-copy-target]").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        const target = document.getElementById(btn.dataset.copyTarget);
        if (target) copyText(target.textContent.trim(), btn);
      }});
    }});

    const tokenDialog = document.getElementById("tokenDialog");
    document.getElementById("openTokenModal").addEventListener("click", () => {{
      document.getElementById("patInput").value = getPat();
      tokenDialog.showModal();
    }});
    document.getElementById("closeTokenModal").addEventListener("click", () => tokenDialog.close());
    document.getElementById("savePatBtn").addEventListener("click", () => {{
      const val = document.getElementById("patInput").value.trim();
      if (val) localStorage.setItem(TOKEN_KEY, val);
      refreshTokenStatus();
      tokenDialog.close();
    }});
    document.getElementById("clearPatBtn").addEventListener("click", () => {{
      localStorage.removeItem(TOKEN_KEY);
      document.getElementById("patInput").value = "";
      refreshTokenStatus();
      tokenDialog.close();
    }});

    refreshTokenStatus();
    renderTracker();
    renderProducts();
  </script>
</body>
</html>
"""
    (docs_dir / "index.html").write_text(html_content, encoding="utf-8")

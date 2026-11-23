#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Renderer HTML ber-navigasi untuk Matriks Komparasi Perubahan UU 23/2014.

Mengubah `matriks-komparasi-perubahan-uu23-redline.md` menjadi satu berkas HTML
mandiri (self-contained) dengan:
- Sidebar daftar isi (TOC) + scroll-spy (menyorot bagian aktif),
- Kotak pencarian yang memfilter baris tabel secara langsung,
- Tabel responsif (header lengket + gulir horizontal), ramah cetak,
- Redaksi PII dan netralisasi tautan keluar secara bawaan. Gunakan
  `--no-redact` / `--no-neutralize` hanya untuk peninjauan internal.

Pemakaian:
    /home/aseps/MCP/.venv/bin/python scripts/render_matriks_html.py
"""

import datetime
import os
import re

import markdown

import sys
from pathlib import Path

_SCRIPTS_PATH = Path(__file__).resolve().parent
if str(_SCRIPTS_PATH) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_PATH))
_MCP_SCRIPTS = Path("/home/aseps/MCP/scripts")
if str(_MCP_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_MCP_SCRIPTS))

import netralisasi_tautan  # noqa: E402

SRC_MD = "/home/aseps/MCP/workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md"
OUT_HTML = "/home/aseps/MCP/storage/reports/matriks-komparasi-perubahan-uu23-redline.html"

TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Naskah Persandingan Materi Muatan UU No. 23 Tahun 2014 dan Harmonisasi Norma</title>
<style>
  :root{
    --bg:#f7f8fa; --panel:#ffffff; --ink:#1f2430; --muted:#5b6472; --line:#e3e7ee;
    --brand:#1b4965; --brand-soft:#e8f0f5; --accent:#c1121f; --accent-soft:#fbe9ea;
    --ok:#1f7a4d; --hover:#f2f6f9; --th:#eef2f7;
  }
  *{box-sizing:border-box}
  html{scroll-behavior:smooth}
  body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
       background:var(--bg);color:var(--ink);font-size:14px;line-height:1.55}
  header.topbar{position:sticky;top:0;z-index:30;background:var(--panel);border-bottom:1px solid var(--line);
       padding:10px 16px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
  header.topbar h1{font-size:15px;margin:0;color:var(--brand);font-weight:700}
  header.topbar .meta{color:var(--muted);font-size:12px}
  header.topbar .grow{flex:1}
  .search{display:flex;align-items:center;gap:8px;background:var(--bg);border:1px solid var(--line);
       border-radius:8px;padding:4px 10px;min-width:280px}
  .search input{border:0;background:transparent;outline:none;font-size:13px;width:100%;color:var(--ink)}
  .search .count{font-size:12px;color:var(--muted);white-space:nowrap}
  .layout{display:flex;align-items:flex-start}
  nav#toc{position:sticky;top:49px;width:340px;min-width:340px;height:calc(100vh - 49px);overflow-y:auto;overflow-x:hidden;
       background:var(--panel);border-right:1px solid var(--line);padding:10px 8px 50px;display:flex;flex-direction:column}
  .toc-toolbar{position:sticky;top:-10px;z-index:10;background:var(--panel);padding:2px 2px 8px;border-bottom:1px solid var(--line);margin-bottom:8px}
  .toc-top-row{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px}
  .toc-title{font-size:11px;font-weight:700;color:var(--brand);text-transform:uppercase;letter-spacing:.04em}
  .toc-actions{display:flex;gap:4px}
  .toc-btn{border:1px solid var(--line);background:var(--bg);color:var(--muted);padding:2px 7px;border-radius:4px;
       font-size:10.5px;font-weight:600;cursor:pointer;transition:all .15s ease}
  .toc-btn:hover{background:var(--brand-soft);color:var(--brand);border-color:var(--brand)}
  .toc-search-wrap{position:relative}
  .toc-search-wrap input{width:100%;border:1px solid var(--line);background:var(--bg);border-radius:6px;padding:4px 8px;
       font-size:11.5px;color:var(--ink);outline:none;transition:border-color .15s ease}
  .toc-search-wrap input:focus{border-color:var(--brand);background:#fff}
  .toc-tree{flex:1;min-height:0}
  .toc-node{margin:1px 0}
  .toc-row{display:flex;align-items:flex-start;gap:2px}
  .toc-toggle{background:none;border:0;padding:4px 2px;width:18px;min-width:18px;height:24px;cursor:pointer;
       color:var(--muted);font-size:10px;display:flex;align-items:center;justify-content:center;border-radius:3px;
       user-select:none;transition:color .15s ease,background .15s ease}
  .toc-toggle:hover{color:var(--brand);background:var(--brand-soft)}
  .toc-arrow{display:inline-block;transition:transform .18s ease;font-size:9.5px;line-height:1}
  .toc-spacer{width:18px;min-width:18px;display:inline-block}
  nav#toc a{display:block;text-decoration:none;color:var(--muted);font-size:12px;padding:3px 6px;border-radius:4px;
       border-left:2px solid transparent;flex:1;min-width:0;line-height:1.35;overflow-wrap:break-word}
  nav#toc a:hover{background:var(--hover);color:var(--ink)}
  nav#toc a.lvl2{font-weight:700;color:var(--ink);font-size:12px;margin:2px 0}
  nav#toc a.lvl3{font-size:11.5px;color:#2c384a}
  nav#toc a.lvl4{font-size:11px;color:var(--muted)}
  nav#toc a.active{background:var(--brand-soft);color:var(--brand);border-left-color:var(--brand);font-weight:600}
  .toc-branch > .toc-children{padding-left:10px;border-left:1px solid #edf0f5;margin-left:8px}
  .toc-branch.collapsed > .toc-children{display:none}
  .toc-branch.collapsed > .toc-row .toc-arrow{transform:rotate(-90deg)}
  .toc-node.toc-hide{display:none !important}
  .toc-node.toc-match > .toc-row a{background:#fff8e6;color:#8a5a00;font-weight:600}
  main#doc{flex:1;min-width:0;padding:22px 26px 120px;max-width:1500px}
  main#doc h2{font-size:19px;color:var(--brand);border-bottom:2px solid var(--brand-soft);padding-bottom:6px;margin-top:36px;scroll-margin-top:68px}
  main#doc h3{scroll-margin-top:68px}
  main#doc h4{scroll-margin-top:68px}
  .bt-summary-card{scroll-margin-top:68px}
  main#doc h2:first-child{margin-top:6px}
  main#doc h3{font-size:16px;color:var(--brand);margin-top:26px}
  main#doc h4{font-size:14px;margin-top:22px;background:var(--brand-soft);padding:7px 10px;border-radius:6px;color:var(--brand)}
  main#doc blockquote{margin:10px 0;padding:8px 14px;background:var(--panel);border-left:4px solid var(--brand);
       border-radius:0 6px 6px 0;color:var(--muted);font-size:13px}
  main#doc hr{border:0;border-top:1px dashed var(--line);margin:26px 0}
  main#doc a{color:var(--brand)}
  .tablewrap{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:8px;margin:12px 0}
  table{border-collapse:collapse;width:100%;font-size:12.5px}
  th,td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
  thead th{position:sticky;top:0;background:var(--th);color:var(--brand);z-index:5;font-size:12px;white-space:nowrap}
  tbody tr:nth-child(even){background:#fbfcfe}
  tbody tr:hover{background:var(--hover)}
  td:first-child,th:first-child{text-align:center;white-space:nowrap}
  code{background:#eef2f7;padding:1px 5px;border-radius:4px;font-size:12px;color:#0f3d5c;overflow-wrap:anywhere}
  em{color:var(--muted)}
  .k1-table{table-layout:fixed;min-width:1180px;width:100%}
  .k1-table th:nth-child(1){width:7%}
  .k1-table th:nth-child(2){width:15%}
  .k1-table th:nth-child(3){width:26%}
  .k1-table th:nth-child(4){width:34%}
  .k1-table th:nth-child(5){width:18%}
  .k1-table td{font-size:12.5px;overflow-wrap:anywhere}
  .k1-table td:first-child{white-space:normal}
  .k1-table tr{break-inside:avoid}
  details.kutipan{display:block}
  details.kutipan summary{cursor:pointer;color:var(--brand);list-style:none}
  details.kutipan summary::-webkit-details-marker{display:none}
  details.kutipan summary::before{content:"▸ ";color:var(--muted)}
  details.kutipan[open] summary::before{content:"▾ "}
  details.kutipan .kutipan-full{display:block;margin-top:5px;padding:6px 8px;background:var(--bg);
       border-left:2px solid var(--line);border-radius:4px}
  a.ref-internal{color:var(--brand);text-decoration:underline dotted;text-underline-offset:2px}
  a.ref-internal:hover{background:var(--brand-soft)}
  [id^="i-"], [id^="ii-"]{scroll-margin-top:72px}
  tr.baris-target td{background:#fff3cd !important;box-shadow:inset 0 0 0 2px var(--brand);
       transition:background .3s ease}
  .k1-no{display:block;font-weight:700;color:var(--brand);font-size:13px}
  .k1-badge{display:inline-block;margin-top:5px;background:#fff4e5;color:#8a5a00;border:1px solid #f0d9b5;
       border-radius:999px;padding:1px 7px;font-size:10.5px;font-weight:600;white-space:normal;
       text-align:center;line-height:1.25}
  .k1-reason{display:block;margin-top:5px;color:var(--muted);font-size:10.5px;overflow-wrap:anywhere}
  .k1-kode{display:inline-block;background:#eef2f7;color:#0f3d5c;border-radius:4px;padding:0 5px;
       font-weight:700;font-size:11px}
  .k1-lokus b{display:block;margin-top:4px;font-size:12px;line-height:1.35}
  .k1-pasal{color:var(--brand);font-weight:600;margin-top:4px}
  .k1-sub-label{color:var(--muted);margin-top:4px;font-size:11.5px}
  .k1-status{display:inline-block;margin-top:6px;border:1px dashed var(--line);border-radius:999px;
       padding:0 6px;font-size:10.5px;color:var(--muted)}
  .k1-tipe{display:inline-block;margin-top:5px;background:#eef2f7;color:#3b4452;border-radius:999px;
       padding:0 6px;font-size:10.5px}
  .k1-sub{margin-bottom:8px;border-left:2px solid var(--line);padding-left:7px}
  .k1-sub>b{font-size:11.5px;color:var(--ink)}
  .k1-tier{font-size:11.5px;margin:2px 0;line-height:1.4}
  .k1-tier-n{display:inline-block;min-width:82px;font-weight:600;color:var(--muted)}
  .k1-tier.k1-target{background:#eef7ee;border-radius:4px;padding:1px 4px}
  .k1-target .k1-tier-n{color:#1f6b2d}
  .kajian-table th:nth-child(1){width:8%}
  .kajian-table th:nth-child(2){width:18%}
  .kajian-table th:nth-child(3){width:24%}
  .kajian-table th:nth-child(4){width:32%}
  .kajian-table th:nth-child(5){width:18%}
  .k1-pasal-teks{font-size:11.5px;line-height:1.5}
  .k1-subsum{color:var(--muted);font-size:11px;margin:1px 0 3px}
  .k1-void{color:#8a5a00;background:#fff8e6;border-radius:4px;padding:0 5px;font-size:11px}
  .k1-details,.k1-asli{margin-top:4px}
  .k1-details summary{cursor:pointer;color:var(--brand);font-size:11px}
  .k1-asli summary{cursor:pointer;color:var(--brand);font-size:11.5px;font-weight:600}
  .k1-kolom{white-space:normal;font-size:11.5px}
  /* Naskah hukum: paragraf menggantung bertingkat (Word-like typography) */
  td .nk{display:block;text-align:left;hyphens:auto;
       overflow-wrap:break-word;line-height:1.62;margin:0 0 .34em;padding-left:0;text-indent:0}
  td .nk:last-child{margin-bottom:0}
  /* Daftar: marker & isi di dua kolom grid agar baris lanjutan segaris vertikal */
  td .nk-list{display:grid;grid-template-columns:2.4em minmax(0,1fr);column-gap:.4em;
       align-items:start;padding-left:0;text-indent:0}
  td .nk-list.nk-l1{padding-left:1.9em}
  td .nk-list.nk-l2{padding-left:3.8em}
  td .nk-list.nk-l3{padding-left:5.7em}
  td .nk-list.nk-l4{padding-left:7.6em}
  td .nk-marker{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
  td .nk-body{min-width:0}
  td .nk-aktor{grid-template-columns:7.2em minmax(0,1fr)}
  td .nk-aktor .nk-marker{text-align:left;white-space:normal;font-weight:600}
  td .nk-aktor.nk-aktor-long{grid-template-columns:minmax(0,1fr)}
  td .nk-aktor.nk-aktor-long .nk-marker{margin-bottom:.12em}
  td .nk-bab,td .nk-bagian,td .nk-paragraf,td .nk-pasal,td .nk-judul{
       text-align:center;text-indent:0;padding-left:0;font-weight:700;margin:.75em 0 .4em}
  td .nk-bab{font-size:13px;letter-spacing:.02em}
  td .nk-pasal{font-size:13px}
  td .nk-paragraf,td .nk-bagian{font-style:italic}
  td .nk-teks{text-indent:0}
  td .nk-label{text-indent:0;padding-left:0;text-align:left;margin-top:.5em}
  td .nk-label strong{font-weight:600}
  td .nk sup,td .nk sub{font-size:75%;line-height:0}
  .k1-src-line{margin:2px 0;font-size:11.5px}
  .k1-id{font-size:10.5px}
  .lokus-head{background:var(--brand-soft);border-left:4px solid var(--brand);border-radius:0 6px 6px 0;
       padding:6px 10px;margin:18px 0 6px;font-size:13px;color:var(--ink)}
  .lokus-head .n{float:right;color:var(--muted);font-size:12px;font-weight:400}
  #totop{position:fixed;right:18px;bottom:18px;background:var(--brand);color:#fff;border:0;border-radius:50%;
       width:42px;height:42px;font-size:18px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.2);display:none;z-index:40}
  #totop.show{display:block}
  .hidden{display:none !important}
  .uf-hide{display:none !important}
  /* Tombol Peta 32 Urusan di Topbar */
  .peta-top-btn{background:var(--brand);color:#fff;border:1px solid var(--brand);border-radius:7px;
       padding:6px 12px;font-size:12.5px;font-weight:700;cursor:pointer;display:inline-flex;
       align-items:center;gap:6px;white-space:nowrap;transition:all .15s ease;box-shadow:0 1px 4px rgba(27,73,101,.18)}
  .peta-top-btn:hover{background:#12354a;border-color:#12354a}
  /* =========================================================================
     Kontrol Persandingan Norma Batang Tubuh (Hidden by Default)
     ========================================================================= */
  .bt-summary-card{background:var(--panel);border:1.5px solid #d2dbe5;border-left:5px solid var(--brand);
       border-radius:9px;padding:14px 18px;margin:22px 0 26px;box-shadow:0 2px 8px rgba(27,73,101,.06)}
  .bt-summary-header{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
  .bt-summary-title{display:flex;align-items:center;gap:12px}
  .bt-badge{background:var(--brand-soft);color:var(--brand);font-weight:700;font-size:11px;
       padding:4px 9px;border-radius:5px;text-transform:uppercase;letter-spacing:.04em}
  .bt-title-text{margin:0;font-size:15px;font-weight:700;color:var(--brand)}
  .bt-subtitle-meta{font-size:12px;color:var(--muted);display:block;margin-top:2px}
  .btn-bt-toggle{background:var(--brand);color:#ffffff;border:1px solid var(--brand);border-radius:7px;
       padding:7px 14px;font-size:12.5px;font-weight:700;cursor:pointer;display:inline-flex;
       align-items:center;gap:7px;transition:all .15s ease;box-shadow:0 1px 4px rgba(27,73,101,.15)}
  .btn-bt-toggle:hover{background:#12354a;border-color:#12354a;transform:translateY(-1px)}
  .btn-bt-toggle.is-active{background:#5b6472;border-color:#5b6472}
  .bt-summary-desc{font-size:12.5px;color:#495057;margin-top:10px;line-height:1.55;
       border-top:1px dashed var(--line);padding-top:10px}
  .bt-top-btn{background:var(--panel);color:var(--brand);border:1px solid var(--brand);border-radius:7px;
       padding:6px 12px;font-size:12.5px;font-weight:700;cursor:pointer;display:inline-flex;
       align-items:center;gap:6px;white-space:nowrap;transition:all .15s ease}
  .bt-top-btn:hover{background:var(--brand-soft)}
  .bt-top-btn.is-active{background:var(--brand);color:#fff}
  .section-bt-wrap[hidden]{display:none !important}
  /* Tombol Kembali ke Landing Page */
  .btn-back-landing{
    background:#0f2d3f;color:#fff !important;text-decoration:none !important;
    font-size:12px;font-weight:700;padding:6px 12px;border-radius:7px;
    display:inline-flex;align-items:center;gap:6px;white-space:nowrap;
    transition:all .15s ease;box-shadow:0 1px 4px rgba(0,0,0,.2);border:1px solid #081923;
  }
  .btn-back-landing:hover{background:#000;transform:translateY(-1px);color:#fff !important}
  .toc-home-bar{margin-bottom:8px;padding-bottom:6px;border-bottom:1px dashed var(--line)}
  .toc-home-link{
    display:flex;align-items:center;justify-content:center;gap:6px;
    background:var(--brand-soft);color:var(--brand) !important;
    text-decoration:none !important;font-size:11.5px;font-weight:700;
    padding:6px 10px;border-radius:6px;border:1px solid #cfdbe6;
    transition:all .15s ease;text-align:center;
  }
  .toc-home-link:hover{background:var(--brand);color:#fff !important}
  /* Panel Peta Sebaran & Navigasi Klaster 32 Urusan */
  .urusan-matrix-panel{background:var(--panel);border:2px solid var(--brand-soft);border-radius:10px;
       padding:14px 16px;margin:14px 0 22px;box-shadow:0 2px 10px rgba(27,73,101,.05)}
  .um-header{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:10px}
  .um-title-wrap strong{display:block;font-size:14.5px;color:var(--brand);margin-bottom:4px}
  .um-subtitle{display:block;font-size:12px;color:var(--muted);line-height:1.45}
  .urusan-matrix-panel .tablewrap{margin:8px 0 0;border-radius:8px;max-height:560px;overflow-y:auto}
  .urusan-matrix-table{width:100%;border-collapse:collapse;font-size:12px}
  .urusan-matrix-table thead th{position:sticky;top:0;z-index:8;background:#e5eef5;color:var(--brand);
       text-align:center;padding:7px 6px;font-size:11.5px;line-height:1.25;border:1px solid #cfdbe6}
  .urusan-matrix-table thead th:nth-child(2){text-align:left;min-width:210px}
  .urusan-matrix-table thead th small{font-weight:500;color:var(--muted);font-size:10px}
  .urusan-matrix-table td{padding:5px 7px;border:1px solid var(--line);vertical-align:middle}
  .um-group-row td{background:#f0f5f9 !important;color:var(--brand);font-weight:700;font-size:11.5px;
       text-align:left !important;padding:6px 10px;letter-spacing:.01em}
  .um-row:hover td{background:#f3f8fc !important}
  .um-row.um-active td{background:#fff8e6 !important;border-top:1.5px solid #d9822b;border-bottom:1.5px solid #d9822b}
  .um-c-kode{text-align:center;width:54px}
  .um-c-nama{text-align:left;font-weight:600}
  .um-name-link{color:var(--ink) !important;text-decoration:none;display:block;padding:2px 0}
  .um-name-link:hover{color:var(--brand) !important;text-decoration:underline}
  .um-c-num{text-align:center;width:72px;font-variant-numeric:tabular-nums}
  .um-c-tot{text-align:center;width:128px;white-space:nowrap}
  .um-cell-btn{display:inline-block;min-width:30px;padding:2px 7px;border-radius:999px;font-weight:700;
       font-size:11.5px;text-decoration:none !important;transition:transform .12s ease,box-shadow .12s ease}
  .um-cell-btn:hover{transform:translateY(-1px);box-shadow:0 2px 5px rgba(0,0,0,.12)}
  .um-sec-ii{background:#e3f2fd;color:#0d47a1;border:1px solid #bbdefb}
  .um-sec-k1{background:#fff3e0;color:#b25000;border:1px solid #ffe0b2}
  .um-sec-k2{background:#fce4ec;color:#ad1457;border:1px solid #f8bbd0}
  .um-sec-k3{background:#e8f5e9;color:#1b5e20;border:1px solid #c8e6c9}
  .um-sec-k4{background:#f3e5f5;color:#4a148c;border:1px solid #e1bee7}
  .um-zero{color:#c0c7d1;font-size:11px}
  .um-zero-warn{display:inline-block;background:#fff3cd;color:#8a5a00;border:1px solid #f0d9b5;
       border-radius:999px;padding:1px 7px;font-size:11px;font-weight:700;cursor:help}
  .um-cluster-btn{background:var(--brand-soft);color:var(--brand);border:1px solid #c2d6e5;
       border-radius:6px;padding:3px 9px;font-size:11.5px;font-weight:700;cursor:pointer;
       transition:all .15s ease;white-space:nowrap}
  .um-cluster-btn:hover{background:var(--brand);color:#fff;border-color:var(--brand)}
  .um-total-row td{background:#e8f0f5 !important;color:var(--brand);font-size:12px;border-top:2px solid var(--brand)}
  /* Cross-Link Banner di bawah Heading Huruf A-FF Bagian II */
  .urusan-xbanner{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;
       background:#f8fafd;border:1px solid #d5e2ed;border-left:4px solid var(--brand);
       border-radius:6px;padding:7px 11px;margin:8px 0 12px;font-size:12px}
  .ux-left{display:flex;align-items:center;flex-wrap:wrap;gap:6px}
  .ux-label{font-weight:700;color:var(--brand);margin-right:2px}
  .ux-pill{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:999px;
       font-size:11.5px;text-decoration:none !important;border:1px solid var(--line)}
  .ux-ii{background:#e3f2fd;color:#0d47a1;border-color:#bbdefb}
  .ux-k1{background:#fff3e0;color:#b25000;border-color:#ffe0b2}
  .ux-k2{background:#fce4ec;color:#ad1457;border-color:#f8bbd0}
  .ux-k3{background:#e8f5e9;color:#1b5e20;border-color:#c8e6c9}
  .ux-k4{background:#f3e5f5;color:#4a148c;border-color:#e1bee7}
  a.ux-pill:hover{filter:brightness(.95);box-shadow:0 1px 4px rgba(0,0,0,.08)}
  .ux-focus-btn{background:var(--brand);color:#fff;border:1px solid var(--brand);border-radius:6px;
       padding:4px 10px;font-size:11.5px;font-weight:700;cursor:pointer;white-space:nowrap;transition:all .15s ease}
  .ux-focus-btn:hover{background:#12354a}
  /* Sticky Focus Bar saat Mode Fokus Klaster Urusan Aktif */
  .uf-bar{position:sticky;top:52px;z-index:25;background:#fff9eb;border:2px solid #e0a800;
       border-radius:10px;padding:10px 14px;margin:0 0 18px;box-shadow:0 6px 18px rgba(0,0,0,.1);
       display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
  .uf-info{display:flex;flex-direction:column;gap:4px;min-width:240px}
  .uf-title{font-size:13.5px;font-weight:700;color:#5c3c00;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
  .uf-badge{background:var(--brand);color:#fff;padding:1px 8px;border-radius:999px;font-size:11.5px}
  .uf-sub{font-size:11.5px;color:#6b531c}
  .uf-jumps{display:flex;align-items:center;flex-wrap:wrap;gap:5px}
  .uf-jump-btn{background:#fff;color:var(--brand);border:1px solid #d4c08b;border-radius:6px;
       padding:4px 9px;font-size:11.5px;font-weight:600;cursor:pointer;text-decoration:none !important;
       transition:all .15s ease}
  .uf-jump-btn:hover{background:var(--brand);color:#fff;border-color:var(--brand)}
  .uf-jump-btn.uf-empty{opacity:.45;cursor: default;pointer-events:none}
  .uf-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
  .uf-peta-btn{background:#fff;color:var(--brand);border:1px solid var(--brand);border-radius:6px;
       padding:5px 10px;font-size:12px;font-weight:700;cursor:pointer}
  .uf-peta-btn:hover{background:var(--brand-soft)}
  .uf-reset-btn{background:var(--accent);color:#fff;border:1px solid var(--accent);border-radius:6px;
       padding:5px 11px;font-size:12px;font-weight:700;cursor:pointer;box-shadow:0 2px 6px rgba(193,18,31,.25)}
  .uf-reset-btn:hover{background:#9b0e18}
  /* Modal Peta 32 Urusan */
  .um-modal-backdrop{position:fixed;inset:0;z-index:80;background:rgba(15,23,42,.55);
       display:flex;align-items:center;justify-content:center;padding:20px}
  .um-modal{background:var(--panel);border-radius:12px;max-width:1180px;width:100%;max-height:88vh;
       display:flex;flex-direction:column;box-shadow:0 16px 40px rgba(0,0,0,.28);overflow:hidden}
  .um-modal-head{display:flex;align-items:center;justify-content:space-between;padding:12px 18px;
       background:var(--brand);color:#fff}
  .um-modal-head strong{font-size:14.5px}
  .um-modal-close{background:rgba(255,255,255,.16);color:#fff;border:1px solid rgba(255,255,255,.3);
       border-radius:6px;padding:4px 10px;font-size:12px;font-weight:700;cursor:pointer}
  .um-modal-close:hover{background:rgba(255,255,255,.28)}
  .um-modal-body{padding:14px 18px;overflow-y:auto;flex:1}
  .um-modal-body .urusan-matrix-panel{margin:0;border:0;padding:0;box-shadow:none}
  .um-modal-body .urusan-matrix-panel .tablewrap{max-height:68vh}
  @media (max-width:1180px){
    .k1-table{min-width:0;width:100%;table-layout:auto}
    .k1-table thead{display:none}
    .k1-table tbody{display:block;width:100%}
    .k1-table tbody tr{display:block;width:100%;border:1px solid var(--line);border-radius:8px;
       margin:10px 0;padding:8px 10px;background:var(--panel)}
    .k1-table td{display:block;width:auto;max-width:100%;border:0;padding:5px 2px}
    .k1-table td::before{content:attr(data-label);display:block;font-weight:700;color:var(--brand);
       font-size:10.5px;text-transform:uppercase;letter-spacing:.02em;margin-bottom:3px}
    td .nk-list{grid-template-columns:2em minmax(0,1fr)}
    td .nk-list.nk-l1{padding-left:1.2em}
    td .nk-list.nk-l2{padding-left:2.4em}
    td .nk-list.nk-l3{padding-left:3.4em}
    td .nk-list.nk-l4{padding-left:4.4em}
  }
  @media (max-width:900px){
    nav#toc{display:none} main#doc{padding:16px}
    thead th{position:static}
  }
  @media print{
    header.topbar,nav#toc,#totop{display:none}
    main#doc{padding:0;max-width:none} .tablewrap{border:0;overflow:visible}
    thead th{position:static}
    .k1-table{min-width:0;table-layout:auto}
    details{display:block}
    details>summary{list-style:none}
    td .nk{orphans:3;widows:3;break-inside:avoid}
    tr{break-inside:avoid}
  }
</style>
</head>
<body>
<header class="topbar">
  <a href="/" class="btn-back-landing" title="Kembali ke Landing Page (Pemetaan Komprehensif)">⇦ Beranda Landing Page</a>
  <h1>Naskah Persandingan Materi Muatan UU No. 23 Tahun 2014 dan Harmonisasi Norma</h1>
  <span class="meta">__META__</span>
  <span class="grow"></span>
  <button type="button" id="btn-topbar-bt" class="bt-top-btn" title="Buka/Tutup Persandingan Norma Batang Tubuh (157 Butir Usulan)">📜 Batang Tubuh: Sembunyi</button>
  <button type="button" id="btn-open-peta" class="peta-top-btn" title="Buka Peta Sebaran &amp; Navigasi Klaster 32 Urusan Konkuren">🗺️ Peta 32 Urusan</button>
  <label class="search">
    <input id="q" type="search" placeholder="Cari pasal / sub-urusan / instansi / kata kunci…">
    <span class="count" id="count"></span>
  </label>
</header>
<div class="layout">
  <nav id="toc" aria-label="Daftar Isi Naskah">
    <div class="toc-toolbar">
      <div class="toc-home-bar">
        <a href="/" class="toc-home-link" title="Kembali ke Landing Page Utama (Pemetaan Komprehensif)">⇦ Beranda Landing Page</a>
      </div>
      <div class="toc-top-row">
        <span class="toc-title">Navigasi Naskah</span>
        <div class="toc-actions">
          <button type="button" id="toc-btn-expand" class="toc-btn" title="Buka seluruh sub-bagian">Buka Semua</button>
          <button type="button" id="toc-btn-collapse" class="toc-btn" title="Tutup seluruh sub-bagian">Tutup Semua</button>
        </div>
      </div>
      <div class="toc-search-wrap">
        <input id="toc-q" type="search" placeholder="Saring judul navigasi…" autocomplete="off" aria-label="Saring navigasi">
      </div>
    </div>
    <div class="toc-tree">
__TOC__
    </div>
  </nav>
  <main id="doc"><div id="urusan-focus-bar" class="uf-bar uf-hide" role="region" aria-label="Filter Klaster Urusan Aktif"></div>__BODY____FOOTER__</main>
</div>
<div id="um-modal-backdrop" class="um-modal-backdrop uf-hide" role="dialog" aria-modal="true" aria-label="Peta Sebaran 32 Urusan Konkuren">
  <div class="um-modal">
    <div class="um-modal-head">
      <strong>🗺️ Pilih Klaster Urusan Pemerintahan (Bagian II &amp; K1–K4)</strong>
      <button type="button" id="um-modal-close" class="um-modal-close">✕ Tutup (Esc)</button>
    </div>
    <div id="um-modal-body" class="um-modal-body"></div>
  </div>
</div>
<button id="totop" title="Ke atas">↑</button>
<script>
(function(){
  var q=document.getElementById('q'), count=document.getElementById('count');
  var rows=[].slice.call(document.querySelectorAll('main#doc table:not(.urusan-matrix-table) tbody tr'));
  var tables=[].slice.call(document.querySelectorAll('main#doc table:not(.urusan-matrix-table)'));
  function filter(){
    var s=(q.value||'').trim().toLowerCase(); var shown=0;
    rows.forEach(function(tr){
      if(tr.classList.contains('uf-hide')){
        tr.classList.remove('hidden');
        return;
      }
      var hit = !s || tr.innerText.toLowerCase().indexOf(s)>-1;
      tr.classList.toggle('hidden', !hit); if(hit) shown++;
    });
    tables.forEach(function(t){
      var wrap=t.closest('.tablewrap');
      if(!wrap || wrap.classList.contains('uf-hide')) return;
      var vis=t.querySelectorAll('tbody tr:not(.hidden):not(.uf-hide)').length;
      wrap.classList.toggle('hidden', !!s && vis===0);
    });
    count.textContent = s ? (shown+' baris cocok') : '';
    if(s && secBt && secBt.hasAttribute('hidden')){
      var btMatches = secBt.querySelectorAll('tbody tr:not(.hidden):not(.uf-hide)').length;
      if(btMatches > 0) setBatangTubuhVisible(true, false);
    }
  }
  q.addEventListener('input', filter);
  document.addEventListener('keydown', function(e){
    if(e.key==='/'&&document.activeElement!==q&&document.activeElement!==document.getElementById('toc-q')){
      e.preventDefault();q.focus();
    }
  });

  // =========================================================================
  // Klaster Urusan In-Place Focus Engine (Perilaku 1: Bagian II + K1..K4)
  // =========================================================================
  var docMain = document.getElementById('doc');
  var ufBar = document.getElementById('urusan-focus-bar');
  var modalBackdrop = document.getElementById('um-modal-backdrop');
  var modalBody = document.getElementById('um-modal-body');
  var modalClose = document.getElementById('um-modal-close');
  var btnOpenPeta = document.getElementById('btn-open-peta');
  var activeUrusan = null;
  var includeRelatedBT = false;
  var urusanMeta = {};

  // Ekstrak metadata statistik 32 urusan (+ LINTAS) dari tabel peta
  document.querySelectorAll('#peta-klaster-urusan tr.um-row').forEach(function(tr){
    var kd = tr.getAttribute('data-urusan-row');
    if(!kd) return;
    var link = tr.querySelector('.um-name-link');
    var nama = link ? (link.getAttribute('data-urusan-nama') || link.textContent.trim()) : kd;
    var nums = tr.querySelectorAll('td.um-c-num');
    function parseCnt(td){
      if(!td) return 0;
      var b = td.querySelector('.um-cell-btn');
      return b ? (parseInt(b.textContent.trim(), 10) || 0) : 0;
    }
    var cII = parseCnt(nums[0]), cK1 = parseCnt(nums[1]), cK2 = parseCnt(nums[2]),
        cK3 = parseCnt(nums[3]), cK4 = parseCnt(nums[4]);
    urusanMeta[kd] = {
      kode: kd,
      nama: nama,
      II: cII, K1: cK1, K2: cK2, K3: cK3, K4: cK4,
      total: cII + cK1 + cK2 + cK3 + cK4
    };
  });

  // Tandai struktur DOM pada main#doc per seksi & per urusan di Bagian II
  var curSec = 'intro';
  var curB2Urusan = null;
  var curB2KlasterH3 = null;
  var b2KlasterMap = [];
  var children = [].slice.call(docMain.children);
  children.forEach(function(el){
    if(el.id === 'urusan-focus-bar' || el.id === 'jejak') return;
    if(el.tagName === 'H1'){
      el.setAttribute('data-uf-sec', 'intro');
      return;
    }
    if(el.tagName === 'H2'){
      var h2txt = el.textContent || '';
      if(el.querySelector('#bagian-i') || el.id === 'bagian-i') curSec = 'bagian-i';
      else if(el.querySelector('#bagian-ii') || el.id === 'bagian-ii') curSec = 'bagian-ii';
      else if(el.querySelector('#k1') || el.id.indexOf('bagian-k1') > -1) curSec = 'k1';
      else if(el.querySelector('#k2') || el.id.indexOf('bagian-k2') > -1) curSec = 'k2';
      else if(el.querySelector('#k3') || el.id.indexOf('bagian-k3') > -1) curSec = 'k3';
      else if(el.querySelector('#k4') || el.id.indexOf('bagian-k4') > -1) curSec = 'k4';
      else if(h2txt.indexOf('Konsolidasi Inventarisasi') > -1) curSec = 'rekonsiliasi';
      else curSec = 'intro';
      curB2Urusan = null;
      curB2KlasterH3 = null;
      el.setAttribute('data-uf-sec', curSec);
      return;
    }
    el.setAttribute('data-uf-sec', curSec);
    if(curSec === 'bagian-i' && el.classList.contains('tablewrap')){
      el.querySelectorAll('tbody tr').forEach(function(tr){
        tr.setAttribute('data-urusan', 'BT');
        var aRel = tr.querySelector('a[data-related-urusan]');
        if(aRel) tr.setAttribute('data-related-urusan', aRel.getAttribute('data-related-urusan'));
      });
    }
    if(curSec === 'bagian-ii'){
      if(el.tagName === 'H3'){
        curB2Urusan = null;
        if((el.textContent || '').indexOf('KLASTER ') > -1){
          curB2KlasterH3 = {el: el, urusanSet: {}};
          b2KlasterMap.push(curB2KlasterH3);
          el.setAttribute('data-uf-b2-role', 'klaster-h3');
        } else {
          curB2KlasterH3 = null;
          el.setAttribute('data-uf-b2-role', 'nav-h3');
        }
        return;
      }
      if(el.tagName === 'H4'){
        var aHuruf = el.querySelector('a[id^="huruf-"]');
        var mId = aHuruf ? aHuruf.id : (el.id || '');
        var m = mId.match(/^huruf-([a-z]+)$/i);
        if(m){
          curB2Urusan = m[1].toUpperCase();
          el.setAttribute('data-uf-b2-urusan', curB2Urusan);
          if(curB2KlasterH3) curB2KlasterH3.urusanSet[curB2Urusan] = true;
        }
        return;
      }
      if(el.tagName === 'HR'){
        curB2Urusan = null;
        el.setAttribute('data-uf-b2-role', 'hr');
        return;
      }
      if(curB2Urusan){
        el.setAttribute('data-uf-b2-urusan', curB2Urusan);
        if(el.classList.contains('tablewrap')){
          el.querySelectorAll('tbody tr').forEach(function(tr){
            tr.setAttribute('data-urusan', curB2Urusan);
          });
        }
      } else {
        el.setAttribute('data-uf-b2-role', 'intro');
      }
    }
  });

  function countRelatedBTRows(kode){
    var n = 0;
    docMain.querySelectorAll('tr[data-related-urusan]').forEach(function(tr){
      if(tr.getAttribute('data-related-urusan') === kode) n++;
    });
    return n;
  }

  function updateSectionVisibilityForK(secName, kode){
    var secEls = children.filter(function(el){
      return el.getAttribute('data-uf-sec') === secName && el.id !== 'urusan-focus-bar' && el.id !== 'jejak';
    });
    if(!secEls.length) return 0;
    var totalMatchedRows = 0;

    // 1. Saring baris tr dan .tablewrap di seksi ini
    secEls.forEach(function(el){
      if(el.classList.contains('tablewrap')){
        var trs = [].slice.call(el.querySelectorAll('tbody tr'));
        var visCount = 0;
        trs.forEach(function(tr){
          var u = tr.getAttribute('data-urusan') || '';
          var rel = tr.getAttribute('data-related-urusan') || '';
          var match = (u === kode) || (includeRelatedBT && rel === kode);
          tr.classList.toggle('uf-hide', !match);
          if(match) visCount++;
        });
        el.classList.toggle('uf-hide', visCount === 0);
        totalMatchedRows += visCount;
      }
    });

    // Jika seksi ini sama sekali tidak punya baris untuk urusan `kode`, sembunyikan seluruh seksi
    if(totalMatchedRows === 0){
      secEls.forEach(function(el){ el.classList.add('uf-hide'); });
      return 0;
    }

    // 2. Sembunyikan elemen pengantar/navigasi/blockquote/hr/p di seksi K1..K4 saat mode fokus
    secEls.forEach(function(el){
      if(el.tagName === 'H2'){
        el.classList.remove('uf-hide');
      } else if(el.tagName === 'H3' || el.tagName === 'H4'){
        el.classList.add('uf-hide');
      } else if(!el.classList.contains('tablewrap')){
        el.classList.add('uf-hide');
      }
    });

    // 3. Tampilkan H3 dan H4 yang membawahi .tablewrap yang terlihat
    var curH3 = null, curH4 = null;
    secEls.forEach(function(el){
      if(el.tagName === 'H3'){ curH3 = el; curH4 = null; }
      else if(el.tagName === 'H4'){ curH4 = el; }
      else if(el.classList.contains('tablewrap') && !el.classList.contains('uf-hide')){
        if(curH3) curH3.classList.remove('uf-hide');
        if(curH4) curH4.classList.remove('uf-hide');
      }
    });
    return totalMatchedRows;
  }

  function renderFocusBar(kode, counts){
    var meta = urusanMeta[kode] || {kode: kode, nama: kode, II: counts.II, K1: counts.K1, K2: counts.K2, K3: counts.K3, K4: counts.K4, total: counts.total};
    var titleLabel = (kode === 'LINTAS')
      ? '🌐 Klaster Lintas Bidang & Nomenklatur Baru'
      : ('📌 Mode Fokus Klaster Urusan — Huruf ' + kode + ': Bidang ' + meta.nama);

    function jumpBtn(secKey, label, cnt){
      var cls = 'uf-jump-btn' + (cnt > 0 ? '' : ' uf-empty');
      return '<button type="button" class="' + cls + '" data-uf-scroll="' + secKey + '">' + label + ': <b>' + cnt + '</b></button>';
    }

    var relBtnHtml = '';
    if(counts.relBT > 0){
      var relLabel = includeRelatedBT
        ? ('🔗 Sembunyikan Pasal Batang Tubuh Terkait (' + counts.relBT + ')')
        : ('🔗 + Sertakan Pasal Batang Tubuh Terkait (' + counts.relBT + ')');
      relBtnHtml = '<button type="button" class="uf-peta-btn" id="uf-btn-rel-bt">' + relLabel + '</button>';
    }

    ufBar.innerHTML =
      '<div class="uf-info">' +
        '<div class="uf-title">' +
          '<span>' + titleLabel + '</span>' +
          '<span class="uf-badge">' + counts.total + ' Butir Terkumpul</span>' +
        '</div>' +
        '<div class="uf-sub">Menampilkan secara berurutan seluruh materi urusan ini dari <b>Bagian II (Sanding Norma)</b> hingga <b>Klaster K1, K2, K3, dan K4</b> dalam satu halaman.</div>' +
      '</div>' +
      '<div class="uf-jumps">' +
        (includeRelatedBT && counts.I > 0 ? jumpBtn('bagian-i', '📜 Bag. I (Pasal)', counts.I) : '') +
        jumpBtn('bagian-ii', '📜 Bag. II', counts.II) +
        jumpBtn('k1', '🔎 Bag. K1', counts.K1) +
        jumpBtn('k2', '📚 Bag. K2', counts.K2) +
        jumpBtn('k3', '⚖️ Bag. K3', counts.K3) +
        jumpBtn('k4', '🗂️ Bag. K4', counts.K4) +
      '</div>' +
      '<div class="uf-actions">' +
        relBtnHtml +
        '<button type="button" class="uf-peta-btn" id="uf-btn-peta">🗺️ Ganti Urusan</button>' +
        '<button type="button" class="uf-reset-btn" id="uf-btn-reset">✕ Tampilkan Seluruh Naskah (Esc)</button>' +
      '</div>';
    ufBar.classList.remove('uf-hide');

    var btnReset = document.getElementById('uf-btn-reset');
    if(btnReset) btnReset.addEventListener('click', function(){ clearUrusanFocus(true); });
    var btnPeta = document.getElementById('uf-btn-peta');
    if(btnPeta) btnPeta.addEventListener('click', openPetaModal);
    var btnRel = document.getElementById('uf-btn-rel-bt');
    if(btnRel){
      btnRel.addEventListener('click', function(){
        includeRelatedBT = !includeRelatedBT;
        setUrusanFocus(kode, includeRelatedBT ? 'bagian-i' : 'bagian-ii');
      });
    }

    ufBar.querySelectorAll('[data-uf-scroll]').forEach(function(btn){
      btn.addEventListener('click', function(){
        var targetSec = btn.getAttribute('data-uf-scroll');
        scrollToFocusedSection(targetSec);
      });
    });
  }

  function scrollToFocusedSection(secKey){
    var targetEl = null;
    if(secKey === 'bagian-i'){
      targetEl = docMain.querySelector('h2[data-uf-sec="bagian-i"]:not(.uf-hide)');
    } else if(secKey === 'ii' || secKey === 'bagian-ii'){
      targetEl = docMain.querySelector('h2[data-uf-sec="bagian-ii"]:not(.uf-hide)');
    } else if(secKey === 'k1' || secKey === 'k2' || secKey === 'k3' || secKey === 'k4'){
      targetEl = docMain.querySelector('h2[data-uf-sec="' + secKey + '"]:not(.uf-hide)');
    }
    if(targetEl){
      targetEl.scrollIntoView({behavior: 'smooth', block: 'start'});
    } else {
      window.scrollTo({top: 0, behavior: 'smooth'});
    }
  }

  function highlightActiveRowInMatrices(kode){
    document.querySelectorAll('tr.um-row').forEach(function(tr){
      tr.classList.toggle('um-active', !!kode && tr.getAttribute('data-urusan-row') === kode);
    });
  }

  function setUrusanFocus(kode, jumpSec){
    if(!kode) return;
    kode = kode.toUpperCase();
    if(activeUrusan !== kode) includeRelatedBT = false;
    activeUrusan = kode;
    closePetaModal();

    // 1. Sembunyikan seksi non-urusan (intro, rekonsiliasi) & saring Bagian I bila includeRelatedBT aktif
    children.forEach(function(el){
      var sec = el.getAttribute('data-uf-sec');
      if(sec === 'intro' || sec === 'rekonsiliasi'){
        el.classList.add('uf-hide');
      }
    });
    var cI = includeRelatedBT ? updateSectionVisibilityForK('bagian-i', kode) : 0;
    if(!includeRelatedBT){
      children.forEach(function(el){
        if(el.getAttribute('data-uf-sec') === 'bagian-i') el.classList.add('uf-hide');
      });
    }

    // 2. Saring Bagian II
    var b2Count = 0;
    children.forEach(function(el){
      if(el.getAttribute('data-uf-sec') !== 'bagian-ii') return;
      if(el.tagName === 'H2'){
        el.classList.toggle('uf-hide', kode === 'LINTAS');
        return;
      }
      var u = el.getAttribute('data-uf-b2-urusan');
      if(u){
        var match = (u === kode);
        el.classList.toggle('uf-hide', !match);
        if(el.classList.contains('tablewrap')){
          el.querySelectorAll('tbody tr').forEach(function(tr){
            tr.classList.toggle('uf-hide', !match);
            if(match) b2Count++;
          });
        }
      } else {
        el.classList.add('uf-hide');
      }
    });
    b2KlasterMap.forEach(function(kObj){
      kObj.el.classList.toggle('uf-hide', !kObj.urusanSet[kode]);
    });

    // 3. Saring Bagian K1, K2, K3, K4
    var cK1 = updateSectionVisibilityForK('k1', kode);
    var cK2 = updateSectionVisibilityForK('k2', kode);
    var cK3 = updateSectionVisibilityForK('k3', kode);
    var cK4 = updateSectionVisibilityForK('k4', kode);

    var counts = {
      I: cI,
      II: b2Count,
      K1: cK1,
      K2: cK2,
      K3: cK3,
      K4: cK4,
      relBT: countRelatedBTRows(kode),
      total: cI + b2Count + cK1 + cK2 + cK3 + cK4
    };

    renderFocusBar(kode, counts);
    highlightActiveRowInMatrices(kode);
    filter(); // sinkronkan dengan kotak pencarian kata kunci bila ada

    try {
      history.replaceState(null, '', '#klaster-' + kode.toLowerCase());
    } catch(err){}

    if(jumpSec && jumpSec !== 'ii' && jumpSec !== 'bagian-ii'){
      setTimeout(function(){ scrollToFocusedSection(jumpSec); }, 40);
    } else {
      window.scrollTo({top: 0, behavior: 'smooth'});
    }
  }

  function clearUrusanFocus(scrollToMatrix){
    if(!activeUrusan) return;
    activeUrusan = null;
    ufBar.classList.add('uf-hide');
    ufBar.innerHTML = '';

    docMain.querySelectorAll('.uf-hide').forEach(function(el){
      if(el.id !== 'urusan-focus-bar'){
        el.classList.remove('uf-hide');
      }
    });
    highlightActiveRowInMatrices(null);
    filter();

    try {
      history.replaceState(null, '', window.location.pathname + window.location.search);
    } catch(err){}

    if(scrollToMatrix){
      var peta = document.getElementById('peta-klaster-urusan');
      if(peta) peta.scrollIntoView({behavior: 'smooth', block: 'start'});
    }
  }

  function openPetaModal(){
    if(!modalBackdrop || !modalBody) return;
    var srcPanel = document.getElementById('peta-klaster-urusan');
    if(srcPanel && !modalBody.children.length){
      var clone = srcPanel.cloneNode(true);
      clone.id = 'peta-klaster-urusan-modal';
      modalBody.appendChild(clone);
    }
    highlightActiveRowInMatrices(activeUrusan);
    modalBackdrop.classList.remove('uf-hide');
  }

  function closePetaModal(){
    if(modalBackdrop) modalBackdrop.classList.add('uf-hide');
  }

  if(btnOpenPeta) btnOpenPeta.addEventListener('click', openPetaModal);
  if(modalClose) modalClose.addEventListener('click', closePetaModal);
  if(modalBackdrop){
    modalBackdrop.addEventListener('click', function(e){
      if(e.target === modalBackdrop) closePetaModal();
    });
  }

  // Delegasi klik pada semua tombol/tautan [data-focus-urusan] (baik di halaman maupun di modal)
  document.addEventListener('click', function(e){
    var trigger = e.target.closest ? e.target.closest('[data-focus-urusan]') : null;
    if(!trigger) return;
    var kode = trigger.getAttribute('data-focus-urusan');
    if(!kode) return;
    e.preventDefault();
    var jumpSec = trigger.getAttribute('data-jump-sec') || 'ii';
    setUrusanFocus(kode, jumpSec);
  });

  // Bila pengguna mengklik tautan navigasi TOC di sidebar kiri saat mode fokus aktif,
  // otomatis tampilkan kembali seluruh naskah agar target heading tidak tersembunyi.
  document.querySelectorAll('nav#toc a').forEach(function(a){
    a.addEventListener('click', function(){
      if(activeUrusan) clearUrusanFocus(false);
    });
  });

  document.addEventListener('keydown', function(e){
    if(e.key === 'Escape'){
      if(modalBackdrop && !modalBackdrop.classList.contains('uf-hide')){
        closePetaModal();
      } else if(activeUrusan){
        clearUrusanFocus(false);
      }
    }
  });

  // Dukungan deep-link URL hash #klaster-{kode} saat halaman dibuka
  var initHash = decodeURIComponent((location.hash || '').slice(1));
  var mKlaster = initHash.match(/^klaster-([a-z]+)$/i);
  if(mKlaster){
    setTimeout(function(){ setUrusanFocus(mKlaster[1].toUpperCase(), 'ii'); }, 50);
  }

  // TOC Hierarchical Collapsible Engine
  var tocBranches=[].slice.call(document.querySelectorAll('nav#toc .toc-branch'));
  tocBranches.forEach(function(b){
    var btn=b.querySelector(':scope > .toc-row .toc-toggle');
    if(btn){
      btn.addEventListener('click', function(e){
        e.stopPropagation();
        var isCol = b.classList.contains('collapsed');
        b.classList.toggle('collapsed', !isCol);
        b.classList.toggle('expanded', isCol);
        btn.setAttribute('aria-expanded', isCol ? 'true' : 'false');
      });
    }
  });

  var btnExp=document.getElementById('toc-btn-expand');
  if(btnExp){
    btnExp.addEventListener('click', function(){
      tocBranches.forEach(function(b){
        b.classList.remove('collapsed');
        b.classList.add('expanded');
        var btn=b.querySelector(':scope > .toc-row .toc-toggle');
        if(btn) btn.setAttribute('aria-expanded', 'true');
      });
    });
  }

  var btnCol=document.getElementById('toc-btn-collapse');
  if(btnCol){
    btnCol.addEventListener('click', function(){
      tocBranches.forEach(function(b){
        b.classList.add('collapsed');
        b.classList.remove('expanded');
        var btn=b.querySelector(':scope > .toc-row .toc-toggle');
        if(btn) btn.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // TOC Quick Filter
  var tocQ=document.getElementById('toc-q');
  if(tocQ){
    tocQ.addEventListener('input', function(){
      var s=(this.value||'').trim().toLowerCase();
      var allNodes=[].slice.call(document.querySelectorAll('nav#toc .toc-node'));
      if(!s){
        allNodes.forEach(function(n){
          n.classList.remove('toc-match', 'toc-hide');
        });
        document.querySelectorAll('nav#toc .toc-branch.lvl2').forEach(function(b){
          b.classList.remove('collapsed'); b.classList.add('expanded');
          var t=b.querySelector(':scope > .toc-row .toc-toggle'); if(t) t.setAttribute('aria-expanded', 'true');
        });
        document.querySelectorAll('nav#toc .toc-branch.lvl3').forEach(function(b){
          b.classList.add('collapsed'); b.classList.remove('expanded');
          var t=b.querySelector(':scope > .toc-row .toc-toggle'); if(t) t.setAttribute('aria-expanded', 'false');
        });
        return;
      }
      allNodes.forEach(function(n){
        var a=n.querySelector(':scope > .toc-row a');
        var hit=a && a.textContent.toLowerCase().indexOf(s)>-1;
        n.classList.toggle('toc-match', hit);
        n.classList.toggle('toc-hide', !hit);
      });
      document.querySelectorAll('nav#toc .toc-node.toc-match').forEach(function(m){
        var p=m.parentElement ? m.parentElement.closest('.toc-branch') : null;
        while(p && p.closest('nav#toc')){
          p.classList.remove('toc-hide', 'collapsed');
          p.classList.add('expanded');
          var t=p.querySelector(':scope > .toc-row .toc-toggle');
          if(t) t.setAttribute('aria-expanded', 'true');
          p=p.parentElement ? p.parentElement.closest('.toc-branch') : null;
        }
      });
    });
  }

  function expandAncestors(a){
    if(!a) return;
    var p=a.closest('.toc-branch');
    while(p && p.closest('nav#toc')){
      if(p.classList.contains('collapsed')){
        p.classList.remove('collapsed');
        p.classList.add('expanded');
        var t=p.querySelector(':scope > .toc-row .toc-toggle');
        if(t) t.setAttribute('aria-expanded', 'true');
      }
      p=p.parentElement ? p.parentElement.closest('.toc-branch') : null;
    }
  }

  var links=[].slice.call(document.querySelectorAll('nav#toc a'));
  var map={}; links.forEach(function(a){ var id=a.getAttribute('href').slice(1); if(id) map[id]=a; });
  var heads=[].slice.call(document.querySelectorAll('main#doc h2, main#doc h3, main#doc h4'));
  var io=new IntersectionObserver(function(es){
    es.forEach(function(en){
      if(en.isIntersecting){
        links.forEach(function(l){l.classList.remove('active')});
        var a=map[en.target.id];
        if(a){
          a.classList.add('active');
          expandAncestors(a);
        }
      }
    });
  },{rootMargin:'-50px 0px -70% 0px', threshold:0});
  heads.forEach(function(h){ if(h.id) io.observe(h); });

  // =========================================================================
  // Kontrol Batang Tubuh (Default: Hidden)
  // =========================================================================
  var secBt = document.getElementById('section-batang-tubuh');
  var btnToggleBt = document.getElementById('btn-toggle-batang-tubuh');
  var btnTopbarBt = document.getElementById('btn-topbar-bt');
  var btStatusLabel = document.getElementById('bt-status-label');
  var btnBtText = document.getElementById('btn-bt-text');
  var tocBtBranch = document.querySelector('.toc-branch[data-id="bagian-i-persandingan-norma-batang-tubuh"]');

  function setBatangTubuhVisible(show, shouldScroll){
    if(!secBt) return;
    if(show){
      secBt.removeAttribute('hidden');
      if(btnToggleBt){
        btnToggleBt.setAttribute('aria-expanded', 'true');
        btnToggleBt.classList.add('is-active');
        if(btnBtText) btnBtText.textContent = 'Sembunyikan Batang Tubuh';
      }
      if(btnTopbarBt){
        btnTopbarBt.classList.add('is-active');
        btnTopbarBt.textContent = '📜 Batang Tubuh: Tampil';
      }
      if(btStatusLabel) btStatusLabel.textContent = 'Terbuka';
      if(tocBtBranch && tocBtBranch.classList.contains('collapsed')){
        tocBtBranch.classList.remove('collapsed');
        tocBtBranch.classList.add('expanded');
        var t = tocBtBranch.querySelector(':scope > .toc-row .toc-toggle');
        if(t) t.setAttribute('aria-expanded', 'true');
      }
      if(shouldScroll){
        secBt.scrollIntoView({behavior: 'smooth', block: 'start'});
      }
    } else {
      secBt.setAttribute('hidden', '');
      if(btnToggleBt){
        btnToggleBt.setAttribute('aria-expanded', 'false');
        btnToggleBt.classList.remove('is-active');
        if(btnBtText) btnBtText.textContent = 'Tampilkan Batang Tubuh (157 Butir)';
      }
      if(btnTopbarBt){
        btnTopbarBt.classList.remove('is-active');
        btnTopbarBt.textContent = '📜 Batang Tubuh: Sembunyi';
      }
      if(btStatusLabel) btStatusLabel.textContent = 'Tersembunyi secara Default';
      if(tocBtBranch && tocBtBranch.classList.contains('expanded')){
        tocBtBranch.classList.remove('expanded');
        tocBtBranch.classList.add('collapsed');
        var t = tocBtBranch.querySelector(':scope > .toc-row .toc-toggle');
        if(t) t.setAttribute('aria-expanded', 'false');
      }
    }
  }

  if(btnToggleBt){
    btnToggleBt.addEventListener('click', function(){
      var isHidden = secBt.hasAttribute('hidden');
      setBatangTubuhVisible(isHidden, isHidden);
    });
  }
  if(btnTopbarBt){
    btnTopbarBt.addEventListener('click', function(){
      var isHidden = secBt.hasAttribute('hidden');
      setBatangTubuhVisible(isHidden, isHidden);
    });
  }

  links.forEach(function(a){
    a.addEventListener('click', function(e){
      expandAncestors(a);
      var href = a.getAttribute('href') || '';
      var targetId = href.startsWith('#') ? href.slice(1) : '';
      if(!targetId) return;
      var targetEl = document.getElementById(targetId);
      if(targetEl){
        if(secBt && secBt.contains(targetEl)){
          if(secBt.hasAttribute('hidden')){
            setBatangTubuhVisible(true, false);
          }
        }
        e.preventDefault();
        history.pushState(null, '', '#' + targetId);
        setTimeout(function(){
          targetEl.scrollIntoView({behavior: 'smooth', block: 'start'});
          sorotTarget();
        }, 50);
      }
    });
  });

  var top=document.getElementById('totop');
  window.addEventListener('scroll', function(){ top.classList.toggle('show', window.scrollY>500); });
  top.addEventListener('click', function(){ window.scrollTo({top:0,behavior:'smooth'}); });

  function sorotTarget(){
    var id=decodeURIComponent((location.hash||'').slice(1)); if(!id) return;
    var el=document.getElementById(id); if(!el) return;
    if(secBt && secBt.contains(el)){
      if(secBt.hasAttribute('hidden')){
        setBatangTubuhVisible(true, false);
      }
    }
    setTimeout(function(){
      el.scrollIntoView({behavior: 'smooth', block: 'start'});
    }, 60);
    var tr=el.closest('tr')||el;
    tr.classList.add('baris-target');
    setTimeout(function(){ tr.classList.remove('baris-target'); }, 2600);
    var a=map[id];
    if(a){
      links.forEach(function(l){l.classList.remove('active')});
      a.classList.add('active');
      expandAncestors(a);
    }
  }
  window.addEventListener('hashchange', sorotTarget);
  document.querySelectorAll('a.ref-internal').forEach(function(a){
    a.addEventListener('click', function(){ setTimeout(sorotTarget, 60); });
  });
  if(location.hash) sorotTarget();
})();
</script>
</body>
</html>
"""


FOOTER = """
<!-- INTERNAL-ONLY-START -->
<footer id="jejak" style="margin-top:44px;padding-top:16px;border-top:2px solid #e3e7ee;color:#5b6472;font-size:12.5px">
  <h3 style="color:#1b4965;margin:0 0 8px">🧭 Jejak Dokumentasi &amp; Pipeline (untuk agen lain)</h3>
  <ol style="margin:6px 0 10px;padding-left:20px;line-height:1.7">
    <li><b>Sumber usulan (atomik):</b> <code>storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json</code> (__TOTAL__ butir; dari batch JSONL K/L &amp; Daerah).</li>
    <li><b>Enrichment bidang:</b> <code>scripts/enrich_sarmak_bidang.py</code> (turunan bidang_urusan; laporan <code>storage/reports/audit_derivasi_bidang_v4.md</code>). Dipanggil otomatis pasca <code>scripts/compile_master_dataset.py</code>.</li>
    <li><b>Generator Markdown:</b> <code>workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py</code> → <code>workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md</code>.</li>
    <li><b>Peta presentasi strict:</b> <code>workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl</code> — struktur Bagian I/II (sanding norma normatif) + Bagian K1–K4 (klaster telaah yuridis &amp; rekomendasi), rekonsiliasi 769 = 769 (zero-entity-loss).</li>
    <li><b>Renderer HTML (berkas ini):</b> <code>scripts/render_matriks_html.py</code>.</li>
    <li><b>Publikasi:</b> <code>public/manifest.json</code> (id <code>matriks-komparasi-perubahan-uu23-redline</code>) → <code>public/assets/matriks-komparasi-perubahan-uu23-redline.html</code>, via <code>python3 scripts/publish_public.py</code>.</li>
  </ol>
  <p style="margin:4px 0"><b>Baseline naskah asli:</b> <code>storage/reports/uu23_2014_naskah_asli.json</code> dan <code>storage/reports/matriks_komparasi_lampiran_uu23.json</code>. <b>Metadata surat:</b> <code>storage/reports/saran_masukan_{kl,daerah}_extracted/manifest_ekstraksi.json</code>.</p>
  <p style="margin:4px 0"><b>Rute baca:</b> dari <code>public/index.html</code> → <code>assets/matriks-komparasi-perubahan-uu23-redline.html</code>. <b>Dokumentasi pipeline lengkap:</b> <code>workspace/korespondensi-server/docs/PIPELINE_MATRIKS_KOMPARASI_REDLINE.md</code>.</p>
  <p style="margin:4px 0"><b>Digenerate:</b> __WHEN__ · Dokumen sumber __SRCLINES__ baris · Rekonsiliasi zero-entity-loss.</p>
</footer>
<!-- INTERNAL-ONLY-END -->
"""


def build_toc(toc_tokens):
    """Bangun HTML sidebar dari token TOC Python-Markdown dengan hierarki collapsible (level 2–4)."""
    def render_node(node):
        lvl = node["level"]
        nid = node["id"]
        name = node["name"]
        valid_children = [c for c in node.get("children", []) if 2 <= c["level"] <= 4]

        if not valid_children:
            return (
                f'<div class="toc-node toc-leaf lvl{lvl}" data-id="{nid}">\n'
                f'  <div class="toc-row">\n'
                f'    <span class="toc-spacer"></span>\n'
                f'    <a class="lvl{lvl}" href="#{nid}" title="{name}">{name}</a>\n'
                f'  </div>\n'
                f'</div>'
            )
        else:
            if nid == "bagian-i-persandingan-norma-batang-tubuh":
                default_state = "collapsed"
                aria_exp = "false"
            else:
                default_state = "expanded" if lvl <= 2 else "collapsed"
                aria_exp = "true" if default_state == "expanded" else "false"
            child_html = "\n".join(render_node(c) for c in valid_children)
            return (
                f'<div class="toc-node toc-branch lvl{lvl} {default_state}" data-id="{nid}">\n'
                f'  <div class="toc-row">\n'
                f'    <button type="button" class="toc-toggle" aria-expanded="{aria_exp}" title="Buka/tutup sub-bagian">\n'
                f'      <span class="toc-arrow">▾</span>\n'
                f'    </button>\n'
                f'    <a class="lvl{lvl}" href="#{nid}" title="{name}">{name}</a>\n'
                f'  </div>\n'
                f'  <div class="toc-children">\n'
                f'{child_html}\n'
                f'  </div>\n'
                f'</div>'
            )

    out = []
    def walk(nodes):
        for n in nodes:
            if n["level"] < 2:
                walk(n.get("children", []))
            elif n["level"] <= 4:
                out.append(render_node(n))

    walk(toc_tokens)
    return "\n".join(out)


def wrap_batang_tubuh(html):
    """Bungkus Bagian I (Batang Tubuh) dalam kontainer hidden secara default dengan banner kendali interaktif."""
    marker_b1 = '<h2 id="bagian-i-persandingan-norma-batang-tubuh">'
    idx_b1 = html.find(marker_b1)
    if idx_b1 == -1:
        m1 = re.search(r'<h2 id=[\"\']bagian-i[^>]*>', html)
        if m1:
            idx_b1 = m1.start()

    m2 = re.search(r'(<hr\s*/?>\s*)?<h2 id=[\"\']bagian-ii', html)
    if idx_b1 != -1 and m2:
        idx_b2 = m2.start()

        banner_html = (
            '\n<div id="bt-toggle-banner" class="bt-summary-card">\n'
            '  <div class="bt-summary-header">\n'
            '    <div class="bt-summary-title">\n'
            '      <span class="bt-badge">📜 Bagian I</span>\n'
            '      <div>\n'
            '        <h3 class="bt-title-text">Persandingan Norma Batang Tubuh UU 23/2014</h3>\n'
            '        <span class="bt-subtitle-meta">157 Butir Usulan · Bab I s.d. Bab XXVII · Status: <strong id="bt-status-label">Tersembunyi secara Default</strong></span>\n'
            '      </div>\n'
            '    </div>\n'
            '    <button type="button" id="btn-toggle-batang-tubuh" class="btn-bt-toggle" aria-expanded="false" title="Buka/tutup naskah Persandingan Batang Tubuh">\n'
            '      <span class="btn-bt-icon">👁️</span> <span id="btn-bt-text">Tampilkan Batang Tubuh (157 Butir)</span>\n'
            '    </button>\n'
            '  </div>\n'
            '  <div class="bt-summary-desc">\n'
            '    Naskah Bagian I memuat 157 butir usulan materi Batang Tubuh (Bab I s.d. Bab XXVII). Bagian ini <em>disembunyikan secara bawaan (hidden by default)</em> agar penelaahan langsung berfokus pada <strong>Bagian II &amp; Klaster 32 Urusan Pemerintahan Konkuren</strong>. Klik tombol di atas untuk membuka naskah secara lengkap.\n'
            '  </div>\n'
            '</div>\n'
            '<div id="section-batang-tubuh" class="section-bt-wrap" hidden>\n'
        )

        b1_content = html[idx_b1:idx_b2]
        close_wrap = '\n</div><!-- /#section-batang-tubuh -->\n'

        html = html[:idx_b1] + banner_html + b1_content + close_wrap + html[idx_b2:]
    return html


def postprocess(html):
    """Bungkus setiap <table> dalam .tablewrap dan bungkus Bagian I agar hidden by default."""
    html = re.sub(r"(<table\b[^>]*>)", r'<div class="tablewrap">\1', html).replace("</table>", "</table></div>")
    html = wrap_batang_tubuh(html)
    return html


def redact_pii(html):
    """Redaksi PII untuk kanal publik: NIP/NIK/rekening (16+ digit atau berspasi),
    email, telepon seluler, dan telepon kantor berkode area."""
    html = re.sub(r"\b\d{16,19}\b", "«NIP/NIK teredaksi»", html)
    html = re.sub(r"\b\d{8}[\s.]?\d{6}[\s.]?\d[\s.]?\d{3}\b", "«NIP/NIK teredaksi»", html)
    html = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "«email teredaksi»", html)
    html = re.sub(r"(?<![\d/])(?:\+62|62|0)8\d{7,12}(?!\d)", "«telepon teredaksi»", html)
    html = re.sub(r"\(\d{3,4}\)\s*\d{3,6}(?:[-\s]?\d{3,4})?(?!\d)", "«telepon teredaksi»", html)
    return html


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Render HTML ber-navigasi untuk Matriks Komparasi UU 23/2014.")
    ap.add_argument("--no-redact", action="store_true",
                    help="Jangan redaksi PII (untuk peninjauan internal saja, bukan untuk publik).")
    ap.add_argument("--no-neutralize", action="store_true",
                    help="Jangan netralkan tautan keluar (untuk peninjauan internal saja).")
    ap.add_argument("--src", default=SRC_MD, help="Markdown sumber (default: matriks terbit).")
    ap.add_argument("--out", default=OUT_HTML, help="Berkas HTML keluaran.")
    args = ap.parse_args()

    with open(args.src, "r", encoding="utf-8") as f:
        text = f.read()

    md = markdown.Markdown(extensions=["tables", "attr_list", "sane_lists", "toc", "md_in_html"])
    body = md.convert(text)
    body = postprocess(body)
    toc = build_toc(md.toc_tokens)

    n_bagian2 = len(re.findall(r"^#### <a id='huruf", text, re.M))
    n_rows = body.count("<tr>")
    ids = set(re.findall(r"ID: (SARM-[A-Z0-9\-]+)", text))
    footer = (FOOTER.replace("__TOTAL__", str(len(ids) or "-"))
              .replace("__SRCLINES__", str(len(text.splitlines())))
              .replace("__WHEN__", f"{datetime.datetime.now():%Y-%m-%d %H:%M}"))
    meta = (f"{len(text.splitlines())} baris sumber · {n_rows} baris tabel · "
            f"dibuat {datetime.datetime.now():%Y-%m-%d %H:%M}")

    html = (TEMPLATE.replace("__META__", meta).replace("__TOC__", toc)
            .replace("__BODY____FOOTER__", body + footer))
    if not args.no_redact:
        html = redact_pii(html)
    netral = {}
    if not args.no_neutralize:
        html, netral = netralisasi_tautan.neutralize(html)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    detail = ", ".join(f"{k}={v}" for k, v in netral.items() if v) or "0"
    print(f"✅ HTML ditulis: {args.out} ({len(html)/1024:.0f} KB) | urusan={n_bagian2} | "
          f"baris tabel≈{n_rows} | redaksi PII={'nonaktif' if args.no_redact else 'aktif'} | "
          f"netralisasi tautan={detail}")


if __name__ == "__main__":
    main()

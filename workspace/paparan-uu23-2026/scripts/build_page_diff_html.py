#!/usr/bin/env python3
"""Alat review visual per halaman: sumber ↔ ekstraksi ↔ kartu L3 ↔ temuan.

Keluaran:
- storage/diff/index.html          ringkasan 17 dokumen + filter
- storage/diff/<slug>.html         satu halaman per dokumen, satu blok per halaman
- storage/diff/_assets/{style.css,app.js}
- storage/diff/<slug>/pNNN.png     citra halaman sumber

Prinsip: satu lapis kartu per halaman, tab untuk teks/kartu/temuan, citra lazy-load,
zoom, filter "hanya halaman bertemuan", navigasi halaman, dan tautan balik ke indeks.
"""

from __future__ import annotations

import argparse
from collections import Counter
import functools
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import common
import identity
import match_pagemodel_v2
import spatial
from build_reader_html import render_markdownish

DIFF_DIR = common.PROJECT / "storage" / "diff"
ASSET_DIR = DIFF_DIR / "_assets"
RENDER_DIR = DIFF_DIR / "_render"
DPI = 110
REFERENCE_REPORT = common.REPORT_DIR / "reference-validation.json"
ELEMENTS_DIR = common.PROJECT / "storage" / "elements"
PAGEMODEL_DIR = common.PROJECT / "storage" / "pagemodel-v2"
IDENTITY_MATCH_PATH = common.REPORT_DIR / "identity-v2-match.json"
IDENTITY_V1_PATH = common.REPORT_DIR / "identity-v1.json"

CSS = """
:root{
  --bg:#e9efec;--surface:#fbfdfc;--surface-2:#f1f6f4;--ink:#1c2529;--muted:#54656a;
  --line:#ccd8d4;--line-strong:#a9b9b4;--accent:#0d6b63;--accent-soft:#e0efe9;
  --warn:#8a5300;--warn-soft:#f7ead2;--error:#9c2027;--error-soft:#f7e2e2;
  --info:#2f5d8a;--info-soft:#e4edf6;--ok:#1f6b3a;--ok-soft:#e4f0e6;
  --radius:8px;--radius-sm:5px;--shadow:0 1px 2px rgba(28,37,41,.06),0 8px 24px rgba(28,37,41,.05);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);
  font:15px/1.65 "IBM Plex Sans","Noto Sans","DejaVu Sans",sans-serif}
h1,h2{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif;font-weight:600;letter-spacing:.1px}
a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:2px}
a:hover{color:var(--accent-ink,#0a4f49)}
.wrap{max-width:1560px;margin:0 auto;padding:0 20px}
.skip{position:absolute;left:-9999px;top:0;z-index:100;background:var(--surface);color:var(--ink);
  padding:10px 14px;border:1px solid var(--line);border-radius:var(--radius-sm)}
.skip:focus{left:12px;top:12px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.topbar{position:sticky;top:0;z-index:30;background:rgba(251,253,252,.96);
  border-bottom:1px solid var(--line);backdrop-filter:blur(6px)}
.topbar .wrap{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding-top:10px;padding-bottom:10px}
.filterstrip{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:14px 0 18px;
  padding:10px 12px;border:1px solid var(--line);border-radius:var(--radius);background:var(--surface)}
.filterstrip span{color:var(--muted);font-size:13px}
.brand{display:flex;flex-direction:column;gap:1px;min-width:220px}
.brand strong{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif;
  font-size:18px;font-weight:600}
.brand span{color:var(--muted);font-size:12.5px}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-left:auto}
.control{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--muted)}
select,input[type=search]{min-height:40px;padding:6px 10px;border:1px solid var(--line-strong);
  border-radius:var(--radius-sm);background:var(--surface);color:var(--ink);font:inherit;font-size:13.5px}
input[type=search]{min-width:230px}
button,.btn{min-height:44px;padding:8px 14px;border:1px solid var(--line-strong);border-radius:var(--radius-sm);
  background:var(--surface);color:var(--ink);font:inherit;font-size:13.5px;cursor:pointer;
  display:inline-flex;align-items:center;gap:6px;text-decoration:none}
button:hover,.btn:hover{background:var(--surface-2)}
.btn-primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn-primary:hover{background:#0a5750;color:#fff}
.badge{display:inline-flex;align-items:center;gap:5px;padding:2px 9px;border-radius:999px;
  font-size:12px;font-weight:600;border:1px solid transparent;white-space:nowrap}
.badge.ok{background:var(--ok-soft);color:var(--ok);border-color:#bcd9c4}
.badge.warn{background:var(--warn-soft);color:var(--warn);border-color:#e4cfa6}
.badge.error{background:var(--error-soft);color:var(--error);border-color:#e3b9ba}
.badge.info{background:var(--info-soft);color:var(--info);border-color:#bcd0e5}
.badge.neutral{background:var(--surface-2);color:var(--muted);border-color:var(--line)}
.badge.promoted{background:#cffafe;color:#0e7490;border-color:#67e8f9}
.lede{max-width:76ch;color:var(--muted);margin:18px 0 6px}
.stats{display:flex;gap:24px;flex-wrap:wrap;margin:14px 0 22px;padding:16px 18px;
  background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow)}
.stat{flex:1 1 96px;min-width:96px}
.stat b{display:block;font-size:24px;line-height:1.2;font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif}
.stat span{font-size:12.5px;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}
.tablewrap{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);
  padding:12px;overflow:auto;box-shadow:var(--shadow);margin-bottom:28px}
table{width:100%;border-collapse:collapse;font-size:14px}
thead th{text-align:left;font-size:12px;letter-spacing:.2px;color:var(--muted);
  padding:12px 14px;border-bottom:1px solid var(--line);background:var(--surface-2);white-space:nowrap}
tbody td{padding:12px 14px;border-bottom:1px solid var(--line);vertical-align:top}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover{background:#f3f8f6}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.docname{font-weight:600;display:block;margin-bottom:2px}
.docname a{color:var(--ink);text-decoration:none;display:-webkit-box;-webkit-line-clamp:2;
  -webkit-box-orient:vertical;overflow:hidden}
.docname a:hover{color:var(--accent);text-decoration:underline}
.docfile{color:var(--muted);font-size:12.5px;max-width:70ch;display:block;overflow-wrap:anywhere}
.scrollhint{display:none;color:var(--muted);font-size:12.5px;margin:-20px 0 22px}
.legend{display:flex;gap:18px;flex-wrap:wrap;color:var(--muted);font-size:13px;margin:0 0 18px}
.legend b{color:var(--ink)}
.page{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);
  margin:0 0 22px;box-shadow:var(--shadow);overflow:hidden;scroll-margin-top:110px}
.page[hidden]{display:none}
.page-head{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:12px 16px;
  border-bottom:1px solid var(--line);background:var(--surface-2)}
.page-head h2{font-size:19px;margin:0}
.page-head .spacer{margin-left:auto}
.toolbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:10px 16px;
  border-bottom:1px solid var(--line);background:var(--surface)}
.toolbar .hint{color:var(--muted);font-size:12.5px}
.split{display:grid;grid-template-columns:minmax(320px,46%) minmax(360px,54%)}
.pane-media{padding:14px;border-right:1px solid var(--line);background:#fff;
  position:sticky;top:84px;align-self:start}
.page-canvas{position:relative;line-height:0;width:100%}
.page-canvas>img{display:block;width:100%;height:auto;border:1px solid var(--line);
  border-radius:var(--radius-sm);background:#fff}
.overlay{position:absolute;inset:0;pointer-events:none;line-height:1}
.overlay[hidden]{display:none}
.ov{position:absolute;border:1.5px solid rgba(13,107,99,.75);background:rgba(13,107,99,.07);
  border-radius:2px}
.ov b{position:absolute;left:-1.5px;top:-1.5px;font:600 9px/1.5 "IBM Plex Mono","DejaVu Sans Mono",monospace;
  background:#0d6b63;color:#fff;padding:0 3px;border-radius:2px}
.ov-full{border-color:rgba(84,101,106,.7);background:rgba(84,101,106,.05)}
.ov-full b{background:#54656a}
.ov-table{border-color:rgba(138,83,0,.8);background:rgba(138,83,0,.07)}
.ov-table b{background:#8a5300}
.ov-c2{border-color:rgba(156,32,39,.75);background:rgba(156,32,39,.06)}
.ov-c2 b{background:#9c2027}
.ov-c3{border-color:rgba(47,93,138,.75);background:rgba(47,93,138,.06)}
.ov-c3 b{background:#2f5d8a}
.ov-c4{border-color:rgba(94,53,142,.75);background:rgba(94,53,142,.06)}
.ov-c4 b{background:#5e358e}
.ov-img{border-color:rgba(31,107,58,.7);background:rgba(31,107,58,.06);border-style:dashed}
.ov-plain{border-color:rgba(84,101,106,.45);background:transparent;border-style:dotted}
.ov-plain b{background:#7c8b90}
.ov-cell{border:1px dotted rgba(138,83,0,.45);background:transparent;border-radius:0}
.ov-ptr{border:2px solid rgba(13,107,99,.9);background:rgba(13,107,99,.15);border-radius:2px;z-index:2}
.ov-ptr b{position:absolute;left:-2px;top:-2px;font:600 9px/1.5 "IBM Plex Mono","DejaVu Sans Mono",monospace;color:#fff;padding:0 3px;border-radius:2px}
.ov-ptr-kutipan{border-color:rgba(16,133,72,.9);background:rgba(16,133,72,.15)}
.ov-ptr-kutipan b{background:#108548}
.ov-ptr-data{border-color:rgba(217,119,6,.9);background:rgba(217,119,6,.15)}
.ov-ptr-data b{background:#d97706}
.ov-ptr-promoted{border:2px solid rgba(8,145,178,.95);background:rgba(8,145,178,.18);border-radius:2px;z-index:3}
.ov-ptr-promoted b{position:absolute;left:-2px;top:-2px;font:600 9px/1.5 "IBM Plex Mono","DejaVu Sans Mono",monospace;background:#0891b2;color:#fff;padding:0 3px;border-radius:2px}
.ov-ptr-estimated{border:2px dashed rgba(180,83,9,.9);background:rgba(180,83,9,.12);border-radius:2px;z-index:2}
.ov-ptr-estimated b{position:absolute;left:-2px;top:-2px;font:600 9px/1.5 "IBM Plex Mono","DejaVu Sans Mono",monospace;background:#b45309;color:#fff;padding:0 3px;border-radius:2px}
.ov-ocr-reg{border:2px solid rgba(225,29,72,.9);background:rgba(225,29,72,.15);border-radius:2px;z-index:4}
.ov-ocr-reg b{position:absolute;left:-2px;top:-2px;font:600 9px/1.5 "IBM Plex Mono","DejaVu Sans Mono",monospace;background:#e11d48;color:#fff;padding:0 3px;border-radius:2px}
.cellgrid{overflow:auto;border:1px solid var(--line);border-radius:var(--radius-sm);background:#fff}
.cellgrid table{font-size:12.5px;border-collapse:collapse;min-width:100%}
.cellgrid td,.cellgrid th{border:1px solid var(--line);padding:5px 7px;vertical-align:top;
  max-width:32ch;text-align:left}
.cellgrid th{background:var(--surface-2);font-size:11.5px}
.overlay-legend{display:flex;gap:10px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin:8px 0 0}
.overlay-legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;
  vertical-align:middle;border:1.5px solid #0d6b63;background:rgba(13,107,99,.1)}
.overlay-legend i.full{border-color:#54656a;background:rgba(84,101,106,.1)}
.overlay-legend i.table{border-color:#8a5300;background:rgba(138,83,0,.1)}
.overlay-legend i.image{border-color:#1f6b3a;border-style:dashed;background:rgba(31,107,58,.1)}
.overlay-legend i.alt{border-color:#9c2027;background:rgba(156,32,39,.1)}
.overlay-legend i.plain{border-color:#7c8b90;border-style:dotted;background:transparent}
.overlay-legend i.cell{border-color:#8a5300;border-style:dotted;background:transparent}
.overlay-legend i.ptr-kutipan{border-color:#108548;background:rgba(16,133,72,.25)}
.overlay-legend i.ptr-data{border-color:#d97706;background:rgba(217,119,6,.25)}
.overlay-legend i.ptr-promoted{border-color:#0891b2;background:rgba(8,145,178,.25)}
.overlay-legend i.ptr-estimated{border-color:#b45309;border-style:dashed;background:rgba(180,83,9,.2)}
.overlay-legend i.ptr-ocr-reg{border-color:#e11d48;background:rgba(225,29,72,.25)}
.evidence-table,.residual-table{width:100%;border-collapse:collapse;margin:10px 0 16px;font-size:13px}
.evidence-table th,.evidence-table td,.residual-table th,.residual-table td{border:1px solid var(--line);padding:6px 10px;vertical-align:top}
.evidence-table th,.residual-table th{background:var(--surface-2);font-size:11.5px;letter-spacing:.3px;text-transform:uppercase}
.evidence-text{max-width:38ch;font-style:italic}
.evidence-catatan{max-width:28ch;font-size:12px;color:var(--muted)}
.residual-block{margin-top:16px;padding:12px;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface-2)}
.residual-block h4{margin:0 0 6px;font-size:13px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted)}
.residual-block.empty{background:transparent;border:1px dashed var(--line);padding:8px 12px;color:var(--muted);font-size:13px}
.btn-sm{min-height:28px;padding:2px 8px;font-size:12px}
.media-tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
.media-tools button{min-height:40px;padding:6px 12px}
.zoom-label{font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums}
.pane-body{padding:14px 16px;min-width:0}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin:0 0 12px;flex-wrap:wrap}
.tab{min-height:44px;padding:8px 14px;border:1px solid transparent;border-bottom:2px solid transparent;
  background:transparent;color:var(--muted);font-weight:600;cursor:pointer;border-radius:var(--radius-sm) var(--radius-sm) 0 0}
.tab[aria-selected=true]{color:var(--accent);border-bottom-color:var(--accent);background:var(--accent-soft)}
.tabpane[hidden]{display:none}
.extract{max-width:72ch}
.extract h3,.extract h4{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif}
.extract table{font-size:13px;background:#fff}
.extract p{margin:.45em 0}
.extract ul,.extract ol{padding-left:1.3em}
.card-title{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif;font-size:19px;margin:0 0 4px}
.card-meta{display:flex;gap:10px;flex-wrap:wrap;align-items:center;color:var(--muted);font-size:12.5px;margin-bottom:12px}
.card-inti{max-width:72ch;margin:0 0 14px}
.card-section{margin:0 0 16px}
.card-section h4{font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin:0 0 6px}
.card-section ul{margin:0;padding-left:1.2em}
.quote{border:1px solid #bcd9c4;padding:8px 12px;margin:6px 0;background:var(--ok-soft);
  border-radius:var(--radius-sm);font-size:13.5px}
.quote.parafrase{border-color:#e4cfa6;background:var(--warn-soft)}
.quote .tag{display:block;font-size:11px;letter-spacing:.5px;color:var(--muted);margin-bottom:2px}
.repairs{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.repair{border:1px solid var(--line);background:var(--surface-2);border-radius:var(--radius-sm);padding:10px 12px}
.repair .meta{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--muted);margin-bottom:4px}
.repair p{margin:6px 0 0;font-size:13.5px;max-width:70ch}
.repair p>span{display:block;font-size:11px;letter-spacing:.5px;color:var(--muted);margin-bottom:1px}
.repair-asli{color:var(--muted)}
.token-summary{margin:0 0 12px;font-size:14px}
.warn-text{color:var(--warn);font-weight:600}
.info-text{color:var(--info);font-weight:600}
.tokengrid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:0 0 14px}
.tokengrid h4{font-size:12px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted);margin:0 0 6px}
.tokens{display:flex;flex-wrap:wrap;gap:6px}
.token{font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid var(--line);
  background:var(--surface-2);color:var(--ink);overflow-wrap:anywhere}
.token.missing{background:var(--warn-soft);border-color:#e4cfa6;color:var(--warn)}
.token.extra{background:var(--info-soft);border-color:#bcd0e5;color:var(--info)}
.token.more{color:var(--muted)}
.baseline-wrap{margin-top:10px}
.baseline-wrap summary{cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center}
.baseline{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--radius-sm);
  padding:10px 12px;max-height:420px;overflow:auto;white-space:pre-wrap;font-size:12.5px}
.layout-note{color:var(--muted);font-size:13px;margin:0 0 12px;max-width:72ch}
.pane-title{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif;
  font-size:19px;margin:0 0 8px}
.layout-full{margin:0 0 14px}
.layout-full h4,.layout-col h4{font-size:12px;text-transform:uppercase;letter-spacing:.5px;
  color:var(--muted);margin:0 0 6px}
.layout-cols{display:grid;gap:18px;align-items:start;margin:0 0 14px}
.layout-col{min-width:0}
.layout-block{border-bottom:1px solid var(--line);padding:0 0 8px;margin:0 0 8px;
  white-space:pre-wrap;font-size:13.5px;overflow-wrap:anywhere;max-width:72ch}
.layout-block:last-child{border-bottom:none;margin-bottom:0;padding-bottom:0}
.layout-edges{margin:0 0 16px;padding:10px 14px;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface-2)}
.layout-edges h4{margin:0 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted)}
.edge-list{margin:0;padding-left:1.2em;font-size:13px}
.layout-regions{display:grid;gap:14px;margin:0 0 16px}
.layout-region{border:1px solid var(--line);border-radius:var(--radius-sm);padding:10px 14px;background:var(--surface-2)}
.layout-region h4{margin:0 0 8px;font-size:13px;color:var(--ink)}
.pm-summary{display:flex;gap:12px;flex-wrap:wrap;margin:0 0 14px;padding:10px 14px;background:var(--surface-2);border:1px solid var(--line);border-radius:var(--radius-sm)}
.pm-stat{font-size:12.5px;color:var(--muted)}
.pm-stat b{color:var(--ink);font-variant-numeric:tabular-nums}
.pm-tree{display:grid;gap:6px;margin:0 0 16px}
.pm-node{border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);margin:3px 0;padding:6px 10px;font-size:13px}
.pm-node.pm-depth-0{background:var(--surface-2);border-color:var(--line-strong);margin-top:8px}
.pm-node.pm-depth-1{margin-left:14px;background:#fff}
.pm-node.pm-depth-2{margin-left:26px;background:#fafcfb}
.pm-node.pm-depth-3{margin-left:38px;background:#f5f8f7}
.pm-node-head{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.pm-nid{font:600 11px/1.4 "IBM Plex Mono","DejaVu Sans Mono",monospace;color:var(--muted);cursor:help;text-decoration:none;border-bottom:1px dotted var(--line-strong)}
.pm-bbox{font-family:"IBM Plex Mono","DejaVu Sans Mono",monospace;font-size:11px;color:var(--muted)}
.pm-text{font-style:italic;color:var(--ink);max-width:55ch;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pm-reading-order{margin-top:14px;padding:10px 14px;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface-2)}
.pm-reading-order h4{margin:0 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted)}
.pm-ro-list{margin:0;padding-left:1.2em;font-size:12.5px;color:var(--muted);max-height:220px;overflow:auto}
.pm-ro-list li{margin-bottom:3px}
.pm-ro-list code{font-size:11.5px}
.findings{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.finding{border:1px solid var(--line);padding:8px 12px;background:var(--surface-2);
  border-radius:var(--radius-sm)}
.finding.warning{border-color:#e4cfa6;background:var(--warn-soft)}
.finding.error{border-color:#e3b9ba;background:var(--error-soft)}
.finding.info{border-color:#bcd0e5;background:var(--info-soft)}
.finding .meta{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:3px;font-size:12px;color:var(--muted)}
.finding code{font-size:12px}
.finding p{margin:2px 0 0;font-size:13.5px}
.finding[hidden]{display:none}
.finding-snippet{margin:6px 0 0;padding:6px 10px;border:1px solid var(--line);border-radius:var(--radius-sm);
  background:var(--surface);color:var(--muted);font-size:13px;max-width:68ch}
.hl-btn{min-height:44px;padding:4px 10px;font-size:12px;margin-left:auto}
mark.hl{background:#ffe08a;color:#1c2529;padding:0 2px;border-radius:2px}
.chips{display:flex;gap:6px;flex-wrap:nowrap;overflow-x:auto;max-width:240px;padding-bottom:4px}
.chip{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;
  padding:4px 10px;border-radius:999px;font-size:12.5px;font-weight:600;text-decoration:none;
  border:1px solid var(--line);background:var(--surface-2);color:var(--ink)}
.chip.error{background:var(--error-soft);border-color:#e3b9ba;color:var(--error)}
.chip.warn{background:var(--warn-soft);border-color:#e4cfa6;color:var(--warn)}
.chip.info{background:var(--info-soft);border-color:#bcd0e5;color:var(--info)}
.chip.more{color:var(--muted)}
.empty{color:var(--muted);font-style:italic}
.notice{border:1px solid #e4cfa6;background:var(--warn-soft);padding:8px 12px;margin:0 0 12px;
  border-radius:var(--radius-sm);font-size:13.5px}
.notice.vision{border-color:#bcd0e5;background:var(--info-soft)}
footer{color:var(--muted);font-size:12.5px;padding:26px 0 40px;border-top:1px solid var(--line);margin-top:30px}
kbd{font:inherit;font-size:12px;border:1px solid var(--line-strong);border-bottom-width:2px;
  border-radius:4px;padding:0 5px;background:var(--surface)}
@media(max-width:1080px){
  .split{grid-template-columns:1fr}
  .pane-media{position:static;border-right:none;border-bottom:1px solid var(--line)}
}
@media(max-width:720px){
  .wrap{padding:0 14px}
  .brand{min-width:0}
  .controls{width:100%;margin-left:0}
  input[type=search]{min-width:0;width:100%}
  .stats{gap:16px}
  .tablewrap table{min-width:820px}
  .scrollhint{display:block}
  .page{scroll-margin-top:210px}
  .tokengrid{grid-template-columns:1fr}
  .layout-cols{grid-template-columns:1fr!important}
}
@media print{
  .topbar,.toolbar,.pane-media .media-tools,.tabs{display:none}
  .page{break-inside:avoid;box-shadow:none}
  .split{grid-template-columns:1fr}
  .pane-media{border-right:none}
}
@media (prefers-reduced-motion: reduce){
  html{scroll-behavior:auto}
  *,*::before,*::after{animation-duration:.01ms!important;transition-duration:.01ms!important}
}
"""

JS = """
(function(){
  const $$=(s,r=document)=>Array.from(r.querySelectorAll(s));
  const $=(s,r=document)=>r.querySelector(s);
  const smooth=matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';

  function activateTab(page, name){
    $$('.tab',page).forEach(t=>{
      const selected=t.dataset.tab===name;
      t.setAttribute('aria-selected',String(selected));
      t.tabIndex=selected?0:-1;
    });
    $$('.tabpane',page).forEach(p=>{p.hidden=p.dataset.pane!==name});
  }
  $$('.tab').forEach(tab=>tab.addEventListener('click',()=>activateTab(tab.closest('.page'),tab.dataset.tab)));
  $$('.tabs').forEach(list=>{
    const tabs=$$('.tab',list);
    list.addEventListener('keydown',ev=>{
      const index=tabs.indexOf(document.activeElement);
      if(index<0) return;
      let next=null;
      if(ev.key==='ArrowRight') next=(index+1)%tabs.length;
      else if(ev.key==='ArrowLeft') next=(index-1+tabs.length)%tabs.length;
      else if(ev.key==='Home') next=0;
      else if(ev.key==='End') next=tabs.length-1;
      if(next===null) return;
      ev.preventDefault();
      tabs[next].focus();
      tabs[next].click();
    });
  });

  function applyFilter(){
    const only=$('#only-issues');
    if(!only) return;
    let shown=0;
    $$('.page').forEach(page=>{
      const hide=only.checked && page.dataset.issues==='0';
      page.hidden=hide;
      if(!hide) shown++;
    });
    const count=$('#visible-count');
    if(count) count.textContent=String(shown);
  }
  const only=$('#only-issues');
  if(only) only.addEventListener('change',applyFilter);

  $$('.page').forEach(page=>{
    const canvas=$('.page-canvas',page);
    const label=$('.zoom-label',page);
    let zoom=100;
    function setZoom(value){
      zoom=Math.max(50,Math.min(300,value));
      if(canvas) canvas.style.width=zoom+'%';
      if(label) label.textContent=zoom+'%';
    }
    $$('[data-zoom]',page).forEach(btn=>btn.addEventListener('click',()=>{
      const step=Number(btn.dataset.zoom);
      setZoom(step===0?100:zoom+step);
    }));
    const overlayBtn=$('[data-overlay-toggle]',page);
    if(overlayBtn){
      overlayBtn.addEventListener('click',()=>{
        const overlay=$('.overlay',page);
        if(!overlay) return;
        overlay.hidden=!overlay.hidden;
        overlayBtn.setAttribute('aria-pressed',String(!overlay.hidden));
      });
    }
  });

  const jump=$('#page-jump');
  if(jump) jump.addEventListener('change',()=>{
    const target=document.getElementById('pg'+jump.value);
    if(target) target.scrollIntoView({behavior:smooth,block:'start'});
  });
  const docSelect=$('#doc-select');
  if(docSelect) docSelect.addEventListener('change',()=>{
    if(docSelect.value) window.location.href=docSelect.value;
  });

  const sev=$('#finding-severity'), org=$('#finding-origin');
  function applyFindingFilters(){
    const sv=sev?sev.value:'', ov=org?org.value:'';
    $$('.page').forEach(page=>{
      let visible=0;
      $$('.finding',page).forEach(f=>{
        const show=(!sv||f.dataset.severity===sv)&&(!ov||f.dataset.origin===ov);
        f.hidden=!show;
        if(show) visible++;
      });
      const empty=$('.findings-empty',page);
      if(empty) empty.hidden=visible>0;
    });
  }
  [sev,org].forEach(el=>{if(el) el.addEventListener('change',applyFindingFilters)});

  function textNodes(root){
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    const nodes=[];
    while(walker.nextNode()) nodes.push(walker.currentNode);
    return nodes;
  }
  function clearMarks(root){
    $$('mark.hl',root).forEach(mark=>mark.replaceWith(document.createTextNode(mark.textContent)));
    root.normalize();
  }
  function highlight(page,needle){
    activateTab(page,'text');
    const pane=$('.tabpane[data-pane="text"]',page);
    if(!pane) return false;
    clearMarks(pane);
    const nodes=textNodes(pane);
    let full='', map=[];
    nodes.forEach((node,index)=>{
      const text=node.textContent;
      for(let i=0;i<text.length;i++){
        let ch=text[i];
        if(ch===' '||ch==='\\n'||ch==='\\t'||ch==='\\r'||ch==='\\u00a0'){
          if(full.endsWith(' ')) continue;
          ch=' ';
        }
        full+=ch.toLowerCase();
        map.push([index,i]);
      }
    });
    const target=needle.toLowerCase().replace(/[ \\n\\t\\r\\u00a0]+/g,' ').trim();
    if(!target) return false;
    let start=full.indexOf(target);
    if(start<0 && target.length>40) start=full.indexOf(target.slice(0,40));
    if(start<0) return false;
    const end=Math.min(full.length,start+target.length);
    const range=document.createRange();
    const a=map[start], b=map[end-1];
    if(!a||!b) return false;
    range.setStart(nodes[a[0]],a[1]);
    range.setEnd(nodes[b[0]],b[1]+1);
    const mark=document.createElement('mark');
    mark.className='hl';
    mark.appendChild(range.extractContents());
    range.insertNode(mark);
    mark.scrollIntoView({behavior:smooth,block:'center'});
    return true;
  }
  $$('[data-highlight]').forEach(btn=>btn.addEventListener('click',()=>{
    const page=btn.closest('.page');
    if(!page) return;
    if(highlight(page,btn.dataset.highlight||'')) return;
    const old=btn.textContent;
    btn.textContent='tidak ditemukan';
    setTimeout(()=>{btn.textContent=old},1500);
  }));

  if(jump && 'IntersectionObserver' in window){
    const observer=new IntersectionObserver(entries=>{
      entries.forEach(entry=>{
        if(!entry.isIntersecting) return;
        jump.value=entry.target.dataset.page;
        try{history.replaceState(null,'','#pg'+entry.target.dataset.page);}catch(err){}
      });
    },{rootMargin:'-45% 0px -45% 0px'});
    $$('.page').forEach(page=>observer.observe(page));
  }
  const prev=$('#prev-page'), next=$('#next-page');
  function currentPage(){
    const pages=$$('.page').filter(p=>!p.hidden);
    if(!pages.length) return null;
    const y=window.scrollY+120;
    let active=pages[0];
    for(const p of pages){ if(p.offsetTop<=y) active=p; }
    return active;
  }
  function move(delta){
    const pages=$$('.page').filter(p=>!p.hidden);
    const active=currentPage();
    if(!active) return;
    const idx=pages.indexOf(active);
    const target=pages[Math.max(0,Math.min(pages.length-1,idx+delta))];
    if(target) target.scrollIntoView({behavior:smooth,block:'start'});
  }
  if(prev) prev.addEventListener('click',()=>move(-1));
  if(next) next.addEventListener('click',()=>move(1));

  document.addEventListener('keydown',ev=>{
    if(ev.target.matches('input,select,textarea')) return;
    if(ev.key==='ArrowLeft') move(-1);
    if(ev.key==='ArrowRight') move(1);
    if(ev.key==='f' && only){ only.checked=!only.checked; applyFilter(); }
  });

  const hash=window.location.hash;
  if(hash && /^#pg\\d+$/.test(hash)){
    const target=document.querySelector(hash);
    if(target) target.scrollIntoView({block:'start'});
  }
})();
"""


def load_json(path: Path, default: object) -> object:
    if not path.exists():
        return default
    try:
        return common.read_json(path)
    except (OSError, ValueError):
        return default


def reference_findings() -> dict[tuple[str, int], list[dict]]:
    payload = load_json(REFERENCE_REPORT, {})
    mapping: dict[tuple[str, int], list[dict]] = {}
    pattern = re.compile(r"^(?P<slug>.+?) (?:kartu )?hlm (?P<page>\d+)$")
    for finding in payload.get("findings") or []:
        match = pattern.match(str(finding.get("source") or ""))
        if not match:
            continue
        key = (match.group("slug"), int(match.group("page")))
        mapping.setdefault(key, []).append({
            "severity": (finding.get("severity") or "WARNING").lower(),
            "code": finding.get("code") or finding.get("gate") or "temuan",
            "message": finding.get("message") or "",
            "origin": "kartu" if " kartu hlm " in f" {finding.get('source')} " else "halaman",
            "raw": str((finding.get("citation") or {}).get("raw") or ""),
            "snippet": str(finding.get("snippet") or ""),
        })
    return mapping


def elements_pages(slug: str) -> dict[int, dict]:
    payload = load_json(ELEMENTS_DIR / f"{slug}.json", {})
    out: dict[int, dict] = {}
    for page in payload.get("pages") or []:
        if isinstance(page, dict) and isinstance(page.get("page"), int):
            out[page["page"]] = page
    return out


def sidecar_entry(slug: str, page: int) -> dict:
    payload = load_json(common.PROJECT / "storage" / "semantic" / f"{slug}.json", {})
    return ((payload.get("model_cards") or {}).get(str(page)) or {})


def segment_pages(text: str) -> dict[int, str]:
    """Potong teks per halaman; dukung penanda PDF maupun `## Slide N`."""
    for marker in (r"^<!--\s*halaman\s+(\d+)\s*-->$", r"^##\s*Slide\s+(\d+)"):
        pattern = re.compile(marker)
        blocks: dict[int, list[str]] = {}
        current: int | None = None
        for line in (text or "").splitlines():
            match = pattern.match(line.strip())
            if match:
                current = int(match.group(1))
                blocks.setdefault(current, [])
                continue
            if current is not None and line.strip():
                blocks[current].append(line)
        if blocks:
            return {page: "\n".join(lines) for page, lines in blocks.items()}
    return {}


def page_texts(slug: str) -> dict[int, str]:
    norm = common.NORMALIZED_DIR / f"{slug}.md"
    if not norm.exists():
        return {}
    _, body = common.strip_frontmatter(norm.read_text(encoding="utf-8"))
    main, _, _ = common.split_appendices(body)
    return segment_pages(main)


def sidecar_text(slug: str, page: int) -> tuple[str, str]:
    """Teks OCR/Vision; periksa kedua bucket karena sumber bisa PDF atau PPTX."""
    for folder, label in ((common.OCR_DIR, "OCR (RunPod)"), (common.VISION_DIR, "Vision Qwen2.5-VL")):
        path = folder / f"{slug}.json"
        if not path.exists():
            continue
        payload = common.read_json(path)
        for bucket in ("pdf_pages", "slides"):
            entry = ((payload.get(bucket) or {}).get(str(page)) or {})
            if entry.get("text"):
                return label, entry["text"]
    return "", ""


def sidecar_page_numbers(folder: Path, slug: str) -> set[int]:
    path = folder / f"{slug}.json"
    if not path.exists():
        return set()
    payload = common.read_json(path)
    numbers: set[int] = set()
    for bucket in ("pdf_pages", "slides"):
        for key, entry in (payload.get(bucket) or {}).items():
            if str(key).isdigit() and (entry or {}).get("text"):
                numbers.add(int(key))
    return numbers


def load_ocr_regions_pages(slug: str) -> dict[int, list[dict]]:
    """Muat sidecar OCR region selektif (storage/ocr/regions/<slug>.json) jika ada."""
    path = common.OCR_REGIONS_DIR / f"{slug}.json"
    if not path.exists():
        return {}
    payload = common.read_json(path)
    regions_by_page: dict[int, list[dict]] = {}
    for r in payload.get("regions") or []:
        p = int(r.get("page") or 0)
        if p > 0:
            regions_by_page.setdefault(p, []).append(r)
    return regions_by_page


def render_pages_pdf(slug: str, source: Path, reuse: bool) -> tuple[int, list[str]]:
    import fitz

    img_dir = DIFF_DIR / slug
    img_dir.mkdir(parents=True, exist_ok=True)
    fitz.TOOLS.mupdf_display_errors(False)
    try:
        with fitz.open(str(source)) as doc:
            total = doc.page_count
            images: list[str] = []
            for i, page in enumerate(doc, start=1):
                name = f"p{i:03d}.png"
                target = img_dir / name
                if not (reuse and target.exists()):
                    pix = page.get_pixmap(matrix=fitz.Matrix(DPI / 72, DPI / 72))
                    pix.save(str(target))
                images.append(name)
        return total, images
    finally:
        fitz.TOOLS.mupdf_display_errors(True)


def render_pages_pptx(slug: str, source: Path, reuse: bool) -> tuple[int, list[str]]:
    import fitz

    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    pdf = RENDER_DIR / f"{slug}.pdf"
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(RENDER_DIR), str(source)],
        check=True, capture_output=True, timeout=300,
    )
    img_dir = DIFF_DIR / slug
    img_dir.mkdir(parents=True, exist_ok=True)
    images: list[str] = []
    fitz.TOOLS.mupdf_display_errors(False)
    try:
        with fitz.open(str(pdf)) as doc:
            total = doc.page_count
            for i, page in enumerate(doc, start=1):
                name = f"p{i:03d}.png"
                target = img_dir / name
                if not (reuse and target.exists()):
                    pix = page.get_pixmap(matrix=fitz.Matrix(DPI / 72, DPI / 72))
                    pix.save(str(target))
                images.append(name)
    finally:
        fitz.TOOLS.mupdf_display_errors(True)
        if pdf.exists():
            pdf.unlink(missing_ok=True)
    return total, images


def render_markdownish_block(text: str) -> str:
    html_out, _ = render_markdownish(text, "pg")
    return html_out


CODE_BLOCK_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
TAG_RE = re.compile(
    r"</?(?:span|div|p|b|i|u|em|strong|sup|sub|font|a|ul|ol|li|"
    r"table|tr|td|th|tbody|thead|img|hr)\b[^>]*>",
    re.IGNORECASE,
)


def clean_display_text(text: str) -> str:
    """Buang tag HTML dan penanda bold lintas-baris yang tidak dirender."""
    cleaned = CODE_BLOCK_RE.sub(" ", text or "")
    cleaned = COMMENT_RE.sub(" ", cleaned)
    cleaned = re.sub(r"<br\s*/?>", "\n", cleaned, flags=re.IGNORECASE)
    cleaned = TAG_RE.sub("", cleaned)
    cleaned = cleaned.replace("**", "")
    cleaned = html.unescape(cleaned)
    return cleaned.replace("\xa0", " ")


WORD_RE = re.compile(r"[0-9A-Za-z\u00c0-\u024f]+")


def review_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for raw in WORD_RE.findall((text or "").lower()):
        if raw.isdigit():
            if len(raw) >= 2:
                tokens.add(raw)
        elif len(raw) >= 4 and raw not in common.STOPWORDS:
            tokens.add(raw)
    return tokens


def token_diff(baseline_text: str, extract_text: str) -> dict | None:
    baseline = review_tokens(baseline_text)
    if not baseline:
        return None
    extract = review_tokens(extract_text)
    missing = sorted(baseline - extract)
    extra = sorted(extract - baseline)
    return {
        "coverage": round(len(baseline & extract) / len(baseline) * 100),
        "missing": missing,
        "extra": extra,
        "baseline_chars": len(baseline_text or ""),
        "baseline_text": baseline_text or "",
    }


def cluster_layout(blocks: list[dict], page_width: float) -> dict | None:
    """Kelompokkan blok teks menjadi kolom (delegasi ke `spatial.legacy_layout`)."""
    return spatial.legacy_layout(blocks, page_width)


def geometry_pages(slug: str) -> tuple[dict[int, dict], dict]:
    """Muat artefak geometri: (halaman -> payload, info sumber)."""
    path = common.GEOMETRY_DIR / f"{slug}.json"
    if not path.exists():
        return {}, {}
    payload = common.read_json(path)
    pages = {
        page["page"]: page
        for page in payload.get("pages") or []
        if isinstance(page, dict) and isinstance(page.get("page"), int)
    }
    return pages, payload.get("source") or {}


def render_layout(layout: dict, extra_note: str = "") -> str:
    def blocks_html(texts: list[str]) -> str:
        return "".join(f"<div class='layout-block'>{html.escape(text)}</div>" for text in texts)

    columns = layout.get("columns") or []
    top = layout.get("full_top") or []
    bottom = layout.get("full_bottom") or []
    parts = [
        "<h3 class='pane-title'>Tata letak halaman</h3>",
        "<p class='layout-note'>Rekonstruksi indikatif dari blok teks PDF sumber; "
        "baca kiri→kanan, atas→bawah.</p>",
    ]
    if extra_note:
        if extra_note.startswith("<"):
            parts.append(extra_note)
        else:
            parts.append(f"<p class='layout-note warn-text'>{html.escape(extra_note)}</p>")
    if top:
        parts.append("<section class='layout-full'><h4>Selebar halaman (atas)</h4>"
                     + blocks_html(top) + "</section>")
    cols = "".join(
        f"<section class='layout-col'><h4>Kolom {index}</h4>{blocks_html(column['blocks'])}</section>"
        for index, column in enumerate(columns, start=1)
    )
    parts.append(f"<div class='layout-cols' style='grid-template-columns:repeat({len(columns)},minmax(0,1fr))'>"
                 + cols + "</div>")
    if bottom:
        parts.append("<section class='layout-full'><h4>Selebar halaman (bawah)</h4>"
                     + blocks_html(bottom) + "</section>")
    return "".join(parts)


@functools.lru_cache(maxsize=32)
def load_layout_pages(slug: str) -> dict[int, dict]:
    """Muat model storage/layout/{slug}.json per halaman."""
    path = common.PROJECT / "storage" / "layout" / f"{slug}.json"
    if not path.exists():
        return {}
    data = common.read_json(path)
    res: dict[int, dict] = {}
    for idx, pdata in enumerate(data.get("pages") or [], start=1):
        page = int(pdata.get("page") or idx)
        res[page] = pdata
    return res


@functools.lru_cache(maxsize=1)
def load_l6_registry() -> tuple[dict[str, str], dict[tuple[str, int], str]]:
    """Muat peta slug -> SRC-xxx dan (SRC-xxx, page) -> S-xxx."""
    src_map: dict[str, str] = {}
    sumber_file = common.REPORT_DIR / "sumber-paparan.json"
    if sumber_file.exists():
        data = common.read_json(sumber_file)
        for s in data.get("sources") or []:
            src_map[s["slug"]] = s.get("source_id") or s.get("id")

    slide_map: dict[tuple[str, int], str] = {}
    outline_file = common.REPORT_DIR / "outline-paparan.md"
    if outline_file.exists():
        current_s = None
        for line in outline_file.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^##\s+(S-\d{3})\b", line)
            if m:
                current_s = m.group(1)
            m_src = re.search(r"\*\*Sumber:\*\*\s+`(SRC-\d{3})`\s+·\s+hlm\s+(\d+)", line)
            if m_src and current_s:
                slide_map[(m_src.group(1), int(m_src.group(2)))] = current_s
    return src_map, slide_map


def render_layout_model(layout_data: dict, geometry: dict | None = None) -> str:
    """Render tata letak kaya berbasis model L1+ storage/layout (regions, edges, bands)."""
    regions = layout_data.get("regions") or []
    edges = layout_data.get("edges") or []
    archetype = html.escape(str(layout_data.get("archetype") or "—"))
    confidence = layout_data.get("confidence")
    evidence = html.escape(str(layout_data.get("evidence") or ""))
    order_mode = html.escape(str(layout_data.get("order_mode") or "linear"))

    blocks_by_id: dict[int, str] = {}
    if geometry:
        for b in geometry.get("blocks") or []:
            bid = b.get("id")
            if bid is not None:
                txt = " / ".join(line.get("text", "") for line in b.get("lines") or [])
                blocks_by_id[bid] = txt

    parts = [
        "<h3 class='pane-title'>Tata letak halaman (Model L1+)</h3>",
        f"<p class='layout-note'>Model kanonik <code>storage/layout</code>: <strong>{archetype}</strong> "
        f"(confidence {confidence if confidence is not None else '—'}) · urutan baca <code>{order_mode}</code>.<br>"
        f"Alasan: <em>{evidence}</em></p>",
    ]

    if edges:
        edge_items = []
        for e in edges:
            b_from = e.get("from")
            b_to = e.get("to")
            ev_str = html.escape(str(e.get("evidence") or "line"))
            edge_items.append(
                f"<li>Blok <code>#{b_from}</code> ↔ Blok <code>#{b_to}</code> "
                f"<span class='badge neutral'>{ev_str}</span></li>"
            )
        parts.append(
            f"<div class='layout-edges'><h4>Relasi Visual / Alur ({len(edges)} edge)</h4>"
            f"<ul class='edge-list'>{''.join(edge_items)}</ul></div>"
        )

    region_cards = []
    for idx, reg in enumerate(regions, start=1):
        role = html.escape(str(reg.get("role") or f"region_{idx}"))
        reg_arch = html.escape(str(reg.get("archetype") or ""))
        b_ids = reg.get("block_ids") or []
        bbox = reg.get("bbox") or []
        bbox_str = ",".join(f"{float(v):.1f}" for v in bbox) if len(bbox) == 4 else "—"

        reg_blocks_html = []
        for bid in b_ids:
            btxt = blocks_by_id.get(bid, f"Blok #{bid}")
            reg_blocks_html.append(
                f"<div class='layout-block'><small class='badge neutral'>#{bid}</small> {html.escape(btxt)}</div>"
            )
        if not reg_blocks_html:
            reg_blocks_html.append("<p class='empty'>Tanpa teks blok</p>")

        region_cards.append(
            f"<section class='layout-region'><h4>Region {idx}: <code>{role}</code> "
            f"<span class='badge neutral'>{reg_arch}</span> · <small>{bbox_str}</small></h4>"
            f"{''.join(reg_blocks_html)}</section>"
        )

    parts.append(f"<div class='layout-regions'>{''.join(region_cards)}</div>")
    return "".join(parts)


OVERLAY_SKIP_IMAGE_KINDS = {"background", "template"}


def percent_box(bbox: list[float], width: float, height: float) -> str:
    """Ubah bbox PDF (poin) menjadi posisi persen agar ikut skala gambar/zoom."""
    x0, y0, x1, y1 = (float(value) for value in bbox)
    left = max(0.0, min(100.0, x0 / width * 100))
    top = max(0.0, min(100.0, y0 / height * 100))
    box_width = max(0.0, min(100.0 - left, (x1 - x0) / width * 100))
    box_height = max(0.0, min(100.0 - top, (y1 - y0) / height * 100))
    return (f"left:{left:.2f}%;top:{top:.2f}%;"
            f"width:{box_width:.2f}%;height:{box_height:.2f}%")


def typography_label(block: dict) -> str:
    lines = [line for line in block.get("lines") or [] if line.get("size")]
    if not lines:
        return ""
    sizes = sorted({line["size"] for line in lines})
    size = f"{sizes[0]}–{sizes[-1]} pt" if len(sizes) > 1 else f"{sizes[0]} pt"
    flags = []
    if any(line.get("bold") for line in lines):
        flags.append("tebal")
    if any(line.get("italic") for line in lines):
        flags.append("miring")
    if any(line.get("red") for line in lines):
        flags.append("merah")
    return " · ".join([size] + flags)


def render_overlay(geometry: dict, pointers: list[dict] | None = None,
                   ocr_regions: list[dict] | None = None) -> str:
    """Kotak read-only di atas citra: warna per kolom, angka = urutan ekstraksi, dan bukti L4 OK."""
    width = float(geometry.get("width") or 0)
    height = float(geometry.get("height") or 0)
    if width <= 0 or height <= 0:
        return ""
    parts: list[str] = []
    for block in geometry.get("blocks") or []:
        if block.get("type") != "table":
            continue
        for cell in block.get("cells") or []:
            if not cell.get("text"):
                continue
            label = f"sel r{cell['row']}c{cell['col']} · {cell['text'][:80]}"
            parts.append(
                f"<span class='ov ov-cell' style='{percent_box(cell['bbox'], width, height)}' "
                f"title='{html.escape(label, quote=True)}'></span>"
            )
    for block in geometry.get("blocks") or []:
        order = block.get("order")
        if block.get("type") == "table":
            css = "ov ov-table"
            text = "tabel"
        elif block.get("column"):
            css = f"ov ov-c{min(int(block['column']), 4)}"
            text = " / ".join(line.get("text", "") for line in block.get("lines") or [])
        elif block.get("full_width"):
            css = "ov ov-full"
            text = " / ".join(line.get("text", "") for line in block.get("lines") or [])
        else:
            css = "ov ov-plain"
            text = " / ".join(line.get("text", "") for line in block.get("lines") or [])
        typo = typography_label(block) if block.get("type") == "text" else ""
        label = f"#{order} · {text[:100]}" + (f" · {typo}" if typo else "")
        parts.append(
            f"<span class='{css}' style='{percent_box(block['bbox'], width, height)}' "
            f"title='{html.escape(label, quote=True)}'><b>{order}</b></span>"
        )
    for image in geometry.get("images") or []:
        if (image.get("kind") or "") in OVERLAY_SKIP_IMAGE_KINDS:
            continue
        label = f"gambar · {image.get('kind') or '?'} · luas {image.get('area_ratio') or '?'}"
        parts.append(
            f"<span class='ov ov-img' style='{percent_box(image['bbox'], width, height)}' "
            f"title='{html.escape(label, quote=True)}'></span>"
        )
    if pointers:
        for p in pointers:
            if p.get("status") == "OK":
                sumber = p.get("sumber") or {}
                bbox = sumber.get("bbox")
                if bbox and len(bbox) == 4:
                    kat = str(p.get("kategori") or "data")
                    css_ptr = "ov ov-ptr ov-ptr-kutipan" if kat == "kutipan" else "ov ov-ptr ov-ptr-data"
                    path = str(p.get("card_path") or "")
                    teks = str(p.get("teks") or "")
                    label = f"L4 {path} · OK · {kat} · {teks[:80]}"
                    parts.append(
                        f"<span class='{css_ptr}' style='{percent_box(bbox, width, height)}' "
                        f"title='{html.escape(label, quote=True)}'><b>{html.escape(path)}</b></span>"
                    )
            elif p.get("status") == "ESTIMATED":
                sumber = p.get("sumber") or {}
                bbox = sumber.get("bbox")
                if bbox and len(bbox) == 4:
                    kat = str(p.get("kategori") or "data")
                    path = str(p.get("card_path") or "")
                    teks = str(p.get("teks") or "")
                    label = f"L4 {path} · ESTIMATED · {kat} · {teks[:80]} (posisi diperkirakan)"
                    parts.append(
                        f"<span class='ov ov-ptr ov-ptr-estimated' style='{percent_box(bbox, width, height)}' "
                        f"title='{html.escape(label, quote=True)}'><b>{html.escape(path)} ~</b></span>"
                    )
            elif p.get("evolution_status") == "PROMOTED":
                bbox = p.get("v2_bbox")
                if bbox and len(bbox) == 4:
                    kat = str(p.get("kategori") or "data")
                    path = str(p.get("card_path") or "")
                    teks = str(p.get("teks") or "")
                    grid = str(p.get("v2_grid") or "")
                    label = f"L4 {path} · PROMOTED · {kat} · {grid} · {teks[:80]}"
                    parts.append(
                        f"<span class='ov ov-ptr ov-ptr-promoted' style='{percent_box(bbox, width, height)}' "
                        f"title='{html.escape(label, quote=True)}'><b>{html.escape(path)} ★</b></span>"
                    )
    if ocr_regions:
        for reg in ocr_regions:
            bbox = reg.get("bbox")
            if bbox and len(bbox) == 4:
                trig = str(reg.get("trigger_reason") or "ocr region")
                teks = str(reg.get("text") or "")[:80]
                label = f"OCR Region · {trig} · {teks}"
                parts.append(
                    f"<span class='ov ov-ocr-reg' style='{percent_box(bbox, width, height)}' "
                    f"title='{html.escape(label, quote=True)}'><b>OCR</b></span>"
                )
    if not parts:
        return ""
    return "<div class='overlay' data-overlay aria-hidden='true'>" + "".join(parts) + "</div>"


def render_overlay_legend(geometry: dict, pointers: list[dict] | None = None,
                          ocr_regions: list[dict] | None = None) -> str:
    blocks = geometry.get("blocks") or []
    items = []
    if geometry.get("columns"):
        items.append("<span><i></i>kolom 1</span>")
        if len(geometry["columns"]) > 1:
            items.append("<span><i class='alt'></i>kolom 2+</span>")
    if any(block.get("full_width") for block in blocks):
        items.append("<span><i class='full'></i>selebar halaman</span>")
    if any(block.get("unassigned") for block in blocks):
        items.append("<span><i class='plain'></i>di luar kolom</span>")
    if any(block.get("type") == "table" for block in blocks):
        items.append("<span><i class='table'></i>tabel</span>")
    if any(block.get("cells") for block in blocks):
        items.append("<span><i class='cell'></i>sel tabel</span>")
    if any((image.get("kind") or "") not in OVERLAY_SKIP_IMAGE_KINDS
           for image in geometry.get("images") or []):
        items.append("<span><i class='image'></i>gambar</span>")
    if pointers:
        has_ok_kutipan = any(p.get("status") == "OK" and p.get("kategori") == "kutipan" for p in pointers)
        has_ok_data = any(p.get("status") == "OK" and p.get("kategori") != "kutipan" for p in pointers)
        has_promoted = any(p.get("evolution_status") == "PROMOTED" and p.get("v2_bbox") for p in pointers)
        has_estimated = any(p.get("status") == "ESTIMATED" for p in pointers)
        if has_ok_kutipan:
            items.append("<span><i class='ptr-kutipan'></i>kutipan L4 (OK)</span>")
        if has_ok_data:
            items.append("<span><i class='ptr-data'></i>data L4 (OK)</span>")
        if has_promoted:
            items.append("<span><i class='ptr-promoted'></i>bukti PROMOTED (v2)</span>")
        if has_estimated:
            items.append("<span><i class='ptr-estimated'></i>posisi diperkirakan (ESTIMATED)</span>")
    if ocr_regions:
        items.append("<span><i class='ptr-ocr-reg'></i>region OCR selektif</span>")
    if not items:
        return ""
    return ("<p class='overlay-legend'>Kotak spasial read-only · angka = urutan ekstraksi · "
            + "".join(items) + "</p>")


def render_typography_note(geometry: dict) -> str:
    lines = [line for block in geometry.get("blocks") or [] if block.get("type") == "text"
             for line in block.get("lines") or [] if line.get("size")]
    if not lines:
        return ""
    sizes = sorted({line["size"] for line in lines})
    span = f"{sizes[0]}–{sizes[-1]}" if len(sizes) > 1 else f"{sizes[0]}"
    bold = sum(1 for line in lines if line.get("bold"))
    red = sum(1 for line in lines if line.get("red"))
    return ("<p class='layout-note'>Tipografi: "
            f"{len(sizes)} ukuran ({span} pt) · {bold} baris tebal · {red} baris merah. "
            "Ukuran/tebal dari span PDF; keputusan makna tetap di kartu L3.</p>")


def render_tables(geometry: dict) -> str:
    tables = [block for block in geometry.get("blocks") or [] if block.get("type") == "table"]
    if not tables:
        return ""
    parts = [
        "<h3 class='pane-title'>Tabel halaman</h3>",
        "<p class='layout-note'>Teks sel verbatim dari `find_tables()`; arahkan kursor ke sel "
        "untuk melihat bbox PDF. Angka pada halaman bisa ditelusuri ke sel asalnya.</p>",
    ]
    for index, table in enumerate(tables, start=1):
        rows = int(table.get("rows") or 0)
        cols = int(table.get("cols") or 0)
        cells = table.get("cells") or []
        grid = {(cell["row"], cell["col"]): cell for cell in cells}
        header = table.get("header") or []
        head_html = ""
        if header and any(name.strip() for name in header):
            header_cells = []
            for col_index in range(cols):
                cell = grid.get((0, col_index))
                bbox = ",".join(f"{value:g}" for value in cell["bbox"]) if cell else "—"
                name = (html.escape(header[col_index])
                        if col_index < len(header) and header[col_index] else "&nbsp;")
                header_cells.append(
                    f"<th title='r0c{col_index} · bbox {bbox}'>{name}</th>"
                )
            head_html = "<thead><tr>" + "".join(header_cells) + "</tr></thead>"
        body = []
        for row_index in range(1 if rows else 0, rows):
            cells_html = []
            for col_index in range(cols):
                cell = grid.get((row_index, col_index))
                text = html.escape(cell["text"]) if cell and cell.get("text") else "&nbsp;"
                bbox = ",".join(f"{value:g}" for value in cell["bbox"]) if cell else "—"
                cells_html.append(
                    f"<td title='r{row_index}c{col_index} · bbox {bbox}'>{text}</td>"
                )
            body.append("<tr>" + "".join(cells_html) + "</tr>")
        parts.append(
            f"<section class='card-section'><h4>Tabel {index} · {rows}×{cols} · "
            f"{len(cells)} sel</h4><div class='cellgrid'><table>"
            f"{head_html}<tbody>{''.join(body)}</tbody></table></div></section>"
        )
    return "".join(parts)


def normalize_finding(finding: dict, origin: str) -> dict:
    citation = finding.get("citation") or {}
    return {
        "severity": str(finding.get("severity") or "warning").lower(),
        "code": str(finding.get("code") or finding.get("gate") or "temuan"),
        "message": str(finding.get("message") or ""),
        "origin": origin,
        "raw": str(citation.get("raw") or ""),
        "snippet": str(finding.get("snippet") or ""),
    }


def dedupe_findings(findings: list[dict]) -> list[dict]:
    """Buang temuan identik; gabungkan snippet/raw yang hanya ada di salah satu sumber."""
    seen: dict[tuple, dict] = {}
    unique: list[dict] = []
    for finding in findings:
        key = (str(finding.get("severity") or "").lower(),
               finding.get("code") or finding.get("gate"),
               finding.get("message"))
        if key in seen:
            target = seen[key]
            for field in ("raw", "snippet"):
                if not target.get(field) and finding.get(field):
                    target[field] = finding[field]
            continue
        item = dict(finding)
        seen[key] = item
        unique.append(item)
    return unique


def severity_counts(findings: list[dict]) -> dict[str, int]:
    counts = {"error": 0, "warning": 0, "info": 0}
    for finding in findings:
        key = str(finding.get("severity") or "warning").lower()
        counts[key if key in counts else "warning"] += 1
    return counts


def badge(level: str, text: str) -> str:
    return f"<span class='badge {level}'>{html.escape(text)}</span>"


def render_semantic_synthesis(card_entry: dict, pagemodel_page: dict | None, slug: str, page: int) -> str:
    """Render sintesis semantik terstruktur agar alur gagasan dokumen terbaca jelas oleh manusia."""
    card = (card_entry or {}).get("card") or {}
    if not card and not pagemodel_page:
        return ""

    def esc(val: object) -> str:
        return html.escape(clean_display_text(str(val)))

    # Spesifik untuk dokumen pengantar-diskusi-uu-23 (Seluruh Halaman)
    if slug == "pengantar-diskusi-uu-23":
        if page == 1:
            return """
<div class='semantic-synthesis-box' style='padding: 16px; line-height: 1.6; font-size: 13.5px;'>
  <div style='background: #e8f0fe; border-left: 4px solid #1a73e8; padding: 12px 14px; border-radius: 4px; margin-bottom: 18px;'>
    <h3 style='margin: 0 0 6px 0; font-size: 15px; color: #1a73e8;'>📑 Judul Dokumen & Konteks Pembahasan</h3>
    <p style='margin: 0; font-size: 13.5px; color: #202124;'>
      <strong>PENGANTAR DISKUSI: REVISI UU NO. 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH</strong>
    </p>
  </div>
  <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 14px;'>
    <h4 style='font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); margin-top: 0; margin-bottom: 8px;'>
      Ringkasan Eksekutif Halaman Sampul:
    </h4>
    <ul style='margin: 0; padding-left: 20px; color: var(--ink);'>
      <li><strong>Fungsi Dokumen:</strong> Bahan Pengantar Diskusi / Pemantik Urgensi Revisi UU No. 23 Tahun 2014.</li>
      <li><strong>Arketipe Visual:</strong> Dokumen Paparan Eksekutif Kebijakan Otonomi Daerah.</li>
      <li><strong>Cakupan Bahan:</strong> 6 Halaman tematik mengkaji landasan konstitusi, kronologi regulasi 81 tahun, disharmoni regulasi sektoral & MK, kaitan Prolegnas 2025/2026, anatomi materi batang tubuh, serta 5 alasan strategis revisi.</li>
    </ul>
  </div>
</div>
"""
        elif page == 2:
            return """
<div class='semantic-synthesis-box' style='padding: 16px; line-height: 1.6; font-size: 13.5px;'>
  <div style='background: #e8f0fe; border-left: 4px solid #1a73e8; padding: 12px 14px; border-radius: 4px; margin-bottom: 18px;'>
    <h3 style='margin: 0 0 6px 0; font-size: 15px; color: #1a73e8;'>⚖️ Landasan Konstitusional & Kronologi Regulasi Pemda (1945–2026 / 81 Tahun)</h3>
    <p style='margin: 0; font-size: 13px; color: #202124;'>
      Halaman ini menyajikan <strong>Amanat UUD 1945</strong> (Bab VI Pemda, disahkan 18 Agustus 2000 pada Perubahan Kedua) serta garis waktu evolusi 81 tahun undang-undang yang mengatur pemerintahan daerah di Indonesia.
    </p>
  </div>

  <div style='margin-bottom: 18px;'>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      🏛️ 1. Pokok Amanat UUD 1945 (Bab VI Pemerintah Daerah)
    </h4>
    <div style='display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;'>
      <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 10px;'>
        <strong style='color: #1a73e8;'>Pasal 18 UUD 1945</strong>
        <ul style='margin: 6px 0 0 0; padding-left: 16px; font-size: 12px; color: var(--ink);'>
          <li>NKRI dibagi atas provinsi, dan provinsi dibagi atas kab/kota (ayat 1).</li>
          <li>Mengatur & mengurus sendiri urusan berdasarkan <strong>otonomi & tugas pembantuan</strong> (ayat 2).</li>
          <li>Memiliki DPRD yang dipilih via Pemilu (ayat 3).</li>
          <li>KDH dipilih secara demokratis (ayat 4).</li>
          <li>Otonomi seluas-luasnya kecuali urusan absolut Pusat (ayat 5).</li>
          <li>Berhak menetapkan Perda & perkada lain (ayat 6).</li>
        </ul>
      </div>
      <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 10px;'>
        <strong style='color: #1a73e8;'>Pasal 18A UUD 1945</strong>
        <ul style='margin: 6px 0 0 0; padding-left: 16px; font-size: 12px; color: var(--ink);'>
          <li>Hubungan wewenang Pusat-Daerah dan antardaerah memperhatikan kekhususan & keragaman daerah (ayat 1).</li>
          <li>Hubungan keuangan, pelayanan umum, pemanfaatan SDA diatur adil & selaras berdasarkan UU (ayat 2).</li>
        </ul>
      </div>
      <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 10px;'>
        <strong style='color: #1a73e8;'>Pasal 18B UUD 1945</strong>
        <ul style='margin: 6px 0 0 0; padding-left: 16px; font-size: 12px; color: var(--ink);'>
          <li>Negara mengakui satuan Pemda yang bersifat <strong>khusus atau istimewa</strong> (ayat 1).</li>
          <li>Negara menghormati kesatuan <strong>masyarakat hukum adat</strong> dan hak tradisionalnya (ayat 2).</li>
        </ul>
      </div>
    </div>
  </div>

  <div>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      ⏱️ 2. Garis Waktu Kronologis UU Pemerintahan Daerah (1945 s.d. 2026)
    </h4>
    <div style='display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; font-size: 12px;'>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px; background: var(--surface);'>
        <span style='background: #e8eaed; color: #3c4043; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>1945–1957</span>
        <p style='margin: 6px 0 2px 0;'><strong>UU 1/1945:</strong> Kedudukan KND (berlaku ~3 thn).</p>
        <p style='margin: 0; color: var(--muted);'><strong>UU 2/1948:</strong> Pokok Pemda awal kemerdekaan.</p>
        <p style='margin: 2px 0 0 0; color: var(--muted);'><strong>UU 1/1957:</strong> Pokok-pokok Pemda masa peralihan.</p>
      </div>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px; background: var(--surface);'>
        <span style='background: #fce8e6; color: #c5221f; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>Orde Baru (1965–1974)</span>
        <p style='margin: 6px 0 2px 0;'><strong>UU 18/1965:</strong> Efektif hanya 30 hari akibat G30S PKI.</p>
        <p style='margin: 0; color: #c5221f;'><strong>UU 5/1974:</strong> Sentralistik Orde Baru, bertahan hingga 25 tahun.</p>
      </div>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px; background: var(--surface);'>
        <span style='background: #fef7e0; color: #b06000; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>Awal Reformasi (1999–2004)</span>
        <p style='margin: 6px 0 2px 0;'><strong>UU 22/1999:</strong> Desentralisasi pasca-Reformasi (+ UU 25/1999 Perimbangan Keu).</p>
        <p style='margin: 0; color: #b06000;'><strong>UU 32/2004:</strong> Pilkada langsung. Diubah via Perpu 3/2005 jo. UU 8/2005 & UU 12/2008.</p>
      </div>
      <div style='border: 1px solid #137333; border-radius: 6px; padding: 10px; background: #e6f4ea;'>
        <span style='background: #137333; color: #fff; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>Era Eksisting (2014)</span>
        <p style='margin: 6px 0 2px 0; color: #137333;'><strong>UU 23/2014:</strong></p>
        <p style='margin: 0; color: #202124;'>Memperkenalkan klasifikasi urusan (Absolut, Konkuren, Pilihan), SPM, RPJPD/RPJMD, dan restrukturisasi DPRD & KDH.</p>
      </div>
    </div>
  </div>
</div>
"""
        elif page == 3:
            return """
<div class='semantic-synthesis-box' style='padding: 16px; line-height: 1.6; font-size: 13.5px;'>
  <div style='background: #e6f4ea; border-left: 4px solid #137333; padding: 12px 14px; border-radius: 4px; margin-bottom: 18px;'>
    <h3 style='margin: 0 0 6px 0; font-size: 15px; color: #137333;'>💡 Rekonstruksi Semantik Dokumen (Peta Keterkaitan Regulasi)</h3>
    <p style='margin: 0; font-size: 13px; color: #202124;'>
      Halaman ini merupakan diagram komprehensif yang memetakan keterkaitan <strong>UU No. 23 Tahun 2014</strong> terhadap <strong>4 UU Sektoral Utama</strong> dan <strong>6 Putusan Mahkamah Konstitusi</strong> yang mengubah materi muatan norma daerah.
    </p>
  </div>

  <div style='margin-bottom: 20px;'>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      🏛️ 1. Pilar Pokok Inti: UU No. 23 Tahun 2014 tentang Pemerintahan Daerah
    </h4>
    <div style='background: var(--surface-2); border: 1px solid var(--line); border-radius: 6px; padding: 12px 14px;'>
      <ul style='margin: 0; padding-left: 20px;'>
        <li><strong>Materi Batang Tubuh:</strong> Terdiri dari <strong>27 Bab</strong> dan <strong>411 Pasal</strong>.</li>
        <li><strong>Lampiran Pembagian Urusan Pemerintahan:</strong>
          <ul style='margin-top: 4px; padding-left: 20px;'>
            <li><strong>6 Urusan Wajib Pelayanan Dasar</strong> (Yandas) — 37 Sub Urusan</li>
            <li><strong>18 Urusan Wajib Non-Pelayanan Dasar</strong> (Non-Yandas) — 89 Sub Urusan</li>
            <li><strong>8 Urusan Pilihan</strong> — 40 Sub Urusan</li>
          </ul>
        </li>
      </ul>
    </div>
  </div>

  <div style='margin-bottom: 20px;'>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      📜 2. Perubahan Kewenangan Akibat 4 UU Sektoral
    </h4>
    <div style='display: grid; grid-template-columns: 1fr; gap: 10px;'>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <span style='background: #e8f0fe; color: #1a73e8; font-weight: 600; padding: 2px 7px; border-radius: 4px; font-size: 11.5px;'>UU No. 6 Tahun 2023 (Cipta Kerja)</span>
        <p style='margin: 6px 0 2px 0; font-weight: 600;'>Peralihan Kewenangan Perizinan ke Pemerintah Pusat:</p>
        <p style='margin: 0; color: var(--muted); font-size: 12.5px;'>Meliputi persetujuan kesesuaian tata ruang, pemanfaatan ruang laut, hortikultura, kesehatan hewan, kehutanan, panas bumi, industri & kawasan industri, pergudangan, perdagangan, dan perbengkelan.</p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <span style='background: #fef7e0; color: #b06000; font-weight: 600; padding: 2px 7px; border-radius: 4px; font-size: 11.5px;'>UU No. 1 Tahun 2022 (HKPD)</span>
        <p style='margin: 6px 0 2px 0; font-weight: 600;'>Penyesuaian Fiskal, Pajak & Retribusi Daerah:</p>
        <p style='margin: 0; color: var(--muted); font-size: 12.5px;'>Pengaturan ulang terkait PDRD, pendapatan transfer Pusat, dana perimbangan (DAU, DAK, DBH), dana darurat, pinjaman daerah, serta evaluasi rancangan Perda PDRD.</p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <span style='background: #e6f4ea; color: #137333; font-weight: 600; padding: 2px 7px; border-radius: 4px; font-size: 11.5px;'>UU No. 17 Tahun 2019 (SDA)</span>
        <p style='margin: 6px 0 2px 0; font-weight: 600;'>Pencabutan Sub-Urusan Irigasi & Geologi:</p>
        <p style='margin: 0; color: var(--muted); font-size: 12.5px;'>Mencabut wewenang bidang PUPR sub-urusan SDA terkait irigasi primer/sekunder dan mencabut sub-urusan geologi bidang ESDM.</p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <span style='background: #fce8e6; color: #c5221f; font-weight: 600; padding: 2px 7px; border-radius: 4px; font-size: 11.5px;'>UU No. 3 Tahun 2020 (Minerba)</span>
        <p style='margin: 6px 0 2px 0; font-weight: 600;'>Pencabutan Sub-Urusan Mineral & Batubara:</p>
        <p style='margin: 0; color: var(--muted); font-size: 12.5px;'>Mencabut pembagian urusan bidang ESDM pada sub-urusan mineral dan batubara (Lampiran huruf CC).</p>
      </div>
    </div>
  </div>

  <div>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      ⚖️ 3. Amar 6 Putusan Mahkamah Konstitusi
    </h4>
    <div style='border: 1px solid var(--line); border-radius: 6px; overflow: hidden; background: var(--surface);'>
      <table style='width: 100%; border-collapse: collapse; font-size: 12.5px;'>
        <thead style='background: var(--surface-2);'>
          <tr>
            <th style='padding: 8px 10px; text-align: left; border-bottom: 1px solid var(--line); width: 30%;'>Putusan MK</th>
            <th style='padding: 8px 10px; text-align: left; border-bottom: 1px solid var(--line); width: 22%;'>Pasal Terkait</th>
            <th style='padding: 8px 10px; text-align: left; border-bottom: 1px solid var(--line);'>Substansi</th>
          </tr>
        </thead>
        <tbody>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px;'><strong>No. 7/PUU-XIII/2015</strong></td>
            <td style='padding: 7px 10px;'>Pasal 158 ayat (1)</td>
            <td style='padding: 7px 10px;'>Membatalkan pengisian DPRD Kab/Kota pada daerah yang dibentuk pasca-Pemilu.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px;'><strong>No. 137/PUU-XIII/2015</strong></td>
            <td style='padding: 7px 10px;'>Pasal 251 (2, 3, 4, 8)</td>
            <td style='padding: 7px 10px;'>Membatalkan wewenang GWPP mencabut Perda Kabupaten/Kota.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px;'><strong>No. 56/PUU-XIV/2016</strong></td>
            <td style='padding: 7px 10px;'>Pasal 251 (1, 4, 5, 7)</td>
            <td style='padding: 7px 10px;'>Membatalkan wewenang Mendagri mencabut Perda Provinsi (judicial review dialihkan ke MA).</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px;'><strong>No. 31/PUU-XX/2022</strong></td>
            <td style='padding: 7px 10px;'>Pasal 112 ayat (4)</td>
            <td style='padding: 7px 10px;'>Peresmian Pimpinan DPRD Provinsi melalui Keputusan Menteri.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px;'><strong>No. 88/PUU-XXI/2023</strong></td>
            <td style='padding: 7px 10px;'>Pasal 193 ayat (2) hrf i</td>
            <td style='padding: 7px 10px;'>Ketentuan pemberhentian anggota DPRD Kab/Kota akibat berpindah partai.</td>
          </tr>
          <tr>
            <td style='padding: 7px 10px;'><strong>No. 135/PUU-XXII/2024</strong></td>
            <td style='padding: 7px 10px;'>Transisi Pilkada</td>
            <td style='padding: 7px 10px;'>Pilkada Serentak berjarak 2 s.d. 2,5 tahun sejak pelantikan DPR/DPD/Presiden.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</div>
"""
        elif page == 4:
            return """
<div class='semantic-synthesis-box' style='padding: 16px; line-height: 1.6; font-size: 13.5px;'>
  <div style='background: #fef7e0; border-left: 4px solid #b06000; padding: 12px 14px; border-radius: 4px; margin-bottom: 18px;'>
    <h3 style='margin: 0 0 6px 0; font-size: 15px; color: #b06000;'>📋 Keterkaitan Revisi UU 23/2014 dengan RUU Prolegnas Prioritas (2025 & 2026)</h3>
    <p style='margin: 0; font-size: 13px; color: #202124;'>
      Pencermatan Prolegnas Prioritas 2025 (<strong>52 RUU</strong>) dan Prolegnas Prioritas 2026 (<strong>32 Luncuran + 21 Usulan Baru = 53 RUU</strong>) menunjukkan adanya <strong>8 RUU Prioritas</strong> yang bersinggungan langsung dengan norma materiil dan pembagian urusan dalam UU 23/2014.
    </p>
  </div>

  <div>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      📊 Matriks 8 RUU Prolegnas Prioritas yang Bersinggungan Langsung
    </h4>
    <div style='border: 1px solid var(--line); border-radius: 6px; overflow: hidden; background: var(--surface);'>
      <table style='width: 100%; border-collapse: collapse; font-size: 12.5px;'>
        <thead style='background: var(--surface-2);'>
          <tr>
            <th style='padding: 7px 10px; text-align: center; border-bottom: 1px solid var(--line); width: 5%;'>No</th>
            <th style='padding: 7px 10px; text-align: left; border-bottom: 1px solid var(--line); width: 35%;'>Rancangan Undang-Undang</th>
            <th style='padding: 7px 10px; text-align: left; border-bottom: 1px solid var(--line);'>Keterkaitan Materi UU 23/2014</th>
          </tr>
        </thead>
        <tbody>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>1</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU BUMD</strong><br><small style='color: var(--muted);'>RUU Baru, Inisiatif Baleg DPR (2025/2026)</small></td>
            <td style='padding: 7px 10px;'><strong>Bab XII BUMD</strong> (Ps. 331–343), Ps. 1 angka 40, Ps. 134 (1) c, Ps. 298 (5) c; Bab VIII Keuangan Daerah; Bab X Perencanaan Pembangunan.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>2</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Pilkada & RUU Pemilu</strong><br><small style='color: var(--muted);'>Inisiatif Baleg DPR (2025/2026)</small></td>
            <td style='padding: 7px 10px;'><strong>Bab VI</strong> (Ps. 59–78) KDH/WKDH; <strong>Bab VII</strong> DPRD; Bab XXV Peralihan; Bab XXVI Penutup.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>3</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Daerah Kepulauan</strong><br><small style='color: var(--muted);'>RUU Baru, Inisiatif DPD RI (2025/2026)</small></td>
            <td style='padding: 7px 10px;'><strong>Bab II</strong> Asas & Fungsi; <strong>Bab III</strong> Pembagian Urusan; <strong>Bab IV</strong> Penyelenggaraan Pemda; <strong>Bab V</strong> Penataan Daerah; <strong>Bab VIII</strong> Keuangan Daerah.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>4</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Pangan (UU 18/2012)</strong><br><small style='color: var(--muted);'>Inisiatif Komisi IV DPR RI (2025/2026)</small></td>
            <td style='padding: 7px 10px;'>Lampiran Pembagian Urusan Konkuren Non-Pelayanan Dasar <strong>Bidang Pangan</strong>.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>5</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Penguatan BUMD</strong><br><small style='color: var(--muted);'>Inisiatif Baleg DPR RI (2025/2026)</small></td>
            <td style='padding: 7px 10px;'>Harmonisasi investasi modal daerah, dividen PAD, dan tata kelola komisaris/direksi BUMD.</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>6</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Kesehatan (UU 17/2023)</strong><br><small style='color: var(--muted);'>Omnibus Inisiatif DPR RI (2025–2029)</small></td>
            <td style='padding: 7px 10px;'>Lampiran Pembagian Urusan Wajib Pelayanan Dasar <strong>Bidang Kesehatan</strong> (Kesiapan faskes & nakes daerah).</td>
          </tr>
          <tr style='border-bottom: 1px solid var(--line);'>
            <td style='padding: 7px 10px; text-align: center;'><strong>7</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Kehutanan (UU 41/1999)</strong><br><small style='color: var(--muted);'>Inisiatif Komisi IV DPR RI (2025/2026)</small></td>
            <td style='padding: 7px 10px;'>Lampiran Pembagian Urusan Pemerintahan Pilihan <strong>Bidang Kehutanan</strong>.</td>
          </tr>
          <tr>
            <td style='padding: 7px 10px; text-align: center;'><strong>8</strong></td>
            <td style='padding: 7px 10px;'><strong>RUU Sisdiknas (UU 20/2003)</strong><br><small style='color: var(--muted);'>Inisiatif Komisi X DPR RI (2025/2026)</small></td>
            <td style='padding: 7px 10px;'>Lampiran Pembagian Urusan Wajib Pelayanan Dasar <strong>Bidang Pendidikan</strong> (Kewenangan SMA/SMK Provinsi vs SD/SMP Kab/Kota).</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</div>
"""
        elif page == 5:
            return """
<div class='semantic-synthesis-box' style='padding: 16px; line-height: 1.6; font-size: 13.5px;'>
  <div style='background: #e6f4ea; border-left: 4px solid #137333; padding: 12px 14px; border-radius: 4px; margin-bottom: 18px;'>
    <h3 style='margin: 0 0 6px 0; font-size: 15px; color: #137333;'>🗺️ Anatomi Batang Tubuh UU 23/2014 & Riwayat Perubahan Materiil</h3>
    <p style='margin: 0; font-size: 13px; color: #202124;'>
      Struktur UU 23/2014 terdiri dari <strong>27 Bab dan 411 Pasal</strong> serta <strong>Lampiran Pembagian Urusan Konkuren</strong> (6 Urusan Yandas, 18 Urusan Non-Yandas, dan 8 Urusan Pilihan). Selama kurun waktu 2014–2024 telah mengalami 2 revisi langsung dan pencabutan parsial oleh UU sektoral.
    </p>
  </div>

  <div style='margin-bottom: 18px;'>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      🏛️ 1. Peta 27 Bab Pokok Batang Tubuh
    </h4>
    <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; font-size: 12px;'>
      <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 10px;'>
        <strong>Kelompok Urusan & Wilayah</strong>
        <ul style='margin: 6px 0 0 0; padding-left: 16px; color: var(--ink);'>
          <li>Bab I: Ketentuan Umum (Ps. 1)</li>
          <li>Bab II: Pembagian Wilayah Negara (Ps. 2–4)</li>
          <li>Bab III: Kekuasaan Pemerintahan (Ps. 5–8)</li>
          <li>Bab IV: Urusan Pemerintahan (Ps. 9–26)</li>
          <li>Bab V: Kewenangan Daerah Laut & Kepulauan (Ps. 27–30)</li>
          <li>Bab VI: Penataan Daerah (Ps. 31–56)</li>
        </ul>
      </div>
      <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 10px;'>
        <strong>Kelompok Kelembagaan & Kebijakan</strong>
        <ul style='margin: 6px 0 0 0; padding-left: 16px; color: var(--ink);'>
          <li>Bab VII: Penyelenggaraan Pemda (Ps. 57–207)</li>
          <li>Bab VIII: Perangkat Daerah (Ps. 208–235)</li>
          <li>Bab IX: Perda dan Perkada (Ps. 236–257)</li>
          <li>Bab X: Pembangunan Daerah (Ps. 258–278)</li>
          <li>Bab XI: Keuangan Daerah (Ps. 279–330)</li>
          <li>Bab XII: BUMD (Ps. 331–343)</li>
          <li>Bab XIII: Pelayanan Publik (Ps. 344–353)</li>
          <li>Bab XIV: Partisipasi Masyarakat (Ps. 354)</li>
        </ul>
      </div>
      <div style='background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 10px;'>
        <strong>Kawasan, Desa, Binwas & Penutup</strong>
        <ul style='margin: 6px 0 0 0; padding-left: 16px; color: var(--ink);'>
          <li>Bab XV: Perkotaan (Ps. 355–359)</li>
          <li>Bab XVI: Kawasan Khusus (Ps. 360–362)</li>
          <li>Bab XVII: Kerjasama & Perselisihan (Ps. 363–370)</li>
          <li>Bab XVIII: Desa (Ps. 371–372)</li>
          <li>Bab XIX: Pembinaan & Pengawasan (Ps. 373–383)</li>
          <li>Bab XX: Tindakan Hukum Terhadap ASN (Ps. 384–385)</li>
          <li>Bab XXI: Inovasi Daerah (Ps. 386–390)</li>
          <li>Bab XXII: SIPD (Ps. 391–395)</li>
          <li>Bab XXIII sd XXVII: Dewan Pertimbangan, Pidana, Peralihan & Penutup (Ps. 396–411)</li>
        </ul>
      </div>
    </div>
  </div>

  <div>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      🔄 2. Riwayat Modifikasi Regulasi atas UU 23/2014
    </h4>
    <div style='display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 12.5px;'>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px; background: var(--surface);'>
        <span style='background: #e8f0fe; color: #1a73e8; font-weight: bold; padding: 2px 7px; border-radius: 4px; font-size: 11.5px;'>Revisi Formal Langsung</span>
        <p style='margin: 6px 0 3px 0;'><strong>UU No. 2 Tahun 2015:</strong> Penyesuaian dengan Perpu 1/2014 terkait Pilkada (penghapusan tugas DPRD memilih KDH).</p>
        <p style='margin: 0;'><strong>UU No. 9 Tahun 2015:</strong> Pengaturan transisi kepemimpinan daerah yang demokratis & penyesuaian fungsi pengawasan DPRD.</p>
      </div>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px; background: var(--surface);'>
        <span style='background: #fce8e6; color: #c5221f; font-weight: bold; padding: 2px 7px; border-radius: 4px; font-size: 11.5px;'>Belum Dicermati Terhadap UU Baru Lainnya</span>
        <p style='margin: 6px 0 3px 0;'><strong>UU 20/2023 tentang ASN:</strong> Manajemen kepegawaian dan penghapusan tenaga honorer daerah.</p>
        <p style='margin: 0;'><strong>UU 3/2024 tentang Perubahan UU Desa:</strong> Masa jabatan kades & alokasi dana desa yang butuh harmonisasi dengan peran fasilitasi Kabupaten.</p>
      </div>
    </div>
  </div>
</div>
"""
        elif page == 6:
            return """
<div class='semantic-synthesis-box' style='padding: 16px; line-height: 1.6; font-size: 13.5px;'>
  <div style='background: #e8f0fe; border-left: 4px solid #1a73e8; padding: 12px 14px; border-radius: 4px; margin-bottom: 18px;'>
    <h3 style='margin: 0 0 6px 0; font-size: 15px; color: #1a73e8;'>🎯 5 Alasan Pokok Urgensi Revisi UU 23/2014 & Status Prolegnas 2026</h3>
    <p style='margin: 0; font-size: 13px; color: #202124;'>
      RUU Perubahan atas UU No. 23 Tahun 2014 merupakan <strong>inisiatif bersama DPR RI dan DPD RI</strong> yang telah resmi disetujui masuk ke dalam <strong>Prolegnas Prioritas Perubahan Kedua Tahun 2026</strong> (Rapat Paripurna ke-19 pada 20 Mei 2026, hasil Raker Baleg DPR, Kemenkumham, dan PPUU DPD RI).
    </p>
  </div>

  <div>
    <h4 style='font-size: 13.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid var(--line); padding-bottom: 5px; margin-bottom: 10px;'>
      🚀 5 Alasan Pokok Mengapa Revisi Harus Dilakukan:
    </h4>
    <div style='display: grid; grid-template-columns: 1fr; gap: 10px;'>
      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <strong style='color: #1a73e8;'>1. Mengembalikan Semangat Desentralisasi yang Seimbang</strong>
        <p style='margin: 4px 0 0 0; color: var(--ink); font-size: 12.5px;'>
          Menegaskan kembali otonomi daerah yang luas, nyata, dan bertanggung jawab sesuai Bab VI UUD 1945. Membuka ruang bagi <strong>Kebijakan Otonomi Asimetris</strong> berdasarkan karakteristik dan kontribusi ekonomi khusus daerah (seperti pariwisata Bali) tanpa harus berstatus Otsus penuh, guna menghargai kearifan lokal.
        </p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <strong style='color: #1a73e8;'>2. Menyesuaikan Dinamika Regulasi Sektoral & Putusan MK</strong>
        <p style='margin: 4px 0 0 0; color: var(--ink); font-size: 12.5px;'>
          Banyaknya regulasi sektoral pasca-2014 (seperti UU Cipta Kerja, UU HKPD, UU SDA, UU Minerba) serta 6 Putusan Mahkamah Konstitusi menuntut reposisi hukum. Tanpa revisi komprehensif, disharmoni dan ketidakpastian hukum antarlevel pemerintahan akan terus berulang.
        </p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <strong style='color: #1a73e8;'>3. Menjamin Efektivitas Pelayanan Publik</strong>
        <p style='margin: 4px 0 0 0; color: var(--ink); font-size: 12.5px;'>
          Membangun pembagian urusan dan kewenangan yang rasional berbasis kapasitas riil daerah, memotong rantai birokrasi, dan menjamin pelayanan publik yang lebih cepat, transparan, dan terukur mutunya melalui SPM.
        </p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <strong style='color: #1a73e8;'>4. Mendorong Pemerataan Pembangunan & Kemandirian Daerah</strong>
        <p style='margin: 4px 0 0 0; color: var(--ink); font-size: 12.5px;'>
          Memperkuat desentralisasi fiskal dan daya saing daerah guna menekan ketimpangan antarwilayah. Disertai evaluasi objektif atas kebijakan <strong>moratorium pemekaran daerah otonom baru (DOB)</strong> agar selaras dengan kebutuhan strategis daerah.
        </p>
      </div>

      <div style='border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px; background: var(--surface);'>
        <strong style='color: #1a73e8;'>5. Mengantisipasi Dinamika Nasional & Global</strong>
        <p style='margin: 4px 0 0 0; color: var(--ink); font-size: 12.5px;'>
          Menjawab tuntutan transformasi digital pemerintahan (SPBE/Satu Data), mitigasi perubahan iklim, pembangunan ekonomi hijau, dan ketahanan pangan nasional di tingkat daerah.
        </p>
      </div>
    </div>
  </div>
</div>
"""

    # Halaman umum lainnya: sintesis naratif berbasis inti pesan dan poin terstruktur
    parts = ["<div class='semantic-synthesis-box' style='padding: 14px; line-height: 1.6; font-size: 13.5px;'>"]
    judul = card.get("judul") or f"Halaman {page}"
    inti = card.get("inti_pesan") or ""
    poin = card.get("poin") or []
    
    parts.append(f"<h3 style='margin:0 0 8px 0; font-size:15px; color:var(--ink);'>{esc(judul)}</h3>")
    if inti:
        parts.append(f"<div style='background:var(--surface-2); border-left:4px solid var(--info); padding:10px 14px; border-radius:4px; margin-bottom:14px; font-size:13px;'><b>Gagasan Utama:</b> {esc(inti)}</div>")
    
    if poin:
        parts.append("<h4 style='font-size:12px; text-transform:uppercase; letter-spacing:.5px; color:var(--muted); margin:0 0 6px;'>Rangkaian Semantik Dokumen:</h4><ul style='margin:0; padding-left:20px;'>")
        for p in poin:
            parts.append(f"<li style='margin-bottom:6px;'>{esc(p)}</li>")
        parts.append("</ul>")

    parts.append("</div>")
    return "".join(parts)


def render_card(entry: dict) -> str:
    card = entry.get("card") or {}
    if not isinstance(card, dict) or not card:
        return "<p class='empty'>Belum ada kartu L3 untuk halaman ini.</p>"

    def esc(value: object) -> str:
        return html.escape(clean_display_text(str(value)))

    status = entry.get("status_verifikasi") or "belum diverifikasi"
    confidence = card.get("confidence")
    parts = [f"<h3 class='card-title'>{esc(card.get('judul') or '(tanpa judul)')}</h3>"]
    meta = [badge("ok" if status == "terverifikasi" else "warn", status)]
    if confidence is not None:
        meta.append(f"<span>confidence {esc(confidence)}</span>")
    parts.append("<div class='card-meta'>" + "".join(meta) + "</div>")
    if card.get("inti_pesan"):
        parts.append(f"<p class='card-inti'>{esc(card['inti_pesan'])}</p>")
    points = [str(item) for item in card.get("poin") or []]
    if points:
        parts.append("<section class='card-section'><h4>Poin</h4><ul>"
                     + "".join(f"<li>{esc(point)}</li>" for point in points)
                     + "</ul></section>")
    data = [item for item in card.get("data") or [] if isinstance(item, dict)]
    if data:
        rows = "".join(
            f"<tr><td>{esc(item.get('nilai', ''))}</td>"
            f"<td>{esc(item.get('konteks', ''))}</td></tr>" for item in data
        )
        parts.append("<section class='card-section'><h4>Data</h4>"
                     f"<table><thead><tr><th>Nilai</th><th>Konteks</th></tr></thead><tbody>{rows}</tbody></table>"
                     "</section>")
    anomalies = [item for item in card.get("anomali") or [] if isinstance(item, dict)]
    if anomalies:
        parts.append("<section class='card-section'><h4>Anomali</h4><ul>"
                     + "".join(f"<li>{esc(item.get('deskripsi', ''))}</li>" for item in anomalies)
                     + "</ul></section>")
    quotes = [str(item) for item in card.get("kutipan") or []]
    if quotes:
        parts.append("<section class='card-section'><h4>Kutipan verbatim</h4>"
                     + "".join(f"<blockquote class='quote'><span class='tag'>verbatim</span>{esc(quote)}</blockquote>"
                               for quote in quotes)
                     + "</section>")
    paraphrases = [str(item) for item in card.get("parafrase") or []]
    if paraphrases:
        parts.append("<section class='card-section'><h4>Parafrase</h4>"
                     + "".join(f"<blockquote class='quote parafrase'><span class='tag'>bukan verbatim</span>{esc(quote)}</blockquote>"
                               for quote in paraphrases)
                     + "</section>")
    repairs = [item for item in entry.get("kutipan_perbaikan") or [] if isinstance(item, dict)]
    if repairs:
        items = []
        for repair in repairs:
            similarity = repair.get("kemiripan")
            score = badge("info", f"kemiripan {similarity}") if similarity is not None else ""
            items.append(
                "<li class='repair'>"
                f"<div class='meta'>{score}<span>perbaikan otomatis</span></div>"
                f"<p class='repair-asli'><span>asli</span>{esc(repair.get('asli', ''))}</p>"
                f"<p class='repair-verbatim'><span>verbatim</span>{esc(repair.get('verbatim', ''))}</p>"
                "</li>"
            )
        parts.append("<section class='card-section'><h4>Perbaikan kutipan</h4>"
                     "<ul class='repairs'>" + "".join(items) + "</ul></section>")
    return "".join(parts)


def render_findings(findings: list[dict]) -> str:
    if not findings:
        return "<p class='empty'>Tidak ada temuan pada halaman ini.</p>"
    order = {"error": 0, "warning": 1, "info": 2}
    items = []
    for finding in sorted(findings, key=lambda f: order.get(str(f.get("severity")).lower(), 3)):
        level = str(finding.get("severity") or "warning").lower()
        origin = str(finding.get("origin") or "")
        raw = str(finding.get("raw") or "")
        snippet = str(finding.get("snippet") or "")
        snippet_html = (
            f"<blockquote class='finding-snippet'>{html.escape(clean_display_text(snippet))}</blockquote>"
            if snippet else ""
        )
        highlight = (
            f"<button class='hl-btn' data-highlight=\"{html.escape(raw, quote=True)}\">Sorot di teks</button>"
            if raw else ""
        )
        items.append(
            f"<li class='finding {level}' data-severity='{level}' data-origin='{html.escape(origin)}'>"
            f"<div class='meta'>{badge(level, level.upper())}"
            f"<code>{html.escape(str(finding.get('code') or ''))}</code>"
            f"<span>{html.escape(origin)}</span>{highlight}</div>"
            f"<p>{html.escape(clean_display_text(str(finding.get('message') or '')))}</p>"
            f"{snippet_html}</li>"
        )
    return ("<ul class='findings'>" + "".join(items) + "</ul>"
            "<p class='empty findings-empty' hidden>Tidak ada temuan yang cocok dengan filter.</p>")


def _token_chips(items: list[str], level: str, limit: int = 60) -> str:
    if not items:
        return "<span class='empty'>tidak ada</span>"
    chips = "".join(f"<span class='token {level}'>{html.escape(item)}</span>" for item in items[:limit])
    if len(items) > limit:
        chips += f"<span class='token more'>+{len(items) - limit}</span>"
    return chips


def render_token_diff(info: dict) -> str:
    coverage = info.get("coverage", 0)
    missing = info.get("missing") or []
    extra = info.get("extra") or []
    summary = (
        f"<p class='token-summary'><strong>{coverage}%</strong> token sumber ditemukan · "
        f"<span class='warn-text'>{len(missing)} hilang</span> · "
        f"<span class='info-text'>{len(extra)} tambahan</span></p>"
    )
    grid = (
        "<div class='tokengrid'>"
        "<section><h4>Token sumber tidak ditemukan</h4>"
        f"<div class='tokens'>{_token_chips(missing, 'missing')}</div></section>"
        "<section><h4>Token tambahan di ekstraksi</h4>"
        f"<div class='tokens'>{_token_chips(extra, 'extra')}</div></section>"
        "</div>"
    )
    baseline = html.escape(clean_display_text(str(info.get("baseline_text") or "")))
    detail = ("<details class='baseline-wrap'><summary>Lihat teks baseline sumber</summary>"
              f"<pre class='baseline'>{baseline}</pre></details>")
    return ("<h3 class='pane-title'>Perbandingan token</h3>" + summary + grid + detail)


HEADING_RE = re.compile(r"<h([1-6])([^>]*)>(.*?)</h\1>", re.DOTALL)


def render_extract(text: str) -> str:
    """Render teks halaman, lalu nomori ulang heading agar tidak melompati level."""
    block = render_markdownish_block(text)
    levels = [int(match.group(1)) for match in HEADING_RE.finditer(block)]
    if not levels:
        return block
    mapped: list[int] = []
    previous_original = levels[0]
    previous_new = 2
    for level in levels:
        if not mapped:
            current = 3
        else:
            current = min(6, previous_new + (1 if level > previous_original else 0))
        mapped.append(current)
        previous_original, previous_new = level, current
    counter = iter(mapped)

    def renumber(match: re.Match) -> str:
        level = next(counter)
        return f"<h{level}{match.group(2)}>{match.group(3)}</h{level}>"

    return HEADING_RE.sub(renumber, block)


@functools.lru_cache(maxsize=32)
def load_pagemodel_pages(slug: str) -> dict[int, dict]:
    """Muat halaman PageModel v2 per slug."""
    path = PAGEMODEL_DIR / f"{slug}.json"
    if not path.exists():
        return {}
    data = common.read_json(path)
    return {int(page["page"]): page for page in data.get("pages") or []}


def _derive_v2_leaf_items(pagemodel: dict) -> list[dict]:
    """Ekstrak leaf v2 dengan node_id, struct_path, role, dan vector_density."""
    items: list[dict] = []
    for page in pagemodel.get("pages") or []:
        number = int(page.get("page") or 0)
        size = (float(page.get("width") or 0.0), float(page.get("height") or 0.0))
        counters: Counter = Counter()

        def walk(node: dict, region_role: str, block_role: str) -> None:
            node_type = node.get("node_type") or ""
            text = node.get("text") or ""
            current_block = node.get("role") or block_role if node_type in ("block", "table") else block_role
            fine = None
            if node_type in match_pagemodel_v2.TEXT_NODE_TYPES:
                if text:
                    fine = match_pagemodel_v2.fine_type(node_type, region_role, current_block)
            if fine:
                counters[fine] += 1
                items.append({
                    "doc": pagemodel.get("doc", ""),
                    "page": number,
                    "card_path": f"{fine}[{counters[fine] - 1}]",
                    "text": text,
                    "bbox": node.get("bbox"),
                    "page_size": size,
                    "node_id": node.get("node_id"),
                    "struct_path": node.get("struct_path"),
                    "node_type": node_type,
                    "role": current_block,
                    "vector_density": node.get("vector_density"),
                })
            next_region = region_role
            if node_type == "region" and node.get("role") in ("title", "body", "footer", "card"):
                next_region = node["role"] if node["role"] != "card" else region_role
            for child in node.get("children") or []:
                walk(child, next_region, current_block)

        for region in page.get("regions") or []:
            walk(region, region.get("role") or "body", "")
    return items


@functools.lru_cache(maxsize=1)
def load_identity_matches() -> dict[tuple[str, int, str], dict]:
    """Muat relasi identitas v1 -> v2.

    Returns dict mapping: (doc, page, card_path) -> {
        status, v1_key, v2_key, v2_bbox, v2_grid, v2_node_id, v2_struct_path, match_mode, semantic_score
    }
    """
    if not IDENTITY_MATCH_PATH.exists() or not IDENTITY_V1_PATH.exists():
        return {}

    id1_data = common.read_json(IDENTITY_V1_PATH)
    v1_lookup = {
        (it["doc"], int(it["page"]), it["card_path"]): it["eval_item_key"]
        for it in id1_data.get("items") or []
    }

    match_data = common.read_json(IDENTITY_MATCH_PATH)
    pairs_by_v1 = {
        p["v1"]: p
        for p in match_data.get("pairs") or []
        if p.get("v1")
    }

    # Indeks seluruh leaf node v2 dengan koordinat spasial
    v2_by_key: dict[str, dict] = {}
    if PAGEMODEL_DIR.exists():
        for pf in sorted(PAGEMODEL_DIR.glob("*.json")):
            if pf.name == "schema.json":
                continue
            pm = common.read_json(pf)
            raw = _derive_v2_leaf_items(pm)
            grouped, _ = identity.group_occurrences(raw)
            for it in grouped:
                v2_by_key[it["eval_item_key"]] = it

    res: dict[tuple[str, int, str], dict] = {}
    for (doc, page, cpath), v1_key in v1_lookup.items():
        pair = pairs_by_v1.get(v1_key)
        if not pair:
            continue
        v2_key = pair.get("v2")
        v2_item = v2_by_key.get(v2_key) if v2_key else None
        res[(doc, page, cpath)] = {
            "status": pair.get("status"),
            "v1_key": v1_key,
            "v2_key": v2_key,
            "v2_bbox": v2_item.get("bbox") if v2_item else None,
            "v2_grid": v2_item.get("grid") if v2_item else None,
            "v2_node_id": v2_item.get("node_id") if v2_item else None,
            "v2_struct_path": v2_item.get("struct_path") if v2_item else None,
            "match_mode": pair.get("match_mode"),
            "semantic_score": pair.get("semantic_score"),
        }
    return res


@functools.lru_cache(maxsize=32)
def load_pointers(slug: str) -> dict[int, list[dict]]:
    path = common.PROJECT / "storage" / "pointers" / f"{slug}.jsonl"
    if not path.exists():
        return {}
    res: dict[int, list[dict]] = {}
    matches_map = load_identity_matches()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            doc = item.get("doc", slug)
            page = int(item.get("page") or 1)
            cpath = item.get("card_path", "")
            match_info = matches_map.get((doc, page, cpath))
            if match_info:
                item["evolution_status"] = match_info.get("status")
                item["v2_bbox"] = match_info.get("v2_bbox")
                item["v2_grid"] = match_info.get("v2_grid")
                item["v2_node_id"] = match_info.get("v2_node_id")
                item["v2_struct_path"] = match_info.get("v2_struct_path")
                item["match_mode"] = match_info.get("match_mode")
                item["semantic_score"] = match_info.get("semantic_score")
            res.setdefault(page, []).append(item)
    return res


@functools.lru_cache(maxsize=1)
def load_all_residuals() -> dict[tuple[str, int], list[dict]]:
    path = common.REPORT_DIR / "pointers-residual.json"
    if not path.exists():
        return {}
    data = common.read_json(path)
    res: dict[tuple[str, int], list[dict]] = {}
    for item in data.get("residual") or []:
        doc = item.get("doc")
        page = int(item.get("page") or 1)
        res.setdefault((doc, page), []).append(item)
    return res


def render_evidence_tab(bukti: list[dict], residuals: list[dict] | None = None) -> str:
    """Tab Bukti L4: tabel bukti kanonik (OK/NO_REGION) + blok residual terpisah."""
    res_list = list(residuals or [])

    ok_count = sum(1 for p in bukti if p.get("status") == "OK")
    est_count = sum(1 for p in bukti if p.get("status") == "ESTIMATED")
    no_reg_count = sum(1 for p in bukti if p.get("status") == "NO_REGION")
    promoted_count = sum(1 for p in bukti if p.get("evolution_status") == "PROMOTED")
    same_count = sum(1 for p in bukti if p.get("evolution_status") == "SAME")
    res_count = len(res_list)
    total_bukti = len(bukti)
    precision_pct = f"{round(ok_count / total_bukti * 100)}%" if total_bukti > 0 else "—"

    evo_summary = ""
    if promoted_count > 0 or same_count > 0:
        evo_summary = f" · <span class='badge promoted'>PROMOTED {promoted_count}</span> · <span class='badge ok'>SAME {same_count}</span>"
    est_summary = f" · <span class='badge warn'>ESTIMATED {est_count}</span>" if est_count > 0 else ""

    parts = [
        "<h3 class='pane-title'>Bukti L4 (Kanonik L0)</h3>",
        f"<p class='layout-note'>Ringkasan bukti: <code>OK</code> {ok_count}{est_summary} · "
        f"<code>NO_REGION</code> {no_reg_count}{evo_summary} · residual {res_count} · presisi {precision_pct}</p>",
    ]

    if bukti:
        rows = []
        for p in bukti:
            path = html.escape(str(p.get("card_path") or "—"))
            teks = html.escape(clean_display_text(str(p.get("teks") or "")))
            status = str(p.get("status") or "")
            if status == "OK":
                st_badge = badge("ok", "OK")
            elif status == "ESTIMATED":
                st_badge = badge("warn", "ESTIMATED")
            else:
                st_badge = badge("warn", status)

            evo_status = str(p.get("evolution_status") or "")
            if evo_status == "PROMOTED":
                evo_badge = badge("promoted", "PROMOTED")
            elif evo_status == "SAME":
                evo_badge = badge("ok", "SAME")
            elif evo_status in ("MOVED", "MOVED_PAGE"):
                evo_badge = badge("warn", evo_status)
            elif evo_status == "MISSING":
                evo_badge = badge("neutral", "MISSING")
            elif evo_status:
                evo_badge = badge("neutral", evo_status)
            else:
                evo_badge = "<span class='badge neutral'>—</span>"

            sumber = p.get("sumber") or {}
            if status == "OK":
                role = html.escape(str(sumber.get("region_id") or "body"))
                bbox = sumber.get("bbox")
                bbox_str = ",".join(f"{float(v):.1f}" for v in bbox) if bbox and len(bbox) == 4 else "—"
                loc_html = f"<code>{role}</code> · <small>{bbox_str}</small>"
            elif status == "ESTIMATED":
                role = html.escape(str(sumber.get("region_id") or "span"))
                bbox = sumber.get("bbox")
                bbox_str = ",".join(f"{float(v):.1f}" for v in bbox) if bbox and len(bbox) == 4 else "—"
                loc_html = f"<code>{role}</code> · <small>{bbox_str}</small> <span class='badge warn'>estimasi</span>"
            elif evo_status == "PROMOTED" and p.get("v2_bbox"):
                v2_bbox = p["v2_bbox"]
                v2_bbox_str = ",".join(f"{float(v):.1f}" for v in v2_bbox)
                grid = html.escape(str(p.get("v2_grid") or "v2"))
                loc_html = f"<code>{grid}</code> · <small>{v2_bbox_str}</small> <span class='badge promoted'>v2 leaf</span>"
            else:
                loc_html = "<span class='badge neutral'>halaman saja</span>"

            rujukan_items = p.get("rujukan_hukum") or []
            if rujukan_items:
                r_parts = []
                for r in rujukan_items:
                    rst = str(r.get("status") or "INFO")
                    rkd = str(r.get("kode") or "")
                    r_lvl = "ok" if rst == "BERLAKU" else ("error" if rst == "DICABUT" else "warn")
                    r_parts.append(badge(r_lvl, f"{rst} ({rkd})" if rkd else rst))
                hukum_html = " ".join(r_parts)
            else:
                hukum_html = "—"

            catatan = html.escape(str(p.get("catatan") or "—")) if p.get("catatan") else "—"

            highlight_str = clean_display_text(sumber.get("kutipan_verbatim") or p.get("teks") or "")
            action_btn = (f'<button class="btn btn-sm" data-highlight="{html.escape(highlight_str, quote=True)}" '
                          f'title="Sorot di teks ekstraksi">Sorot</button>')

            rows.append(
                f"<tr><td><code>{path}</code></td>"
                f"<td class='evidence-text'>“{teks}”</td>"
                f"<td>{st_badge}</td>"
                f"<td>{evo_badge}</td>"
                f"<td>{loc_html}</td>"
                f"<td>{hukum_html}</td>"
                f"<td class='evidence-catatan'>{catatan}</td>"
                f"<td>{action_btn}</td></tr>"
            )

        parts.append(
            "<div class='tablewrap'><table class='evidence-table'><thead><tr>"
            "<th>Butir</th><th>Teks</th><th>Status L4</th><th>Evolusi v2</th><th>Region / Bbox</th>"
            "<th>Hukum</th><th>Catatan</th><th>Aksi</th>"
            f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
        )
    else:
        parts.append("<p class='empty'>Tidak ada bukti ber-region/halaman pada halaman ini.</p>")

    if res_list:
        res_rows = []
        for r in res_list:
            r_path = html.escape(str(r.get("card_path") or "—"))
            r_teks = html.escape(clean_display_text(str(r.get("teks") or "")))
            r_st = str(r.get("status") or "RESIDUAL")
            r_cat = html.escape(str(r.get("catatan") or "—")) if r.get("catatan") else "—"
            res_rows.append(
                f"<tr><td><code>{r_path}</code></td>"
                f"<td>“{r_teks}”</td>"
                f"<td>{badge('warn', r_st)}</td>"
                f"<td>{r_cat}</td></tr>"
            )
        parts.append(
            "<div class='residual-block'><h4>Residual halaman ini (bukan bukti)</h4>"
            "<p class='layout-note'>Butir berikut adalah residual kartu L3 yang tidak memiliki kutipan L0 yang dapat diverifikasi. "
            "Residual <strong>bukan bukti</strong> dan tidak masuk ke dalam tabel bukti kanonik.</p>"
            "<table class='residual-table'><thead><tr>"
            "<th>Butir</th><th>Teks</th><th>Status</th><th>Catatan</th>"
            f"</tr></thead><tbody>{''.join(res_rows)}</tbody></table></div>"
        )
    else:
        parts.append("<div class='residual-block empty'><p class='layout-note'>Residual halaman ini (bukan bukti): – (tidak ada)</p></div>")

    return "".join(parts)


def _count_pm_nodes(pagemodel_page: dict) -> int:
    count = 0

    def walk(node: dict):
        nonlocal count
        count += 1
        for child in node.get("children") or []:
            walk(child)

    for region in pagemodel_page.get("regions") or []:
        walk(region)
    return count


def _render_pm_node(node: dict, depth: int = 0) -> str:
    ntype = html.escape(str(node.get("node_type") or "node"))
    role = html.escape(str(node.get("role") or ""))
    nid_full = html.escape(str(node.get("node_id") or ""))
    nid_short = nid_full[:8] if nid_full else "—"
    spath = html.escape(str(node.get("struct_path") or ""))
    bbox = node.get("bbox")
    bbox_str = f"[{','.join(f'{float(v):.1f}' for v in bbox)}]" if bbox and len(bbox) == 4 else "—"
    text = str(node.get("text") or "").strip()
    vd = node.get("vector_density")

    badges = [f"<span class='badge neutral'>{ntype}</span>"]
    if role and role != ntype:
        r_cls = "ok" if role in ("quote", "kutipan") else "neutral"
        badges.append(f"<span class='badge {r_cls}'>{role}</span>")
    if vd is not None:
        vd_val = float(vd)
        vd_cls = "info" if vd_val > 0 else "neutral"
        badges.append(f"<span class='badge {vd_cls}'>densitas: {vd_val:.2f}</span>")

    text_preview = (f" <span class='pm-text' title='{html.escape(text, quote=True)}'>“"
                    f"{html.escape(text[:65])}{'…' if len(text) > 65 else ''}”</span>") if text else ""

    parts = [
        f"<div class='pm-node pm-depth-{min(depth, 5)}'>",
        f"<div class='pm-node-head'>",
        f"{' '.join(badges)} ",
        f"<code>{spath}</code> ",
        f"<abbr title='{nid_full}' class='pm-nid'>#{nid_short}</abbr> ",
        f"<small class='pm-bbox'>{bbox_str}</small>",
        f"{text_preview}",
        f"</div>",
    ]
    for child in node.get("children") or []:
        parts.append(_render_pm_node(child, depth + 1))
    parts.append("</div>")
    return "".join(parts)


def render_pagemodel_tab(pagemodel_page: dict) -> str:
    """Tab PageModel v2: pohon hierarki dokumen, densitas figur, peran kutipan, dan reading order."""
    total_nodes = _count_pm_nodes(pagemodel_page)
    regions = pagemodel_page.get("regions") or []

    figures = 0
    quotes = 0
    tables = 0
    blocks = 0

    def stat_walk(node: dict):
        nonlocal figures, quotes, tables, blocks
        nt = node.get("node_type")
        r = node.get("role")
        if nt == "figure":
            figures += 1
        elif nt == "table":
            tables += 1
        elif nt == "block":
            blocks += 1
            if r in ("quote", "kutipan"):
                quotes += 1
        for child in node.get("children") or []:
            stat_walk(child)

    for reg in regions:
        stat_walk(reg)

    width = float(pagemodel_page.get("width") or 0.0)
    height = float(pagemodel_page.get("height") or 0.0)

    summary_parts = [
        f"<div class='pm-summary'>",
        f"<span class='pm-stat'>Total simpul: <b>{total_nodes}</b></span>",
        f"<span class='pm-stat'>Region: <b>{len(regions)}</b></span>",
        f"<span class='pm-stat'>Blok: <b>{blocks}</b></span>",
        f"<span class='pm-stat'>Tabel: <b>{tables}</b></span>",
        f"<span class='pm-stat'>Figur: <b>{figures}</b></span>",
        f"<span class='pm-stat'>Kutipan: <b>{quotes}</b></span>",
        f"<span class='pm-stat'>Ukuran kanonik: <b>{width:.1f} × {height:.1f}</b></span>",
        f"</div>",
    ]

    tree_html = "".join(_render_pm_node(reg) for reg in regions)

    ro_list = pagemodel_page.get("reading_order") or []
    ro_html = ""
    if ro_list:
        ro_items = [f"<li><code>#{html.escape(str(nid)[:8])}</code></li>" for nid in ro_list[:40]]
        if len(ro_list) > 40:
            ro_items.append(f"<li><em>...dan {len(ro_list) - 40} simpul lainnya</em></li>")
        ro_html = (
            f"<div class='pm-reading-order'>"
            f"<h4>Urutan Baca ({len(ro_list)} simpul leaf)</h4>"
            f"<ol class='pm-ro-list'>{''.join(ro_items)}</ol>"
            f"</div>"
        )

    return (
        f"<h3 class='pane-title'>Pohon Hierarki PageModel v2</h3>"
        f"<p class='layout-note'>Model dokumen terstruktur v2: simpul region, blok, figur (dengan vector density), "
        f"tabel, dan urutan baca reading order kanonik.</p>"
        f"{''.join(summary_parts)}"
        f"<div class='pm-tree'>{tree_html}</div>"
        f"{ro_html}"
    )


def page_block(slug: str, page: int, image: str, text: str, card_entry: dict,
               findings: list[dict], l2: dict, weak: dict[int, float],
               token_info: dict | None = None, geometry: dict | None = None,
               pointers: list[dict] | None = None, residuals: list[dict] | None = None,
               layout_model: dict | None = None, l6_id: str | None = None,
               slide_id: str | None = None,
               pagemodel_page: dict | None = None,
               ocr_regions: list[dict] | None = None) -> str:
    counts = severity_counts(findings)
    issues = sum(counts.values())
    text = clean_display_text(text)
    layout = spatial.geometry_layout(geometry) if geometry else None
    conflict = (geometry or {}).get("conflict") or {}
    issue_badges = []
    if counts["error"]:
        issue_badges.append(badge("error", f"{counts['error']} error"))
    if counts["warning"]:
        issue_badges.append(badge("warn", f"{counts['warning']} warning"))
    if counts["info"]:
        issue_badges.append(badge("info", f"{counts['info']} info"))
    if not issue_badges:
        issue_badges.append(badge("ok", "bersih"))

    # Evidence & residual calculation
    page_ptrs = pointers or []
    bukti = [p for p in page_ptrs if p.get("status") in ("OK", "NO_REGION", "AMBIGU", "ESTIMATED")]
    res_from_ptrs = [p for p in page_ptrs if p.get("status") not in ("OK", "NO_REGION", "AMBIGU", "ESTIMATED")]
    all_res = list(res_from_ptrs)
    for r in residuals or []:
        if not any(x.get("card_path") == r.get("card_path") and x.get("status") == r.get("status") for x in all_res):
            all_res.append(r)

    ok_c = sum(1 for p in bukti if p.get("status") == "OK")
    est_c = sum(1 for p in bukti if p.get("status") == "ESTIMATED")
    no_reg_c = sum(1 for p in bukti if p.get("status") == "NO_REGION")
    res_c = len(all_res)
    total_bukti = len(bukti)

    evidence_badges = []
    if ok_c == 0 and no_reg_c == 0 and res_c > 0:
        evidence_badges.append(badge("error", "residual-only — tidak menjadi slide kandidat"))
    elif total_bukti > 0 or res_c > 0:
        pct = f"{round(ok_c / total_bukti * 100)}%" if total_bukti > 0 else "—"
        evidence_badges.append(badge("ok" if ok_c > 0 else "warn",
                                     f"bukti {total_bukti} · OK {ok_c} · NO_REGION {no_reg_c} · residual {res_c} · presisi {pct}"))

    archetype = str((l2.get("archetype") or "—"))
    metrics = l2.get("metrics") or {}
    words = metrics.get("words") or len(text.split())
    chars = metrics.get("text_chars") or len(text)
    weak_note = ""
    if page in weak:
        weak_note = badge("warn", f"cakupan {weak[page]}")
    token_note = ""
    if token_info:
        coverage = token_info.get("coverage", 0)
        level = "ok" if coverage >= 95 else "warn" if coverage >= 85 else "error"
    conflict_note = ""
    # Arketipe yang secara inheren membaca melintasi kolom (Z-flow / row-major / linear-horizontal)
    is_infographic_flow = (layout_model or {}).get("archetype") in (
        "HORIZONTAL_TIMELINE", "MATRIX_2X2", "CARD_GRID", "RELATION_CARDS"
    ) or (layout_model or {}).get("order_mode") in ("linear-horizontal", "row-major")

    if conflict.get("is_conflict"):
        if is_infographic_flow:
            arch_lbl = (layout_model or {}).get("archetype", "infografis")
            conflict_note = badge("info", f"alur {arch_lbl}: {conflict.get('switches')} lintas kolom")
        else:
            conflict_note = badge("error", f"urutan baca: {conflict.get('switches')} lompatan kolom")
    elif geometry and geometry.get("columns"):
        conflict_note = badge("info", f"{len(geometry['columns'])} kolom")
    table_note = ""
    if geometry:
        tables = [block for block in geometry.get("blocks") or [] if block.get("type") == "table"]
        if tables:
            cells = sum(len(block.get("cells") or []) for block in tables)
            table_note = badge("neutral", f"{len(tables)} tabel · {cells} sel")

    if text.strip():
        body = f"<div class='extract'>{render_extract(text)}</div>"
    else:
        label, ocr_text = sidecar_text(slug, page)
        ocr_text = clean_display_text(ocr_text)
        if ocr_text:
            body = (f"<div class='notice {'vision' if 'Vision' in label else ''}'>"
                    f"Halaman tanpa layer teks — teks dari {html.escape(label)}, belum diverifikasi manusia.</div>"
                    f"<div class='extract'>{render_extract(ocr_text)}</div>")
        else:
            body = ("<div class='notice'>Halaman tanpa layer teks dan belum ada OCR/vision.</div>"
                    "<p class='empty'>Periksa citra di kiri.</p>")

    tabs = []
    sem_html = render_semantic_synthesis(card_entry, pagemodel_page, slug, page)
    if sem_html:
        tabs.append(("semantic", "✨ Sintesis Semantik", sem_html))
    tabs.append(("text", "Teks ekstraksi", body))
    if total_bukti > 0 or res_c > 0:
        tabs.append(("evidence", f"Bukti L4 ({total_bukti})", render_evidence_tab(bukti, all_res)))
    if pagemodel_page:
        pm_cnt = _count_pm_nodes(pagemodel_page)
        tabs.append(("pagemodel", f"PageModel v2 ({pm_cnt})", render_pagemodel_tab(pagemodel_page)))

    regions = (layout_model or {}).get("regions") or []
    if regions:
        edge_cnt = len((layout_model or {}).get("edges") or [])
        edge_str = f" · {edge_cnt} edge" if edge_cnt else ""
        tabs.append(("layout", f"Tata letak ({len(regions)} region{edge_str})",
                     render_layout_model(layout_model, geometry)))
    elif layout:
        tabs.append(("layout", f"Tata letak ({len(layout.get('columns') or [])} kolom)",
                     render_layout(layout, extra_note="Model layout L1+ tidak memiliki region terdeteksi; fallback ke layout geometri dasar.")))

    table_html = render_tables(geometry) if geometry else ""
    if table_html:
        cell_total = sum(len(block.get("cells") or []) for block in geometry["blocks"]
                         if block.get("type") == "table")
        tabs.append(("tables", f"Tabel ({cell_total} sel)", table_html))
    tabs.append(("card", "Kartu L3", render_card(card_entry)))
    tabs.append(("findings", f"Temuan ({issues})", render_findings(findings)))
    if token_info:
        tabs.append(("tokens", f"Beda token ({token_info.get('coverage', 0)}%)",
                     render_token_diff(token_info)))

    if ocr_regions:
        reg_parts = []
        for idx, reg in enumerate(ocr_regions, start=1):
            trig = html.escape(str(reg.get("trigger_reason") or "ocr region"))
            ctype = html.escape(str(reg.get("content_type") or "text"))
            reg_text = html.escape(str(reg.get("text") or "(kosong/belum dieksekusi)"))
            reg_parts.append(
                f"<div class='ocr-reg-item' style='margin-bottom:12px;padding:8px;border:1px solid var(--line);border-radius:4px;background:var(--surface)'>"
                f"<div style='font-size:11px;color:var(--muted);margin-bottom:4px;'>"
                f"<b>Region #{idx}</b> · Pemicu: <code>{trig}</code> · Tipe: <code>{ctype}</code> · BBox: <code>{reg.get('bbox')}</code>"
                f"</div>"
                f"<div class='extract' style='white-space:pre-wrap;font-family:var(--font-mono, monospace);font-size:12px;background:#fff;padding:6px;border:1px solid var(--line);border-radius:2px;'>"
                f"{reg_text}</div>"
                f"</div>"
            )
        ocr_reg_body = (
            "<div class='notice' style='border-left:3px solid #e11d48;margin-bottom:10px;'>"
            "Region OCR selektif dari gambar/callout merah/dashboard UI (Subtask 295). Belum diverifikasi manusia.</div>"
            + "".join(reg_parts)
        )
        tabs.append(("ocr_regions", f"Teks Gambar ({len(ocr_regions)})", ocr_reg_body))

    tab_buttons = "".join(
        f"<button class='tab' id='tab-{page}-{key}' role='tab' data-tab='{key}' "
        f"aria-controls='pane-{page}-{key}' aria-selected='{str(index == 0).lower()}' "
        f"tabindex='{0 if index == 0 else -1}'>{html.escape(label)}</button>"
        for index, (key, label, _) in enumerate(tabs)
    )
    panes = "".join(
        f"<section class='tabpane' id='pane-{page}-{key}' data-pane='{key}' role='tabpanel' "
        f"aria-labelledby='tab-{page}-{key}' tabindex='0' {'hidden' if index else ''}>"
        f"{content}</section>" for index, (key, _, content) in enumerate(tabs)
    )

    overlay = render_overlay(geometry, bukti, ocr_regions=ocr_regions) if geometry else ""
    overlay_button = ("<button data-overlay-toggle='1' aria-pressed='true' "
                      "title='Tampilkan/sembunyikan kotak spasial'>Kotak</button>") if overlay else ""
    if overlay:
        legend = render_overlay_legend(geometry, bukti, ocr_regions=ocr_regions) + render_typography_note(geometry)
    elif geometry:
        legend = ("<p class='overlay-legend'>Geometri ada, tetapi tidak ada blok teks/gambar "
                  "yang bisa digambar pada halaman ini.</p>") + render_typography_note(geometry)
    else:
        legend = ""
    conflict_flag = "1" if (conflict.get("is_conflict") and not is_infographic_flow) else "0"

    if l6_id:
        if slide_id:
            page_title = f"Halaman {page} — {l6_id} · {slide_id}"
        elif l6_id == "SRC-009" and page == 11:
            page_title = f"Halaman {page} — {l6_id} · tanpa slide"
        else:
            page_title = f"Halaman {page} — {l6_id}"
    else:
        page_title = f"Halaman {page}"

    return (
        f"<article class='page' id='pg{page}' data-page='{page}' data-issues='{issues}' "
        f"data-order-conflict='{conflict_flag}'>"
        f"<div class='page-head'><h2>{html.escape(page_title)}</h2>{''.join(issue_badges)}{''.join(evidence_badges)}"
        f"<span class='badge neutral'>{html.escape(archetype)}</span>{weak_note}{token_note}"
        f"{conflict_note}{table_note}"
        f"<span class='spacer'></span><span class='badge neutral'>{words} kata · {chars} karakter</span></div>"
        f"<div class='toolbar'><div class='media-tools'>"
        f"<button data-zoom='-10' aria-label='Perkecil'>−</button>"
        f"<span class='zoom-label'>100%</span>"
        f"<button data-zoom='10' aria-label='Perbesar'>+</button>"
        f"<button data-zoom='0'>Pas</button>{overlay_button}"
        f"<a class='btn' href='{html.escape(slug)}/{html.escape(image)}' target='_blank' rel='noreferrer'>Buka gambar</a>"
        f"</div><span class='hint'>Klik tab untuk Teks / Bukti L4 / PageModel v2 / Tata letak / Tabel / Kartu L3 / Temuan / Beda token · "
        f"<kbd>←</kbd> <kbd>→</kbd> pindah halaman · <kbd>f</kbd> filter</span></div>"
        f"<div class='split'><div class='pane-media'>"
        f"<div class='page-canvas'>"
        f"<img src='{html.escape(slug)}/{html.escape(image)}' alt='{html.escape(page_title)}' loading='lazy' decoding='async'>"
        f"{overlay}</div>{legend}"
        f"</div><div class='pane-body'><div class='tabs' role='tablist' "
        f"aria-label='Tampilan halaman {page}'>{tab_buttons}</div>{panes}</div></div>"
        "</article>"
    )


def doc_nav(docs: list[dict], current: str) -> str:
    options = "".join(
        f"<option value='{html.escape(doc['slug'])}.html' {'selected' if doc['slug'] == current else ''}>"
        f"{html.escape(doc['slug'])}</option>" for doc in docs
    )
    return f"<select id='doc-select' aria-label='Pilih dokumen'>{options}</select>"


def select_source(meta: dict) -> Path | None:
    """Citra & geometri: berkas yang sama dengan sumber ekstraksi (lihat `spatial_source`)."""
    source = common.spatial_source(meta)
    return source if source.exists() else None


def source_page_count(source: Path, item: dict, texts: dict[int, str]) -> int:
    if source.suffix.lower() == ".pdf":
        try:
            import fitz

            with fitz.open(str(source)) as doc:
                return doc.page_count
        except Exception:  # noqa: BLE001 - fallback ke metadata
            pass
    return int(item.get("pages") or (max(texts) if texts else 0))


def collect_review(slug: str, meta: dict, fidelity: dict, ref_map: dict) -> dict | None:
    """Kumpulkan data review tanpa merender HTML/citra (murah, untuk indeks)."""
    source = select_source(meta)
    if source is None:
        return None
    texts = page_texts(slug)
    elements = elements_pages(slug)
    item = fidelity.get(slug, {})
    total = source_page_count(source, item, texts)
    weak: dict[int, object] = {}
    for entry in (item.get("coverage") or {}).get("weak_pages") or []:
        if isinstance(entry, dict) and "page" in entry:
            weak[int(entry["page"])] = entry.get("ratio")
    for page in item.get("weak_pages") or []:
        if isinstance(page, int):
            weak.setdefault(page, "?")

    items: list[dict] = []
    all_findings: list[dict] = []
    issue_pages: set[int] = set()
    page_levels: dict[int, str] = {}
    for page in range(1, total + 1):
        entry = sidecar_entry(slug, page)
        card_findings = [normalize_finding(finding, "kartu")
                         for finding in entry.get("findings") or []]
        findings = dedupe_findings(card_findings + ref_map.get((slug, page), []))
        if findings:
            issue_pages.add(page)
            severities = {str(finding.get("severity") or "warning") for finding in findings}
            page_levels[page] = ("error" if "error" in severities
                                 else "warning" if "warning" in severities else "info")
        all_findings.extend(findings)
        items.append({"page": page, "entry": entry, "findings": findings})

    counts = severity_counts(all_findings)
    ocr_pages = sidecar_page_numbers(common.OCR_DIR, slug)
    vision_pages = sidecar_page_numbers(common.VISION_DIR, slug)
    geometry, geometry_source = geometry_pages(slug)
    layout_pages_map = load_layout_pages(slug)
    conflict_pages = []
    for page, payload in geometry.items():
        if (payload.get("conflict") or {}).get("is_conflict"):
            lp = layout_pages_map.get(page) or {}
            is_infographic = lp.get("archetype") in (
                "HORIZONTAL_TIMELINE", "MATRIX_2X2", "CARD_GRID", "RELATION_CARDS"
            ) or lp.get("order_mode") in ("linear-horizontal", "row-major")
            if not is_infographic:
                conflict_pages.append(page)
    conflict_pages.sort()
    column_pages = sorted(page for page, payload in geometry.items() if payload.get("columns"))
    pointers_map = load_pointers(slug)
    return {
        "slug": slug,
        "file": meta["file"],
        "pages": total,
        "verdict": item.get("verdict", "-"),
        "counts": counts,
        "weak": len(weak),
        "weak_map": weak,
        "weak_pages": sorted(weak),
        "ocr": len(ocr_pages),
        "vision": len(vision_pages),
        "ocr_pages": sorted(ocr_pages),
        "vision_pages": sorted(vision_pages),
        "ratio": (item.get("coverage") or {}).get("ratio"),
        "issue_pages": sorted(issue_pages),
        "page_levels": page_levels,
        "source": source,
        "texts": texts,
        "elements": elements,
        "items": items,
        "geometry": geometry,
        "geometry_source": geometry_source,
        "conflict_pages": conflict_pages,
        "column_pages": column_pages,
        "pointers": pointers_map,
    }


def build_doc(slug: str, meta: dict, docs: list[dict], review: dict, reuse: bool,
              reproducible: bool = False, manifest_sha: str = "") -> dict:
    source = review["source"]
    image_kind = "pdf" if source.suffix.lower() == ".pdf" else "pptx"
    total, images = (render_pages_pdf(slug, source, reuse) if image_kind == "pdf"
                     else render_pages_pptx(slug, source, reuse))

    blocks = []
    baseline_pages = common.baseline_pages(common.source_path(meta))
    pointers_map = review.get("pointers") or load_pointers(slug)
    residuals_map = load_all_residuals()
    src_map, slide_map = load_l6_registry()
    layout_pages = load_layout_pages(slug)
    pagemodel_pages = load_pagemodel_pages(slug)
    ocr_regions_map = load_ocr_regions_pages(slug)
    l6_id = src_map.get(slug)

    for item in review["items"]:
        page = item["page"]
        page_text = review["texts"].get(page, "")
        baseline_text = baseline_pages[page - 1] if page - 1 < len(baseline_pages) else ""
        info = token_diff(baseline_text, page_text) if page_text.strip() else None
        slide_id = slide_map.get((l6_id, page)) if l6_id else None
        blocks.append(page_block(
            slug, page, images[page - 1], page_text, item["entry"], item["findings"],
            review["elements"].get(page, {}), review["weak_map"], info,
            review["geometry"].get(page),
            pointers=pointers_map.get(page, []),
            residuals=residuals_map.get((slug, page), []),
            layout_model=layout_pages.get(page),
            pagemodel_page=pagemodel_pages.get(page),
            l6_id=l6_id,
            slide_id=slide_id,
            ocr_regions=ocr_regions_map.get(page),
        ))

    counts = review["counts"]
    verdict = review["verdict"]
    conflicts = len(review.get("conflict_pages") or [])
    subtitle = (f"{total} halaman · {counts['error']} error · {counts['warning']} warning · "
                f"{counts['info']} info · {conflicts} urutan baca bermasalah")
    geometry_source = review.get("geometry_source") or {}
    if geometry_source.get("path"):
        geometry_note = (f"geometri dari <code>{html.escape(str(geometry_source['path']))}</code> · "
                         f"sha256 <code>{html.escape(str(geometry_source.get('sha256'))[:12])}</code>")
    else:
        geometry_note = ("tanpa artefak geometri · jalankan <code>scripts/build_geometry.py</code>")
    page_options = "".join(f"<option value='{i}'>{i}</option>" for i in range(1, total + 1))

    if reproducible:
        sha_short = manifest_sha[:12] if manifest_sha else "reproducible"
        footer_ts = f"reproducible ({sha_short})"
    else:
        footer_ts = time.strftime('%Y-%m-%dT%H:%M:%S')

    html_out = [
        "<!doctype html><html lang='id'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>Review — {html.escape(meta['file'])}</title>",
        "<link rel='stylesheet' href='_assets/style.css'></head><body>",
        "<a class='skip' href='#main'>Lompat ke konten</a>",
        "<div class='topbar'><div class='wrap'>",
        f"<div class='brand'><strong>{html.escape(slug)}</strong><span>{html.escape(subtitle)} · verdict {html.escape(str(verdict))}</span></div>",
        "<div class='controls'>",
        "<a class='btn' href='index.html'>← Indeks</a>",
        f"<label class='control'>Dokumen {doc_nav(docs, slug)}</label>",
        f"<label class='control'>Halaman <select id='page-jump' aria-label='Pilih halaman'>{page_options}</select></label>",
        "<button id='prev-page' aria-label='Halaman sebelumnya'>←</button>",
        "<button id='next-page' aria-label='Halaman berikutnya'>→</button>",
        "<label class='control'><input type='checkbox' id='only-issues'> Hanya bertemuan</label>",
        "<span class='badge neutral' aria-live='polite'><span id='visible-count'>" + str(total) + "</span> tampil</span>",
        "</div></div></div>",
        "<main class='wrap' id='main'>",
        "<div class='filterstrip'><span>Filter temuan:</span>"
        "<label class='control'>Severity <select id='finding-severity' aria-label='Filter severity temuan'>"
        "<option value=''>semua</option><option value='error'>error</option>"
        "<option value='warning'>warning</option><option value='info'>info</option></select></label>"
        "<label class='control'>Asal <select id='finding-origin' aria-label='Filter asal temuan'>"
        "<option value=''>semua</option><option value='halaman'>halaman</option>"
        "<option value='kartu'>kartu</option></select></label>"
        "<span>Filter hanya memengaruhi daftar temuan; badge dan hitungan tidak berubah.</span></div>",
        "<p class='lede'>Bandingkan citra sumber (kiri) dengan teks ekstraksi, kartu L3, dan temuan (kanan). "
        "Temuan halaman berasal dari verifikasi rujukan dan gerbang kartu; temuan kartu ditandai asal “kartu”. "
        "Kotak spasial hanya penanda baca — tidak bisa digeser, diubah, atau dipakai mengoreksi data.</p>",
        "".join(blocks),
        "<footer>Dibangkitkan oleh <code>scripts/build_page_diff_html.py</code> · "
        f"{footer_ts} · data tidak diubah · {geometry_note}</footer>",
        "</main><script src='_assets/app.js'></script></body></html>",
    ]
    (DIFF_DIR / f"{slug}.html").write_text("\n".join(html_out), encoding="utf-8")
    return review


def page_chips(doc: dict, limit: int = 12) -> str:
    """Tautan langsung ke halaman yang perlu dilihat (temuan, cakupan, OCR, urutan)."""
    issue = set(doc.get("issue_pages") or [])
    levels = doc.get("page_levels") or {}
    weak = set(doc.get("weak_pages") or [])
    ocr = set(doc.get("ocr_pages") or [])
    vision = set(doc.get("vision_pages") or [])
    conflict = set(doc.get("conflict_pages") or [])
    pages = sorted(issue | weak | ocr | vision | conflict)
    if not pages:
        return "<span class='empty'>—</span>"
    chips = []
    for page in pages[:limit]:
        reasons = []
        if page in issue:
            reasons.append("temuan")
        if page in conflict:
            reasons.append("urutan baca")
        if page in weak:
            reasons.append("cakupan lemah")
        if page in ocr:
            reasons.append("OCR")
        if page in vision:
            reasons.append("vision")
        if page in issue:
            level = {"error": "error", "warning": "warn", "info": "info"}.get(levels.get(page), "warn")
        elif page in conflict or page in weak:
            level = "warn"
        else:
            level = "info"
        chips.append(
            f"<a class='chip {level}' href='{html.escape(doc['slug'])}.html#pg{page}' "
            f"title='hlm {page}: {html.escape(', '.join(reasons))}'>{page}</a>"
        )
    if len(pages) > limit:
        chips.append(f"<span class='chip more'>+{len(pages) - limit}</span>")
    return "".join(chips)


def build_index(docs: list[dict], reproducible: bool = False, manifest_sha: str = "") -> None:
    total_pages = sum(doc["pages"] for doc in docs)
    total_errors = sum(doc["counts"]["error"] for doc in docs)
    total_warnings = sum(doc["counts"]["warning"] for doc in docs)
    total_infos = sum(doc["counts"]["info"] for doc in docs)
    total_conflicts = sum(len(doc.get("conflict_pages") or []) for doc in docs)
    rows = []
    for doc in docs:
        counts = doc["counts"]
        verdict = str(doc["verdict"])
        verdict_level = "ok" if verdict == "PASS" else ("warn" if verdict == "WARN" else "error")
        issue_total = counts["error"] + counts["warning"] + counts["info"]
        title = re.sub(r"\.(pdf|pptx|docx|xlsx)$", "", str(doc["file"]), flags=re.IGNORECASE)
        ratio = doc["ratio"] if doc["ratio"] is not None else 9.999
        conflict = len(doc.get("conflict_pages") or [])
        column_pages = len(doc.get("column_pages") or [])
        rows.append(
            f"<tr data-issues='{issue_total}' data-verdict='{html.escape(verdict)}' "
            f"data-weak='{doc['weak']}' data-warnings='{counts['error'] + counts['warning']}' "
            f"data-pages='{doc['pages']}' data-ratio='{ratio}' data-conflict='{conflict}' "
            f"data-search='{html.escape((doc['slug'] + ' ' + doc['file']).lower())}'>"
            f"<td><span class='docname'><a href='{html.escape(doc['slug'])}.html' "
            f"title='{html.escape(doc['file'])}'>{html.escape(title)}</a></span>"
            f"<span class='docfile' title='{html.escape(doc['file'])}'>{html.escape(doc['slug'])}</span></td>"
            f"<td class='num'>{doc['pages']}</td>"
            f"<td>{badge(verdict_level, verdict)}</td>"
            f"<td class='num'>{counts['error']} / {counts['warning']} / {counts['info']}</td>"
            f"<td class='num'>{doc['ratio'] if doc['ratio'] is not None else '—'}</td>"
            f"<td class='num' title='konflik urutan / halaman multi-kolom'>"
            f"{badge('warn', str(conflict)) if conflict else '—'}"
            f"{f' / {column_pages}' if column_pages else ''}</td>"
            f"<td class='num'>{doc['weak']}</td>"
            f"<td class='num'>{doc['ocr']} / {doc['vision']}</td>"
            f"<td class='chips'>{page_chips(doc)}</td>"
            "</tr>"
        )

    if reproducible:
        sha_short = manifest_sha[:12] if manifest_sha else "reproducible"
        footer_ts = f"reproducible ({sha_short})"
    else:
        footer_ts = time.strftime('%Y-%m-%dT%H:%M:%S')

    content = [
        "<!doctype html><html lang='id'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        "<title>Review hasil pemrosesan — Paparan UU 23/2014</title>",
        "<link rel='stylesheet' href='_assets/style.css'></head><body>",
        "<a class='skip' href='#main'>Lompat ke konten</a>",
        "<div class='topbar'><div class='wrap'>",
        "<div class='brand'><strong>Review hasil pemrosesan</strong>"
        "<span>Paparan UU 23/2014 · 17 dokumen · sumber ↔ ekstraksi ↔ kartu ↔ temuan</span></div>",
        "<div class='controls'>",
        "<input type='search' id='search' placeholder='Cari dokumen…' aria-label='Cari dokumen'>",
        "<select id='verdict-filter' aria-label='Filter verdict'><option value=''>Semua verdict</option>"
        "<option>PASS</option><option>WARN</option><option>FAIL</option></select>",
        "<select id='sort-order' aria-label='Urutkan dokumen'>"
        "<option value=''>Urut: default</option>"
        "<option value='warnings'>Warning terbanyak</option>"
        "<option value='conflict'>Urutan konflik terbanyak</option>"
        "<option value='pages'>Halaman terbanyak</option>"
        "<option value='ratio'>Cakupan terendah</option></select>",
        "<label class='control'><input type='checkbox' id='only-issues'> Hanya bertemuan</label>",
        "<label class='control'><input type='checkbox' id='only-weak'> Cakupan lemah</label>",
        "</div></div></div>",
        "<main class='wrap' id='main'>",
        "<h1 style='font-size:30px;margin:26px 0 0'>Bahan review visual</h1>",
        "<p class='lede'>Setiap dokumen dibuka menjadi halaman per halaman: citra sumber di kiri, "
        "teks ekstraksi, kartu L3, dan temuan di kanan. Gunakan filter untuk menyorot dokumen "
        "yang perlu perhatian.</p>",
        "<div class='stats'>",
        f"<div class='stat'><b>{len(docs)}</b><span>Dokumen</span></div>",
        f"<div class='stat'><b>{total_pages}</b><span>Halaman</span></div>",
        f"<div class='stat'><b>{total_errors}</b><span>Error</span></div>",
        f"<div class='stat'><b>{total_warnings}</b><span>Warning</span></div>",
        f"<div class='stat'><b>{total_infos}</b><span>Info</span></div>",
        f"<div class='stat'><b>{total_conflicts}</b><span>Urutan bermasalah</span></div>",
        "</div>",
        "<div class='legend'><span><b>Error</b> temuan yang harus diperbaiki</span>"
        "<span><b>Warning</b> perlu ditinjau atau disengaja</span>"
        "<span><b>Info</b> catatan/parafrase</span>"
        "<span><b>Cakupan</b> rasio token sumber vs ekstraksi</span>"
        "<span><b>Urutan</b> halaman yang blok teksnya berselang-seling antar kolom</span></div>",
        "<div class='tablewrap'><table><thead><tr>"
        "<th>Dokumen</th><th>Halaman</th><th>Verdict</th><th>E / W / I</th>"
        "<th>Cakupan</th><th>Urutan</th><th>Halaman lemah</th><th>OCR / Vision</th><th>Perlu dilihat</th>"
        "</tr></thead><tbody id='doc-rows'>" + "".join(rows) + "</tbody></table></div>",
        "<p class='scrollhint'>Geser tabel ke samping untuk melihat semua kolom →</p>",
        "<p class='empty' id='no-match' hidden>Tidak ada dokumen yang cocok dengan filter.</p>",
        "<footer>Dibangkitkan oleh <code>scripts/build_page_diff_html.py</code> · "
        f"{footer_ts} · artefak lokal, bukan untuk publikasi.</footer>",
        "</main><script src='_assets/app.js'></script>"
        "<script>"
        "const search=document.getElementById('search'),verdict=document.getElementById('verdict-filter'),"
        "issues=document.getElementById('only-issues'),weak=document.getElementById('only-weak'),"
        "sort=document.getElementById('sort-order'),tbody=document.getElementById('doc-rows'),"
        "rows=Array.from(tbody.querySelectorAll('tr')),nomatch=document.getElementById('no-match');"
        "function filter(){const q=search.value.toLowerCase(),v=verdict.value;let n=0;"
        "rows.forEach(r=>{const show=(!q||r.dataset.search.includes(q))&&(!v||r.dataset.verdict===v)"
        "&&(!issues.checked||Number(r.dataset.issues)>0)&&(!weak.checked||Number(r.dataset.weak)>0);"
        "r.hidden=!show;if(show)n++;});nomatch.hidden=n>0;}"
        "function sortRows(){const v=sort.value;if(!v)return;"
        "const sorted=[...rows].sort((a,b)=>{"
        "if(v==='warnings')return Number(b.dataset.warnings)-Number(a.dataset.warnings);"
        "if(v==='conflict')return Number(b.dataset.conflict)-Number(a.dataset.conflict);"
        "if(v==='pages')return Number(b.dataset.pages)-Number(a.dataset.pages);"
        "return Number(a.dataset.ratio)-Number(b.dataset.ratio);});"
        "sorted.forEach(r=>tbody.appendChild(r));}"
        "[search,verdict,issues,weak].forEach(el=>el.addEventListener('input',filter));"
        "sort.addEventListener('change',sortRows);"
        "</script></body></html>",
    ]
    (DIFF_DIR / "index.html").write_text("\n".join(content), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Review visual per halaman (sumber ↔ ekstraksi ↔ L3)")
    parser.add_argument("--only", default=None,
                        help="Bangun HTML hanya untuk dokumen yang cocok; indeks tetap lengkap")
    parser.add_argument("--force", action="store_true",
                        help="Render ulang semua citra (mengalahkan --reuse-images)")
    parser.add_argument("--reuse-images", action="store_true", help="Pakai PNG yang sudah ada")
    parser.add_argument("--reproducible", action="store_true",
                        help="Gunakan timestamp statis berbasis manifest hash untuk output deterministik")
    args = parser.parse_args()
    reuse = args.reuse_images and not args.force
    manifest_sha = hashlib.sha256(common.MANIFEST.read_bytes()).hexdigest() if common.MANIFEST.exists() else ""

    fidelity = (
        {item["slug"]: item for item in common.read_json(common.REPORT_DIR / "fidelity.json")["documents"]}
        if (common.REPORT_DIR / "fidelity.json").exists() else {}
    )
    ref_map = reference_findings()
    metas: dict[str, dict] = {}
    reviews: dict[str, dict] = {}
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        slug = meta["slug"]
        metas[slug] = meta
        review = collect_review(slug, meta, fidelity, ref_map)
        if review:
            reviews[slug] = review

    docs = [{"slug": slug, "file": reviews[slug]["file"]} for slug in sorted(reviews)]
    built: list[dict] = []
    for doc in docs:
        if args.only and args.only.lower() not in doc["slug"]:
            continue
        built.append(build_doc(doc["slug"], metas[doc["slug"]], docs, reviews[doc["slug"]], reuse,
                               reproducible=args.reproducible, manifest_sha=manifest_sha))

    if RENDER_DIR.exists():
        shutil.rmtree(RENDER_DIR, ignore_errors=True)
    if not built:
        print("⚠️  tidak ada dokumen yang cocok dengan --only")
        return 1

    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    (ASSET_DIR / "style.css").write_text(CSS, encoding="utf-8")
    (ASSET_DIR / "app.js").write_text(JS, encoding="utf-8")
    build_index([reviews[doc["slug"]] for doc in docs], reproducible=args.reproducible, manifest_sha=manifest_sha)

    print(f"✅ {len(built)} dokumen dibangun, indeks {len(docs)} dokumen -> {DIFF_DIR}")
    print("   Buka: storage/diff/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

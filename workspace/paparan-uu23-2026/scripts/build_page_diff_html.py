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
import html
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import common
from build_reader_html import render_markdownish

DIFF_DIR = common.PROJECT / "storage" / "diff"
ASSET_DIR = DIFF_DIR / "_assets"
RENDER_DIR = DIFF_DIR / "_render"
DPI = 110
REFERENCE_REPORT = common.REPORT_DIR / "reference-validation.json"
ELEMENTS_DIR = common.PROJECT / "storage" / "elements"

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
.pane-media img{display:block;width:100%;height:auto;border:1px solid var(--line);border-radius:var(--radius-sm);
  background:#fff}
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
    const img=$('img',page);
    const label=$('.zoom-label',page);
    let zoom=100;
    function setZoom(value){
      zoom=Math.max(50,Math.min(300,value));
      if(img) img.style.width=zoom+'%';
      if(label) label.textContent=zoom+'%';
    }
    $$('[data-zoom]',page).forEach(btn=>btn.addEventListener('click',()=>{
      const step=Number(btn.dataset.zoom);
      setZoom(step===0?100:zoom+step);
    }));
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


def render_pages_pdf(slug: str, source: Path, reuse: bool) -> tuple[int, list[str]]:
    import fitz

    img_dir = DIFF_DIR / slug
    img_dir.mkdir(parents=True, exist_ok=True)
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
    with fitz.open(str(pdf)) as doc:
        total = doc.page_count
        for i, page in enumerate(doc, start=1):
            name = f"p{i:03d}.png"
            target = img_dir / name
            if not (reuse and target.exists()):
                pix = page.get_pixmap(matrix=fitz.Matrix(DPI / 72, DPI / 72))
                pix.save(str(target))
            images.append(name)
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
    """Kelompokkan blok teks PDF menjadi kolom berdasarkan tumpang-tindih x."""
    if not blocks or page_width <= 0:
        return None
    full = [block for block in blocks if block["x1"] - block["x0"] >= 0.7 * page_width]
    narrow = [block for block in blocks if block["x1"] - block["x0"] < 0.7 * page_width]
    if len(narrow) < 2:
        return None

    parent = list(range(len(narrow)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    for i in range(len(narrow)):
        for j in range(i + 1, len(narrow)):
            a, b = narrow[i], narrow[j]
            overlap = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
            smallest = min(a["x1"] - a["x0"], b["x1"] - b["x0"])
            if smallest > 0 and overlap > 0.3 * smallest:
                union(i, j)

    groups: dict[int, list[dict]] = {}
    for index, block in enumerate(narrow):
        groups.setdefault(find(index), []).append(block)

    columns = []
    for group in groups.values():
        x0 = min(block["x0"] for block in group)
        x1 = max(block["x1"] for block in group)
        if x1 - x0 < 0.15 * page_width:
            continue
        if len(group) < 2 and sum(len(block["text"]) for block in group) < 60:
            continue
        ordered = sorted(group, key=lambda block: (round(block["y0"]), block["x0"]))
        columns.append({"x0": x0, "blocks": [block["text"] for block in ordered]})
    if len(columns) < 2:
        return None
    columns.sort(key=lambda column: column["x0"])

    narrow_top = min(block["y0"] for block in narrow)
    narrow_bottom = max(block["y1"] for block in narrow)
    top: list[str] = []
    middle: list[str] = []
    bottom: list[str] = []
    for block in sorted(full, key=lambda item: item["y0"]):
        if block["y1"] <= narrow_top + 2:
            top.append(block["text"])
        elif block["y0"] >= narrow_bottom - 2:
            bottom.append(block["text"])
        else:
            middle.append(block["text"])
    top.extend(middle)
    return {"columns": columns, "full_top": top, "full_bottom": bottom}


def extract_layout(pdf: Path, total: int) -> dict[int, dict]:
    """Ekstrak rekonstruksi kolom per halaman dari PDF (indikatif)."""
    try:
        import fitz

        doc = fitz.open(str(pdf))
    except Exception:  # noqa: BLE001 - PDF tak terbaca / fitz absen
        return {}
    layouts: dict[int, dict] = {}
    with doc:
        for index in range(min(total, doc.page_count)):
            page = doc[index]
            blocks = []
            for raw in page.get_text("blocks"):
                if len(raw) >= 7 and raw[6] != 0:
                    continue
                text = clean_display_text(str(raw[4])).strip()
                if not text:
                    continue
                blocks.append({
                    "x0": float(raw[0]), "y0": float(raw[1]),
                    "x1": float(raw[2]), "y1": float(raw[3]), "text": text,
                })
            layout = cluster_layout(blocks, float(page.rect.width))
            if layout:
                layouts[index + 1] = layout
    return layouts


def render_layout(layout: dict) -> str:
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


def page_block(slug: str, page: int, image: str, text: str, card_entry: dict,
               findings: list[dict], l2: dict, weak: dict[int, float],
               token_info: dict | None = None, layout: dict | None = None) -> str:
    counts = severity_counts(findings)
    issues = sum(counts.values())
    text = clean_display_text(text)
    issue_badges = []
    if counts["error"]:
        issue_badges.append(badge("error", f"{counts['error']} error"))
    if counts["warning"]:
        issue_badges.append(badge("warn", f"{counts['warning']} warning"))
    if counts["info"]:
        issue_badges.append(badge("info", f"{counts['info']} info"))
    if not issue_badges:
        issue_badges.append(badge("ok", "bersih"))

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
        token_note = badge(level, f"token {coverage}%")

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

    tabs = [("text", "Teks ekstraksi", body)]
    if layout:
        tabs.append(("layout", f"Tata letak ({len(layout.get('columns') or [])} kolom)",
                     render_layout(layout)))
    tabs.append(("card", "Kartu L3", render_card(card_entry)))
    tabs.append(("findings", f"Temuan ({issues})", render_findings(findings)))
    if token_info:
        tabs.append(("tokens", f"Beda token ({token_info.get('coverage', 0)}%)",
                     render_token_diff(token_info)))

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

    return (
        f"<article class='page' id='pg{page}' data-page='{page}' data-issues='{issues}'>"
        f"<div class='page-head'><h2>Halaman {page}</h2>{''.join(issue_badges)}"
        f"<span class='badge neutral'>{html.escape(archetype)}</span>{weak_note}{token_note}"
        f"<span class='spacer'></span><span class='badge neutral'>{words} kata · {chars} karakter</span></div>"
        f"<div class='toolbar'><div class='media-tools'>"
        f"<button data-zoom='-10' aria-label='Perkecil'>−</button>"
        f"<span class='zoom-label'>100%</span>"
        f"<button data-zoom='10' aria-label='Perbesar'>+</button>"
        f"<button data-zoom='0'>Pas</button>"
        f"<a class='btn' href='{html.escape(slug)}/{html.escape(image)}' target='_blank' rel='noreferrer'>Buka gambar</a>"
        f"</div><span class='hint'>Klik tab untuk Teks / Tata letak / Kartu L3 / Temuan / Beda token · <kbd>←</kbd> <kbd>→</kbd> pindah halaman · <kbd>f</kbd> filter</span></div>"
        f"<div class='split'><div class='pane-media'>"
        f"<img src='{html.escape(slug)}/{html.escape(image)}' alt='Halaman {page}' loading='lazy' decoding='async'>"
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
    """Citra: PDF pasangan PPTX > PDF turunan > sumber asli."""
    source = common.source_path(meta)
    converted = Path(meta["converted"]["pdf"]) if meta.get("converted") else None
    paired = common.paired_pdf(meta) if source.suffix.lower() == ".pptx" else None
    if paired:
        return paired
    if converted and converted.exists():
        return converted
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
    }


def build_doc(slug: str, meta: dict, docs: list[dict], review: dict, reuse: bool) -> dict:
    source = review["source"]
    image_kind = "pdf" if source.suffix.lower() == ".pdf" else "pptx"
    total, images = (render_pages_pdf(slug, source, reuse) if image_kind == "pdf"
                     else render_pages_pptx(slug, source, reuse))

    blocks = []
    baseline_pages = common.baseline_pages(common.source_path(meta))
    layouts = extract_layout(source, total) if image_kind == "pdf" else {}
    for item in review["items"]:
        page = item["page"]
        page_text = review["texts"].get(page, "")
        baseline_text = baseline_pages[page - 1] if page - 1 < len(baseline_pages) else ""
        info = token_diff(baseline_text, page_text) if page_text.strip() else None
        blocks.append(page_block(
            slug, page, images[page - 1], page_text, item["entry"], item["findings"],
            review["elements"].get(page, {}), review["weak_map"], info, layouts.get(page),
        ))

    counts = review["counts"]
    verdict = review["verdict"]
    subtitle = f"{total} halaman · {counts['error']} error · {counts['warning']} warning · {counts['info']} info"
    page_options = "".join(f"<option value='{i}'>{i}</option>" for i in range(1, total + 1))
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
        "Temuan halaman berasal dari verifikasi rujukan dan gerbang kartu; temuan kartu ditandai asal “kartu”.</p>",
        "".join(blocks),
        "<footer>Dibangkitkan oleh <code>scripts/build_page_diff_html.py</code> · "
        f"{time.strftime('%Y-%m-%dT%H:%M:%S')} · data tidak diubah.</footer>",
        "</main><script src='_assets/app.js'></script></body></html>",
    ]
    (DIFF_DIR / f"{slug}.html").write_text("\n".join(html_out), encoding="utf-8")
    return review


def page_chips(doc: dict, limit: int = 12) -> str:
    """Tautan langsung ke halaman yang perlu dilihat (temuan, cakupan, OCR)."""
    issue = set(doc.get("issue_pages") or [])
    levels = doc.get("page_levels") or {}
    weak = set(doc.get("weak_pages") or [])
    ocr = set(doc.get("ocr_pages") or [])
    vision = set(doc.get("vision_pages") or [])
    pages = sorted(issue | weak | ocr | vision)
    if not pages:
        return "<span class='empty'>—</span>"
    chips = []
    for page in pages[:limit]:
        reasons = []
        if page in issue:
            reasons.append("temuan")
        if page in weak:
            reasons.append("cakupan lemah")
        if page in ocr:
            reasons.append("OCR")
        if page in vision:
            reasons.append("vision")
        if page in issue:
            level = {"error": "error", "warning": "warn", "info": "info"}.get(levels.get(page), "warn")
        elif page in weak:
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


def build_index(docs: list[dict]) -> None:
    total_pages = sum(doc["pages"] for doc in docs)
    total_errors = sum(doc["counts"]["error"] for doc in docs)
    total_warnings = sum(doc["counts"]["warning"] for doc in docs)
    total_infos = sum(doc["counts"]["info"] for doc in docs)
    rows = []
    for doc in docs:
        counts = doc["counts"]
        verdict = str(doc["verdict"])
        verdict_level = "ok" if verdict == "PASS" else ("warn" if verdict == "WARN" else "error")
        issue_total = counts["error"] + counts["warning"] + counts["info"]
        title = re.sub(r"\.(pdf|pptx|docx|xlsx)$", "", str(doc["file"]), flags=re.IGNORECASE)
        ratio = doc["ratio"] if doc["ratio"] is not None else 9.999
        rows.append(
            f"<tr data-issues='{issue_total}' data-verdict='{html.escape(verdict)}' "
            f"data-weak='{doc['weak']}' data-warnings='{counts['error'] + counts['warning']}' "
            f"data-pages='{doc['pages']}' data-ratio='{ratio}' "
            f"data-search='{html.escape((doc['slug'] + ' ' + doc['file']).lower())}'>"
            f"<td><span class='docname'><a href='{html.escape(doc['slug'])}.html' "
            f"title='{html.escape(doc['file'])}'>{html.escape(title)}</a></span>"
            f"<span class='docfile' title='{html.escape(doc['file'])}'>{html.escape(doc['slug'])}</span></td>"
            f"<td class='num'>{doc['pages']}</td>"
            f"<td>{badge(verdict_level, verdict)}</td>"
            f"<td class='num'>{counts['error']} / {counts['warning']} / {counts['info']}</td>"
            f"<td class='num'>{doc['ratio'] if doc['ratio'] is not None else '—'}</td>"
            f"<td class='num'>{doc['weak']}</td>"
            f"<td class='num'>{doc['ocr']} / {doc['vision']}</td>"
            f"<td class='chips'>{page_chips(doc)}</td>"
            "</tr>"
        )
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
        "</div>",
        "<div class='legend'><span><b>Error</b> temuan yang harus diperbaiki</span>"
        "<span><b>Warning</b> perlu ditinjau atau disengaja</span>"
        "<span><b>Info</b> catatan/parafrase</span>"
        "<span><b>Cakupan</b> rasio token sumber vs ekstraksi</span></div>",
        "<div class='tablewrap'><table><thead><tr>"
        "<th>Dokumen</th><th>Halaman</th><th>Verdict</th><th>E / W / I</th>"
        "<th>Cakupan</th><th>Halaman lemah</th><th>OCR / Vision</th><th>Perlu dilihat</th>"
        "</tr></thead><tbody id='doc-rows'>" + "".join(rows) + "</tbody></table></div>",
        "<p class='scrollhint'>Geser tabel ke samping untuk melihat semua kolom →</p>",
        "<p class='empty' id='no-match' hidden>Tidak ada dokumen yang cocok dengan filter.</p>",
        "<footer>Dibangkitkan oleh <code>scripts/build_page_diff_html.py</code> · "
        f"{time.strftime('%Y-%m-%dT%H:%M:%S')} · artefak lokal, bukan untuk publikasi.</footer>",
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
    args = parser.parse_args()
    reuse = args.reuse_images and not args.force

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
        built.append(build_doc(doc["slug"], metas[doc["slug"]], docs, reviews[doc["slug"]], reuse))

    if RENDER_DIR.exists():
        shutil.rmtree(RENDER_DIR, ignore_errors=True)
    if not built:
        print("⚠️  tidak ada dokumen yang cocok dengan --only")
        return 1

    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    (ASSET_DIR / "style.css").write_text(CSS, encoding="utf-8")
    (ASSET_DIR / "app.js").write_text(JS, encoding="utf-8")
    build_index([reviews[doc["slug"]] for doc in docs])

    print(f"✅ {len(built)} dokumen dibangun, indeks {len(docs)} dokumen -> {DIFF_DIR}")
    print("   Buka: storage/diff/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

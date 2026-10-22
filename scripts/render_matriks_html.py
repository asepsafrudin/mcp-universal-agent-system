#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Renderer HTML ber-navigasi untuk Matriks Komparasi Perubahan UU 23/2014.

Mengubah `matriks-komparasi-perubahan-uu23-redline.md` menjadi satu berkas HTML
mandiri (self-contained) dengan:
- Sidebar daftar isi (TOC) + scroll-spy (menyorot bagian aktif),
- Kotak pencarian yang memfilter baris tabel secara langsung,
- Tabel responsif (header lengket + gulir horizontal), ramah cetak.

Pemakaian:
    /home/aseps/MCP/.venv/bin/python scripts/render_matriks_html.py
"""

import datetime
import os
import re

import markdown

SRC_MD = "/home/aseps/MCP/workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md"
OUT_HTML = "/home/aseps/MCP/storage/reports/matriks-komparasi-perubahan-uu23-redline.html"

TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Matriks Komparasi Perubahan UU 23/2014</title>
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
  nav#toc{position:sticky;top:49px;width:330px;min-width:330px;height:calc(100vh - 49px);overflow:auto;
       background:var(--panel);border-right:1px solid var(--line);padding:12px 10px 40px}
  nav#toc .grp{margin:6px 0}
  nav#toc a{display:block;text-decoration:none;color:var(--muted);font-size:12.5px;padding:4px 8px;border-radius:6px;
       border-left:2px solid transparent}
  nav#toc a:hover{background:var(--hover);color:var(--ink)}
  nav#toc a.lvl2{font-weight:700;color:var(--ink);margin-top:6px}
  nav#toc a.lvl3{padding-left:20px}
  nav#toc a.lvl4{padding-left:32px;font-size:12px}
  nav#toc a.active{background:var(--brand-soft);color:var(--brand);border-left-color:var(--brand)}
  main#doc{flex:1;min-width:0;padding:22px 26px 120px;max-width:1500px}
  main#doc h2{font-size:19px;color:var(--brand);border-bottom:2px solid var(--brand-soft);padding-bottom:6px;margin-top:36px}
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
  <h1>Matriks Komparasi Perubahan UU No. 23 Tahun 2014</h1>
  <span class="meta">__META__</span>
  <span class="grow"></span>
  <label class="search">
    <input id="q" type="search" placeholder="Cari pasal / sub-urusan / instansi / kata kunci…">
    <span class="count" id="count"></span>
  </label>
</header>
<div class="layout">
  <nav id="toc">__TOC__</nav>
  <main id="doc">__BODY____FOOTER__</main>
</div>
<button id="totop" title="Ke atas">↑</button>
<script>
(function(){
  var q=document.getElementById('q'), count=document.getElementById('count');
  var rows=[].slice.call(document.querySelectorAll('table tbody tr'));
  var tables=[].slice.call(document.querySelectorAll('table'));
  function filter(){
    var s=(q.value||'').trim().toLowerCase(); var shown=0;
    rows.forEach(function(tr){
      var hit = !s || tr.innerText.toLowerCase().indexOf(s)>-1;
      tr.classList.toggle('hidden', !hit); if(hit) shown++;
    });
    tables.forEach(function(t){
      var vis=t.querySelectorAll('tbody tr:not(.hidden)').length;
      var wrap=t.closest('.tablewrap');
      if(wrap) wrap.classList.toggle('hidden', s && vis===0);
    });
    document.querySelectorAll('nav#toc a').forEach(function(a){
      a.classList.toggle('hidden', !!s && a.textContent.toLowerCase().indexOf(s)<0);
    });
    count.textContent = s ? (shown+' baris cocok') : '';
  }
  q.addEventListener('input', filter);
  document.addEventListener('keydown', function(e){ if(e.key==='/'&&document.activeElement!==q){e.preventDefault();q.focus();} });

  var links=[].slice.call(document.querySelectorAll('nav#toc a'));
  var map={}; links.forEach(function(a){ var id=a.getAttribute('href').slice(1); if(id) map[id]=a; });
  var heads=[].slice.call(document.querySelectorAll('main#doc h2, main#doc h3, main#doc h4'));
  var io=new IntersectionObserver(function(es){
    es.forEach(function(en){ if(en.isIntersecting){ links.forEach(function(l){l.classList.remove('active')});
      var a=map[en.target.id]; if(a){ a.classList.add('active'); } } });
  },{rootMargin:'-50px 0px -70% 0px', threshold:0});
  heads.forEach(function(h){ if(h.id) io.observe(h); });

  var top=document.getElementById('totop');
  window.addEventListener('scroll', function(){ top.classList.toggle('show', window.scrollY>500); });
  top.addEventListener('click', function(){ window.scrollTo({top:0,behavior:'smooth'}); });

  function sorotTarget(){
    var id=decodeURIComponent((location.hash||'').slice(1)); if(!id) return;
    var el=document.getElementById(id); if(!el) return;
    var tr=el.closest('tr')||el;
    tr.classList.add('baris-target');
    setTimeout(function(){ tr.classList.remove('baris-target'); }, 2600);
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
    <li><b>Peta presentasi strict:</b> <code>workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl</code> — struktur I/II (redline normatif) + K1–K4 (kajian), rekonsiliasi 778 = 778; record dipindah, bukan dihapus.</li>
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
    """Bangun HTML sidebar dari token TOC Python-Markdown (level 2–4, rekursif)."""
    out = []

    def walk(nodes):
        for t in nodes:
            if t["level"] >= 2:
                lvl = "lvl2" if t["level"] <= 2 else f"lvl{t['level']}"
                out.append(f'<a class="{lvl}" href="#{t["id"]}">{t["name"]}</a>')
            walk(t.get("children", []))

    walk(toc_tokens)
    return "\n".join(out)


def postprocess(html):
    """Bungkus setiap <table> dalam .tablewrap agar bisa digulir horizontal."""
    return re.sub(r"(<table\b[^>]*>)", r'<div class="tablewrap">\1', html).replace("</table>", "</table></div>")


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
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"✅ HTML ditulis: {args.out} ({len(html)/1024:.0f} KB) | urusan={n_bagian2} | "
          f"baris tabel≈{n_rows} | redaksi PII={'nonaktif' if args.no_redact else 'aktif'}")


if __name__ == "__main__":
    main()

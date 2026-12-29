#!/usr/bin/env python3
"""Bangun paket ingest_ready (chunk manifest) untuk telaah sikerja baru — TIDAK menulis ke DB."""
import fitz, json, re, hashlib, shutil
from pathlib import Path

BASE = Path('/home/aseps/MCP')
OUT = BASE/'storage/reports/telaah-sikerja-baru-20261229/ingest_ready'
SUMBER = OUT/'sumber'
SUMBER.mkdir(parents=True, exist_ok=True)
TMP = BASE/'storage/tmp/telaah-sikerja-20261229'
SRC = Path('/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Desember/sikerja baru')

MAXLEN = 2000
NS_NORM = 'puu:regulasi:pencari'
NS_LAP = 'puu:legal:analyst'

def sha256(b): return hashlib.sha256(b).hexdigest()

# ---------- 1. Sumber bersih ----------
def pdf_pages_md(pdf_path):
    doc = fitz.open(pdf_path)
    parts = []
    for i, page in enumerate(doc, 1):
        parts.append(f'<!-- HAL {i} -->\n' + page.get_text('text').strip())
    return '\n\n'.join(parts), len(doc)

def write_frontmatter(path, fm, body):
    lines = ['---']
    for k,v in fm.items(): lines.append(f'{k}: "{v}"')
    lines.append('---\n')
    path.write_text('\n'.join(lines) + body, encoding='utf-8')

# Permendagri
body, npages = pdf_pages_md(TMP/'permendagri23.pdf')
write_frontmatter(SUMBER/'permendagri-23-2026.md', {
  'judul':'Peraturan Menteri Dalam Negeri Nomor 23 Tahun 2026 tentang Tata Cara Pemberian Tunjangan Kinerja Kementerian Dalam Negeri',
  'nomor':'23/2026','jenis':'Permendagri','ditetapkan':'2026-10-21','diundangkan':'2026-11-05','berita_negara':'BN 2026 No. 773',
  'status':'berlaku (berlaku pada tanggal diundangkan, Pasal 35); mencabut Permendagri 132/2018 (Pasal 34)',
  'sumber':'Permendagri No. 23 Tahun 2026.pdf','ekstraksi':'text layer asli (PyMuPDF), tanpa perubahan isi',
  'sha256_sumber':'3784a154b50f48f459772157f47b340793c38e7a04b268d05f0ea273c4a193f5'
}, body)

# Manual CAKRA
body, _ = pdf_pages_md(TMP/'manual_cakra.pdf')
write_frontmatter(SUMBER/'manual-book-cakra.md', {
  'judul':'Manual Book Penggunaan Aplikasi CAKRA','jenis':'Dokumen pendukung non-normatif','status':'pendukung (bukan norma)',
  'sumber':'Manual_Book_Aplikasi_CAKRA.pdf','ekstraksi':'text layer asli (PyMuPDF)',
  'sha256_sumber':'5b39da7903a1598c76ce5c271c0e77300f333850194d8765924843cbb07c052c'
}, body)

# R2 sosialisasi (PDF, 13 hlm = 13 slide)
body, _ = pdf_pages_md(TMP/'r2_sosialisasi.pdf')
write_frontmatter(SUMBER/'r2-sosialisasi-cakra-bangda.md', {
  'judul':'Bahan Sosialisasi Aplikasi CAKRA Lingkup Ditjen Bina Pembangunan Daerah','jenis':'Dokumen pendukung non-normatif',
  'tanggal':'2026-12-28','status':'pendukung; memuat snapshot CAKRA per 21 Des 2026 08.30 WIB (time-bound)',
  'sumber':'R2_bahan sosialisasi cakra bangda.pdf (13 hlm)','ekstraksi':'text layer asli (PyMuPDF)',
  'sha256_sumber':'d1e8342eee9e72926d1419b4f2fd5432650ee69aab5bef3a6e3e1573dc4371ba'
}, body)

# Coaching (redaksi PII & akun)
def redact_coaching(txt):
    txt = re.sub(r'CP:\s*[^\n]*', 'CP: [REDACTED — kontak person]', txt)
    # redaksi kolom username pada tabel hak akses
    out_lines = []
    for line in txt.split('\n'):
        if line.strip().startswith('|'):
            cells = line.split('|')
            if len(cells) >= 4 and re.fullmatch(r'\s*[a-z0-9_]+\s*', cells[2]) and re.fullmatch(r'\s*\d+\s*', cells[1]):
                cells[2] = ' [AKUN] '
                line = '|'.join(cells)
        out_lines.append(line)
    return '\n'.join(out_lines)

coach = redact_coaching((TMP/'coaching_text.txt').read_text(encoding='utf-8'))
write_frontmatter(SUMBER/'coaching-clinic-cakra-bangda.md', {
  'judul':'Bahan Coaching Clinic Aplikasi CAKRA — Launching CAKRA, Pemutakhiran Dokumen Manual Indikator Kinerja, Penginputan Capaian Kinerja TW I dan TW II',
  'jenis':'Dokumen pendukung non-normatif','tanggal':'2026-07-16 (inferensi dari nama berkas 160726)',
  'status':'pendukung; PII kontak & username akun diredaksi',
  'sumber':'160726 Bahan Coaching Clinic Aplikasi CAKRA_Bangda.pptx (20 slide)','ekstraksi':'python-pptx + redaksi PII',
  'sha256_sumber':'8b62dd8d1daf54bb605dc4e59b2b33412fa2b06c0f93c22498e07dff9ae6ef68'
}, coach)

# Laporan telaah (copy)
REP = BASE/'storage/reports/telaah-sikerja-baru-20261229'
report_map = {
 'Laporan_Telaah_CAKRA_SIKERJA.md': 'laporan-telaah-cakra-sikerja.md',
 'Matriks_Substantif_Permendagri23_SE_CAKRA.md': 'matriks-substantif.md',
 'Matriks_Implementatif_Kesiapan_CAKRA.md': 'matriks-implementatif.md',
 'Rencana_Tindak_Lanjut.md': 'rencana-tindak-lanjut.md',
}
for src, dst in report_map.items():
    shutil.copyfile(REP/src, SUMBER/dst)

# ---------- 2. Chunking ----------
chunks = []
def add_chunk(doc_id, doc_title, doc_class, namespace, section, loc, text, sha_src, tanggal, status_label='F', extra=None):
    text = text.strip()
    if not text: return
    # split max len on paragraph boundaries
    def _split_long(t):
        out, stack = [], [t]
        while stack:
            s_ = stack.pop(0)
            if len(s_) <= MAXLEN:
                out.append(s_); continue
            done = False
            for sep in ('\n\n', '\n', '. '):
                idx = s_.rfind(sep, 0, MAXLEN)
                if idx > MAXLEN // 2:
                    stack.insert(0, s_[idx+len(sep):].strip())
                    stack.insert(0, s_[:idx+len(sep)].strip())
                    done = True; break
            if not done:
                stack.insert(0, s_[MAXLEN:]); stack.insert(0, s_[:MAXLEN])
        return out
    pieces = []
    if len(text) <= MAXLEN:
        pieces = [text]
    else:
        buf = ''
        for para in text.split('\n\n'):
            if len(buf) + len(para) + 2 > MAXLEN and buf:
                pieces.extend(_split_long(buf.strip())); buf = para
            else:
                buf = (buf + '\n\n' + para).strip() if buf else para
        if buf: pieces.extend(_split_long(buf.strip()))
    for i, p in enumerate(pieces, 1):
        if not p: continue
        cid = f"tbs_20261229_{doc_id}_{len(chunks)+1:04d}"
        meta = {'chunk_id': cid, 'doc_id': doc_id, 'doc_title': doc_title, 'doc_class': doc_class,
                'namespace': namespace, 'section': section, 'loc': loc, 'part': i, 'parts': len(pieces),
                'tanggal': tanggal, 'status_label': status_label, 'sha256_source': sha_src,
                'text': p, 'char_len': len(p)}
        if extra: meta.update(extra)
        chunks.append(meta)

# Ringkasan helper: slice markdown by heading
def split_by_heading(txt, pattern, label_prefix):
    matches = list(re.finditer(pattern, txt, flags=re.M))
    out = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i+1].start() if i+1 < len(matches) else len(txt)
        out.append((m.group(0).strip() or f'{label_prefix}{i+1}', txt[start:end].strip()))
    return out

# --- Permendagri chunks per Pasal / bagian ---
pm_txt = (SUMBER/'permendagri-23-2026.md').read_text(encoding='utf-8')
body_pm = pm_txt.split('---\n', 2)[-1]
secs = []
matches = list(re.finditer(r'(?m)^\s*Pasal\s+([0-9]+)\s*$', body_pm))
if matches:
    secs.append(('Pembukaan (Menimbang, Mengingat, Memutuskan)', body_pm[:matches[0].start()]))
    for i, m in enumerate(matches):
        end = matches[i+1].start() if i+1 < len(matches) else len(body_pm)
        secs.append((f'Pasal {m.group(1)}', body_pm[m.start():end]))
else:
    secs.append(('Permendagri lengkap', body_pm))
new_secs = []
for sec_name, sec_txt in secs:
    idx_l = sec_txt.rfind(chr(10) + 'LAMPIRAN')
    if sec_name.startswith('Pasal 35') and idx_l > 0:
        new_secs.append((sec_name, sec_txt[:idx_l]))
        new_secs.append(('Lampiran', sec_txt[idx_l:]))
    else:
        new_secs.append((sec_name, sec_txt))
secs = new_secs
perm_head = {}
doc_pm = fitz.open(TMP/'permendagri23.pdf')
for pi, page in enumerate(doc_pm, 1):
    for ln in page.get_text().splitlines():
        m = re.match(r'^Pasal +([0-9]+)$', ln.strip())
        if m:
            perm_head.setdefault(int(m.group(1)), pi)
lampiran_page = None
for pi, page in enumerate(doc_pm, 1):
    if lampiran_page is None and any(ln.strip() == 'LAMPIRAN' for ln in page.get_text().splitlines()):
        lampiran_page = pi
for sec_name, sec_txt in secs:
    pages = [int(x) for x in re.findall(r'<!-- HAL ([0-9]+) -->', sec_txt)]
    if sec_name.startswith('Pasal ') and sec_name[6:].strip().isdigit():
        start_p = perm_head.get(int(sec_name[6:].strip()))
        if start_p is not None:
            ends = [p for p in pages if p >= start_p]
            end_p = max(ends) if ends else start_p
            loc = f'hlm. {start_p}' if end_p == start_p else f'hlm. {start_p}-{end_p}'
        else:
            loc = f'hlm. {min(pages)}-{max(pages)}' if pages else 'hlm. ?'
    elif sec_name == 'Lampiran' and lampiran_page:
        end_p = max(pages) if pages else lampiran_page
        loc = f'hlm. {lampiran_page}' if end_p == lampiran_page else f'hlm. {lampiran_page}-{end_p}'
    else:
        loc = f'hlm. {min(pages)}' if pages and min(pages) == max(pages) else (f'hlm. {min(pages)}-{max(pages)}' if pages else 'hlm. ?')
    add_chunk('permdagri23_2026', 'Permendagri 23/2026', 'normatif', NS_NORM, sec_name, loc, sec_txt,
              '3784a154b50f48f459772157f47b340793c38e7a04b268d05f0ea273c4a193f5', '2026-11-05', 'F')

# --- SE verified transcript chunks per butir ---
se_txt = (SUMBER/'se-100.4.4.1-9857-SJ-transkrip-terverifikasi.md').read_text(encoding='utf-8')
se_body = se_txt.split('---\n',2)[-1]
marker_intro = 'dengan ini disampaikan ketentuan:'
marker_close = 'Demikian disampaikan'
i1 = se_body.find(marker_intro)
i2 = se_body.find(marker_close)
se_preamble = se_body[:i1+len(marker_intro)] if i1 >= 0 else se_body
se_core = se_body[i1+len(marker_intro):i2] if i1 >= 0 and i2 >= 0 else ''
se_closing = se_body[i2:] if i2 >= 0 else ''
se_page_map = {1:1,2:1,3:1,4:2,5:2,6:2,7:2}
se_parts = [('Pembukaan & alamat', se_preamble, 'hlm. 1')]
se_marks = list(re.finditer(r'(?m)^([1-7])\.\s', se_core))
for i, m in enumerate(se_marks):
    end = se_marks[i+1].start() if i+1 < len(se_marks) else len(se_core)
    num = int(m.group(1))
    se_parts.append((f'Butir {num}', se_core[m.start():end], f'hlm. {se_page_map.get(num,2)}'))
if se_closing.strip():
    se_parts.append(('Penutup & pengesahan', se_closing, 'hlm. 2-3'))
for name, txt, loc in se_parts:
    add_chunk('se_9857_sj_2026', 'SE 100.4.4.1/9857/SJ', 'normatif', NS_NORM, name, loc, txt,
              sha256((SUMBER/'se-100.4.4.1-9857-SJ-transkrip-terverifikasi.md').read_bytes()), '2026-12-01', 'F',
              {'catatan': 'transkrip terverifikasi visual; nama penandatangan diredaksi'})

# --- Manual CAKRA per halaman ---
man_txt = (SUMBER/'manual-book-cakra.md').read_text(encoding='utf-8')
man_body = man_txt.split('---\n',2)[-1]
for m in re.finditer(r'<!-- HAL (\d+) -->', man_body):
    pass
page_blocks = re.split(r'(?=<!-- HAL \d+ -->)', man_body)
for blk in page_blocks:
    mm = re.match(r'<!-- HAL (\d+) -->\s*', blk)
    if not mm: continue
    pno = int(mm.group(1))
    add_chunk('manual_cakra', 'Manual Book CAKRA', 'pendukung_non_normatif', NS_NORM, f'Halaman {pno}', f'hlm. {pno}', blk,
              '5b39da7903a1598c76ce5c271c0e77300f333850194d8765924843cbb07c052c', '2026-01-01', 'F',
              {'catatan': 'non-normatif; tanggal berkas tidak diketahui (placeholder tanggal)'})

# --- R2 slides ---
r2_txt = (SUMBER/'r2-sosialisasi-cakra-bangda.md').read_text(encoding='utf-8')
r2_body = r2_txt.split('---\n',2)[-1]
slide_blocks = re.split(r'(?=<!-- HAL \d+ -->)', r2_body)
for blk in slide_blocks:
    mm = re.match(r'<!-- HAL (\d+) -->\s*', blk)
    if not mm: continue
    sno = int(mm.group(1))
    add_chunk('r2_sosialisasi_cakra', 'R2 Bahan Sosialisasi CAKRA Bangda', 'pendukung_non_normatif', NS_NORM, f'Slide {sno}', f'slide {sno} (PDF hlm. {sno})', blk,
              'd1e8342eee9e72926d1419b4f2fd5432650ee69aab5bef3a6e3e1573dc4371ba', '2026-12-28', 'F',
              {'catatan': 'non-normatif; snapshot NKO per 21 Des 2026 08.30 WIB (time-bound)'})

# --- Coaching slides ---
coach_body = coach
slide_blocks = re.split(r'(?===== SLIDE \d+ =====)', coach_body)
for blk in slide_blocks:
    mm = re.match(r'===== SLIDE (\d+) =====\s*', blk)
    if not mm: continue
    sno = int(mm.group(1))
    add_chunk('coaching_clinic_cakra', 'Coaching Clinic Aplikasi CAKRA', 'pendukung_non_normatif', NS_NORM, f'Slide {sno}', f'slide {sno}', blk,
              '8b62dd8d1daf54bb605dc4e59b2b33412fa2b06c0f93c22498e07dff9ae6ef68', '2026-07-16', 'F',
              {'catatan': 'non-normatif; tanggal inferensi dari nama berkas; PII diredaksi'})

# --- Laporan telaah (per heading) ---
for src, dst in report_map.items():
    p = SUMBER/dst
    txt = p.read_text(encoding='utf-8')
    h = sha256(p.read_bytes())
    doc_id = Path(dst).stem.replace('-','_')
    # ignore frontmatter lines
    secs = split_by_heading(txt, r'(?m)^#{1,3}\s+.+$', 'Bagian ')
    if not secs:
        secs = [('Laporan', txt)]
    for name, stxt in secs:
        add_chunk(doc_id, Path(dst).stem, 'laporan_telaah', NS_LAP, name.strip('# ').strip(), 'dokumen telaah', stxt,
                  h, '2026-12-29', 'F', {'catatan': 'laporan telaah; label F/I/V ada di teks'})

# ---------- 3. PII scan + validasi ----------
PII_PAT = re.compile(r'(?:\+62|62|0)8\d{7,12}|\b\d{18}\b|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
pii_hits = []
seen = set()
dupe = []
for c in chunks:
    if c['chunk_id'] in seen: dupe.append(c['chunk_id'])
    seen.add(c['chunk_id'])
    blob = c['text'] + ' ' + json.dumps({k:v for k,v in c.items() if k not in ('text',)}, ensure_ascii=False)
    if PII_PAT.search(blob):
        pii_hits.append({'chunk_id': c['chunk_id'], 'section': c['section'], 'matches': PII_PAT.findall(blob)[:5]})

if pii_hits:
    print('PII TERDETEKSI:', json.dumps(pii_hits[:10], ensure_ascii=False, indent=2))
    raise SystemExit(2)
if dupe:
    print('CHUNK ID DUPLIKAT:', dupe[:10]); raise SystemExit(3)
over = [c['chunk_id'] for c in chunks if c['char_len'] > MAXLEN]
if over:
    print('CHUNK > MAXLEN:', over[:10]); raise SystemExit(4)
bad_ns = [c['chunk_id'] for c in chunks if c['namespace'] == 'default' or not c['namespace'].startswith(('puu:', 'shared_'))]
if bad_ns: print('NAMESPACE TIDAK SAH:', bad_ns[:5]); raise SystemExit(5)

# ---------- 4. Tulis manifest ----------
with open(OUT/'chunks.jsonl','w',encoding='utf-8') as f:
    for c in chunks:
        f.write(json.dumps(c, ensure_ascii=False) + '\n')

from collections import Counter
per_doc = Counter(c['doc_id'] for c in chunks)
per_ns = Counter(c['namespace'] for c in chunks)
manifest = {
 'paket':'telaah-sikerja-baru-20261229 ingest_ready',
 'tanggal_dibuat':'2026-12-29',
 'status':'SIAP REVIEW — BELUM DI-INGEST (gate: integritas + persetujuan pengguna)',
 'sumber_folder': str(SUMBER),
 'max_chars_per_chunk': MAXLEN,
 'embedding_rencana': {'model':'nomic-embed-text','dimensi':768,'tabel':'knowledge_documents','db':'mcp_knowledge'},
 'namespace': {'puu:regulasi:pencari': per_ns.get(NS_NORM,0), 'puu:legal:analyst': per_ns.get(NS_LAP,0)},
 'jumlah_chunk': len(chunks),
 'total_karakter': sum(c['char_len'] for c in chunks),
 'chunk_per_doc': dict(per_doc),
 'pii_scan': {'status':'PASSED','regex':'telepon/email/NIP18','hits':0},
 'validasi': {'chunk_id_unik': True, 'semua_<=_2000': True, 'namespace_sah': True},
 'clean_refresh': {'prefix_id':'tbs_20261229_','catatan':'sebelum insert jalankan DELETE scoped WHERE id LIKE tbs_20261229_% (setelah approval)'},
 'catatan_ingest': 'Belum ada penulisan ke DB. Jalankan ingest_dry_run.py untuk rencana; apply hanya setelah approval eksplisit.',
 'sha256_sumber_6_berkas': {n: sha256((SRC/n).read_bytes()) for n in [
   'Permendagri No. 23 Tahun 2026.pdf','SE Tunjangan Kinerja_261202_114843.pdf','Manual_Book_Aplikasi_CAKRA.pdf',
   '160726 Bahan Coaching Clinic Aplikasi CAKRA_Bangda.pptx','R2_bahan sosialisasi cakra bangda.pdf','R2_bahan sosialisasi cakra bangda.pptx']}
}
(OUT/'manifest_ingest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
print('chunks:', len(chunks), '| per doc:', dict(per_doc))
print('total chars:', sum(c['char_len'] for c in chunks), '| max:', max(c['char_len'] for c in chunks))
print('PII: PASSED | unik: OK | namespace:', dict(per_ns))

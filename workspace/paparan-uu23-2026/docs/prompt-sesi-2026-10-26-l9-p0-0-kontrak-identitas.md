# Brief Sesi L9 — P0.0: Kontrak Identitas v2 + Perbaikan Alat Ukur (TASK-282)

**Tanggal:** 2026-10-26
**Eksekutor:** Antigravity (Gemini IDE Agent) — WSL/Linux, repo `/home/aseps/MCP`
**Task:** `tasks/04_backlog/TASK-282-kontrak-identitas-v2-dan-alat-ukur.md` *(dibuat di fase P0.0d)*
**Status report:** `tasks/05_status_reports/TASK-282-status.md` *(dibuat di fase P0.0d)*
**Status awal:** BACKLOG — belum ada kode, belum ada mutasi kanonik
**Prasyarat:** TASK-281 selesai (triage v1.1.0, 1.062 item, deterministik)

> **Jangan memuat ulang percakapan lama.** Semua angka, rumus, dan path bukti yang
> dibutuhkan ada di brief ini. Brief ini menggantikan plan file (yang berada di luar
> workspace dan tidak dapat kamu akses).
>
> **Sifat tugas: EKSEKUSI plan yang sudah disetujui.** Jangan mendesain ulang, jangan
> menawar keputusan yang sudah dikunci. Jika menemukan konflik dengan kondisi repo,
> **berhenti dan laporkan**, jangan menyimpang diam-diam.

---

## 1. Inisialisasi sesi (sebelum menyentuh kode)

1. Baca `/home/aseps/MCP/AGENTS.md` dan `/home/aseps/MCP/.agents/AGENTS.md`.
2. Baca `cline_config.json` dan `.clinerules` bila ada. Jika tidak ada, lanjutkan tanpa
   keduanya — ketiadaannya bukan blocker.
3. Hormati *Tiered Source of Truth*: `docs/00-meta/` > prosa bebas.
4. Daftarkan empat fase di `manage_task`: **P0.0a** Baseline, **P0.0b** Alat Ukur,
   **P0.0c** Identitas, **P0.0d** Penutupan.
5. Skrip sekali-pakai dan hasil antara → `<appDataDir>/brain/<conversation-id>/scratch/`.
   **Jangan** membuat file sementara di root repo, `storage/`, atau `/tmp`.
6. Bila kamu membuat diagram/alur untuk laporan: buat Canvas artifact di
   `<appDataDir>/brain/<conversation-id>/<nama>.md` dengan `UserFacing: true`. Jangan
   mencetak Mermaid mentah di chat; gunakan Unicode box-drawing bila perlu.

## 2. Baca dulu (maksimal 6 berkas)

1. `workspace/paparan-uu23-2026/scripts/fidelity_checks.py` — `page_coverage`, `verdict_of`
2. `workspace/paparan-uu23-2026/scripts/verify_output.py` — `check_fidelity`, `main`
3. `workspace/paparan-uu23-2026/tests/test_fidelity_checks.py` — tes lama yang harus diubah
4. `workspace/paparan-uu23-2026/scripts/build_pointers.py` (§`load_geometry`, `resolve_region`,
   `card_path`) — untuk memahami `card_path`, `conteks`, dan asal `NO_REGION`
5. `workspace/paparan-uu23-2026/storage/pointers/schema.json` — gaya skema & enum status
6. `tasks/02_completed/TASK-281-perbaikan-triage-r1-r4.md` — format task file yang harus diikuti

Jangan membaca seluruh `storage/pointers/*.jsonl` atau `diff-triage.json` secara manual;
gunakan kueri Python singkat.

## 3. Misi

Tetapkan **kontrak identitas** (`node_id` + `eval_item_key`) sebelum PageModel v2 dibangun,
dan perbaiki dua alat ukur yang akan dipakai menilai shadow evaluation.

Empat keluaran:

1. Spec kontrak identitas + schema PageModel v2 (kontrak saja).
2. Pustaka `identity.py` + CLI `build_identity_index.py` + baseline churn v1.
3. `fidelity_checks.page_coverage`: halaman tanpa token masuk pembagi.
4. `verify_output.py` menolak verdict `FAIL` tanpa waiver + unit test-nya.

**Non-goal:** tidak membangun PageModel v2, tidak mengubah resolver/L3/triage, tidak
menyentuh kanonik, tidak memanggil OCR/VLM/DLA.

## 4. Keputusan teknis terkunci

### K1 — Pisahkan `node_id` (internal v2) dan `eval_item_key` (jembatan diff v1↔v2)

```
node_id = sha256( source_fingerprint | page | node_type | struct_path )
```

- `bbox` **tidak** masuk hash; bbox hanya atribut + tie-breaker ordinal.
- `source_fingerprint` = sha artefak yang **benar-benar diparse**:
  - PDF asli → `meta.source.sha256`
  - PPTX → `meta.converted.pdf_sha256` (PDF turunan LibreOffice); `meta.source.sha256`
    dicatat sebagai parent.
  - Suffix versi: `f"{sha}:node-v2.0.0"`.
- **Kontrak stabilitas:** `node_id` stabil untuk `(source_fingerprint, builder_version)`
  yang sama. Perubahan logika ordinal/banding = **minor bump** `node-v2.x` → index lama
  dibuang, bukan dimigrasikan diam-diam. Ini yang mencegah churn lintas-konversi soffice.

`struct_path`:

```
page/<role>/<type>/<ordinal>[/<child_type>/<ordinal>...]
contoh: page/title/0
        page/body/1/card/0/table/0/row/3/cell/2
        page/figure/0
```

- `node_type` ∈ `{region, block, line, table, row, cell, figure, caption, list_item}`.
- `ordinal` = indeks antar-saudara **setipe**, urut `(band_index, y0, x0)` — geometri saja,
  bukan kebijakan reading order.

```
eval_item_key = sha256( eval-v1.0.0 | doc_id | page | field_role |
                        norm_tokens_hash | coarse_grid_cell | occurrence_in_grid )
```

- `field_role` = **kelas kasar**: `butir` | `narasi` | `kutipan`.
  Pemetaan: v1 `data[i]`→`butir`; v2 sel tabel→`butir`; `poin`/`inti_pesan`/`judul`/
  `anomali`→`narasi`; `kutipan[i]`→`kutipan`. Peran halus disimpan di `field_role_fine`.
  Tanpa kelas kasar, sel tabel v2 tidak akan pernah cocok dengan `data[i]` v1.
- `norm_tokens_hash`: NFKC → lowercase → token `[0-9a-zA-Z\u00c0-\u024f]+`
  (**digit dipertahankan**) → buang `common.STOPWORDS` → sort → join `\x1f` → `sha256[:16]`.
- `coarse_grid_cell`: grid **4×4** default dari center bbox; `"NA"` bila bbox tidak ada
  (umum di v1 `NO_REGION`). `col=min(3,int(cx/W*4))`, `row=min(3,int(cy/H*4))`.
- `occurrence_in_grid`: ordinal dalam grup `(doc, page, field_role, norm_tokens_hash)`,
  urut `(grid, y0, x0, card_path)`, nilai `None` → `(-1,-1)`.
- **Kebijakan tabrakan:** bila satu grup masih menghasilkan kunci kembar, eskalasi grid
  `4×4 → 6×6` **hanya untuk grup itu**; resolusi yang dipakai dicatat di laporan.

### K1b — Matcher berjenjang (lapisan matcher, bukan bagian rumus kunci)

```
pass 1  exact eval_item_key            → SAME
pass 2  eval_item_key tanpa grid       → PROMOTED / DEMOTED
pass 3  doc+page+field_role+token_hash → MOVED
pass 4  doc+token_hash                 → MOVED_PAGE
sisanya                                → NEW / MISSING
```

Alasan: item v1 `NO_REGION` (grid `NA`) yang resolve di v2 (grid `1,2`) punya kunci
berbeda. Tanpa pass 2–4, seluruh perbaikan grounding terbaca sebagai "item hilang +
item baru".

### K2 — Rumus resolver (spesifikasi untuk P0.3, **jangan diimplementasikan di sini**)

```
recall_needle  = |∩| / |needle|
precision_line = |∩| / |line|
OK bila node_scope cocok
   DAN recall_needle >= ambang
   DAN ( |∩| >= 3 token ATAU precision_line >= 0.6 ATAU konteks/koordinat parent terverifikasi )
AMBIGU bila >1 region setara
```

Rumus simetris `min(...)` membunuh kutipan 5 kata di dalam baris 25 kata (skor 0,20);
syarat minimum token tetap menahan kasus satu kata seperti "PROLEGNAS".

### K3 — Alat ukur ditarik ke P0.0

1. `page_coverage`: halaman tanpa token **masuk pembagi**.
2. `verify_output.py` punya unit test; `verdict: FAIL` tidak boleh lolos senyap.

## 5. Baseline terverifikasi (jangan diasumsikan berubah)

| Metrik | Nilai |
| :-- | --: |
| Dokumen | 17 |
| Fidelity saat ini | 17 PASS · 0 WARN · 0 FAIL; `coverage_avg` 0.991 |
| Pointer L4 | 994 = 414 `OK` + 557 `NO_REGION` + 23 residual |
| Triage | 1.062 item unik, skema v1.1.0, deterministik |
| `verify_output.py` | exit 0 |
| Digest kanonik (105 berkas) | `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` |

Catatan penting: `common.tokens(minlen=4)` **membuang digit dan stopwords**, sehingga
halaman berisi angka/grafik dihitung "tanpa token". Itu definisi yang dipakai — bukan bug.
Konsekuensinya, perbaikan pembagi akan **menurunkan** angka cakupan dokumen bergrafik.
Itu ukuran kebutaan grafik yang selama ini tersembunyi, bukan regresi.

## 6. Aturan wajib

1. Bahasa: dokumen, komentar kode, pesan commit → **Bahasa Indonesia**.
2. **Dilarang `sudo`** di dalam `/home/aseps/MCP` (termasuk `sudo pip/git/mv/chmod`).
3. Interpreter: `/home/aseps/MCP/.venv/bin/python` (bukan `python` sistem).
4. Storage isolation: artefak/laporan → `storage/reports/`; jangan menulis state ke
   `scripts/` atau `core/`.
5. **Dilarang menulis** ke `storage/{extracted,normalized,pointers,geometry,layout,semantic,conv}`,
   `storage/diff/*`, `scripts/build_pointers.py`, `scripts/run_semantic.py`,
   `scripts/build_diff_triage.py`.
6. Dilarang memakai MCP tool vision/OCR/RunPod/DLA, dan dilarang memakai `git_write` MCP.
   Tidak ada commit/push kecuali diminta eksplisit.
7. **Jangan menjalankan `make gate` penuh** (menyeret tes services di luar scope). Gate
   proyek ada di §9.
8. **Jangan mengubah `~/.gemini`.** Konfigurasi global kanonik ada di `config/global/` +
   script sync; task ini tidak memerlukannya.
9. Diff per fase **< 300 baris** (AGENTS §16). Jika gate gagal: berhenti, laporkan, jangan
   bypass (dilarang `--no-verify`, dilarang menelan exception).
10. Sebelum menyatakan selesai: jalankan gate + lampirkan output nyata. Jangan mengklaim
    angka yang tidak kamu ukur sendiri.

## 7. Fase kerja

### P0.0a — Baseline read-only (jangan mengubah apa pun)

- Baca `storage/reports/fidelity.json` apa adanya — **jangan regenerasi di fase ini**.
- Hitung proyeksi metrik baru secara read-only per dokumen:
  - `struct_source` = `meta.converted.pdf` bila ada, else `common.source_path(meta)`
  - `pages` = `common.baseline_pages(struct_source)`
  - `empty_indices` = halaman dengan `common.tokens(page, minlen=4)` kosong
  - `denominator` = `counted + len(empty_indices)`; `ratio_baru` = `covered/denominator`
- Catat exit `verify_output.py`, digest kanonik, dan hitungan pointer.
- Output: `storage/reports/p0-0-baseline.md` berisi tabel
  `slug | pages | counted | empty_pages | empty_page_indices | ratio_lama | ratio_baru |
  verdict_lama | verdict_proyeksi`, total empty pages, dan daftar dokumen yang akan berubah verdict.

**Gate:** angka dapat direproduksi; 0 mutasi kanonik.

### P0.0b — Perbaikan alat ukur

**B1. `fidelity_checks.page_coverage()`**
Halaman tanpa token tidak lagi di-`continue` dari pembagi; kumpulkan `empty_indices`.
`denominator = counted + len(empty_indices)`; `ratio = covered/denominator` (`None` bila 0).
Tambahkan ke hasil: `"denominator"`, `"empty_pages"` (jumlah), `"empty_page_indices"` (list 1-based).

**B2. `fidelity_checks.verdict_of()`**
Jika `checks["coverage"].get("empty_pages")`: tambahkan alasan
`"N halaman tanpa token baseline (tidak dapat diverifikasi): [indices]"` dan set `warn = True`.
Jangan jadikan `FAIL` hanya karena halaman kosong (halaman pembatas itu sah).

**B3. `tests/test_fidelity_checks.py`**
Tes lama `test_page_coverage_mengabaikan_halaman_tanpa_teks` **mengunci perilaku salah**.
Ganti menjadi `test_page_coverage_menghitung_halaman_kosong_dalam_pembagi`:
`body="kewenangan provinsi"`, `pages=["", "kewenangan provinsi daerah"]`
→ `counted=1`, `empty_pages=1`, `denominator=2`, `ratio=0.5`.
Tambah tes: verdict `WARN` memuat alasan halaman kosong; halaman kosong tidak memicu `FAIL`.

**B4. `verify_output.py`**
- Refaktor `main()` → `run_checks(source_dir) -> list[str]`; `main()` memanggil + print + return.
- `check_fidelity()`: slug hilang tetap problem (perilaku lama). **Tambah:** setiap dokumen
  ber-verdict `FAIL` menjadi problem **kecuali** ada waiver sah di
  `storage/reports/fidelity-waivers.json`:
  ```json
  {"waivers": [{"slug": "...", "reason": "...", "owner": "...", "expires_at": "YYYY-MM-DD"}]}
  ```
  Waiver tidak sah bila: tidak ada, `reason` kosong, atau `expires_at` < hari ini.
  `WARN`/`PASS` lolos.
- Buat template `storage/reports/fidelity-waivers.json` berisi `{"waivers": []}`.

**B5. `tests/test_verify_output.py` (baru)** — minimal 5 kasus, `tmp_path` + monkeypatch
atribut `common` (`EXTRACT_DIR`, `META_DIR`, `REPORT_DIR`, `MANIFEST`, `PROJECT`):
1. FAIL tanpa waiver → problem
2. FAIL + waiver sah → tanpa problem
3. FAIL + waiver kedaluwarsa → problem
4. WARN → tanpa problem
5. `run_checks()` mengembalikan `[]` untuk set bersih (smoke)

Catatan: `tests/conftest.py` sudah menambahkan `scripts/` ke `sys.path`, sehingga
`import verify_output` dan `import fidelity_checks` bekerja langsung.

**B6. Regenerasi & delta**
`/home/aseps/MCP/.venv/bin/python scripts/fidelity_checks.py`, lalu bandingkan dengan
proyeksi P0.0a dan tulis bagian **"Hasil aktual"** di `p0-0-baseline.md`.
Jika muncul verdict `FAIL` baru: **jangan buat waiver sendiri**. Laporkan slug + angka,
tunggu keputusan owner.

**Gate:** `pytest tests -q` hijau; `verify_output.py` exit 0; delta per dokumen terdokumentasi.

### P0.0c — Kontrak identitas

**C1. `docs/spec-kontrak-identitas-v2.md`** — spec mengikat, memuat seluruh isi §4
(K1, K1b, K2 sebagai catatan P0.3, kebijakan tabrakan, kontrak stabilitas).

**C2. `scripts/identity.py`** — pustaka murni, tanpa I/O global:

```python
ID_VERSION = "node-v2.0.0"
EVAL_VERSION = "eval-v1.0.0"
GRID_DEFAULT = 4
GRID_ESCALATED = 6

def source_fingerprint(meta) -> str
def node_id(fp, page, node_type, struct_path) -> str
def norm_tokens_hash(text) -> str
def coarse_grid_cell(bbox, width, height, grid) -> str
def eval_item_key(doc, page, field_role, text, bbox, page_size, occurrence, grid) -> str
def group_occurrences(items) -> dict
def match_items(v1_items, v2_items) -> dict
```

Deterministik: tanpa `time`, `random`, atau `uuid`.

**C3. `scripts/build_identity_index.py`** — CLI:
- Input: `storage/pointers/*.jsonl` + `storage/geometry/*.json` + `storage/extracted/_meta/*.meta.json`
- Output: `storage/reports/identity-v1.json`
- Isi: per item `{doc, page, field_role, field_role_fine, eval_item_key, grid, occurrence,
  token_hash}` + agregat `{total, unique_keys, duplicate_groups, collision_rate_by_doc,
  grid_escalations}`
- Default `--dry-run` (tidak menulis); `--apply` hanya menulis `storage/reports/`.

**C4. `storage/pagemodel-v2/schema.json`** — JSON Schema 2020-12 (kontrak saja, **tanpa**
artefak PageModel): `pages[] {page,width,height,reading_order[],regions[]}`; node
`{node_id,node_type,struct_path,bbox,role,text?,children[]}`; `table→rows→cells`; figure
`{bbox,caption,vector_density}`; `additionalProperties: false`; deskripsi Bahasa Indonesia;
gaya meniru `storage/pointers/schema.json`.

**C5. `tests/test_identity_contract.py`** minimal:
- `node_id` sama untuk input sama; berubah bila `page`/`node_type`/`struct_path` berubah;
  **tidak berubah** bila bbox digeser 0.5 pt.
- `eval_item_key` invarian saat urutan item diacak; beda untuk token pendek sama di grid
  berbeda; sama setelah normalisasi spasi/NFKC.
- matcher: `NO_REGION` v1 → resolve v2 = `PROMOTED` (bukan `NEW`+`MISSING`).
- determinisme: dua generate → byte identik.

**Gate:** dua `--apply` → sha256 `identity-v1.json` identik; kanonik tak termutasi.

### P0.0d — Dokumentasi & penutupan

- `tasks/04_backlog/TASK-282-kontrak-identitas-v2-dan-alat-ukur.md` — format mengikuti
  `tasks/02_completed/TASK-281-perbaikan-triage-r1-r4.md` (Latar Belakang, Tujuan,
  Non-Tujuan, Baseline, Fase & Gate, AC terukur, Risiko, Catatan Operasional, DoD,
  Log Perubahan).
- `tasks/05_status_reports/TASK-282-status.md` — `COMPLETED` hanya bila semua gate hijau.
- Sinkronkan manifest:
  `/home/aseps/MCP/.venv/bin/python scripts/sync_tasks_manifest.py`
  lalu `cd /home/aseps/MCP && make tasks-check`.
- Tambah 1–2 baris tautan spec di `README.md` proyek.
- Tulis hand-off P0.1 (PageModel shadow) di status report: 3–5 butir konkret.

## 8. Acceptance criteria (terukur)

1. `node_id` stabil terhadap pergeseran bbox; berubah bila `page`/`node_type`/`struct_path` berubah.
2. `eval_item_key` invarian terhadap urutan blok; membedakan duplikat token di grid berbeda.
3. Matcher mengklasifikasikan item yang resolve sebagai `PROMOTED`, bukan `NEW`+`MISSING`.
4. `--dry-run` tidak menulis; dua `--apply` → sha256 identik.
5. Halaman kosong masuk `denominator`; `empty_page_indices` terisi; tes lama diperbarui.
6. `verify_output.py`: FAIL tanpa waiver → exit 1; waiver sah → 0; waiver kedaluwarsa → 1;
   WARN → 0. Kelima kasus punya unit test.
7. Digest kanonik tetap `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`.
8. `pytest workspace/paparan-uu23-2026/tests -q` hijau; `make tasks-check` hijau.

## 9. Perintah verifikasi (jalankan & lampirkan output)

```bash
cd /home/aseps/MCP/workspace/paparan-uu23-2026
/home/aseps/MCP/.venv/bin/python -m pytest tests -q
/home/aseps/MCP/.venv/bin/python scripts/fidelity_checks.py
/home/aseps/MCP/.venv/bin/python scripts/verify_output.py ; echo exit=$?
/home/aseps/MCP/.venv/bin/python scripts/build_identity_index.py --dry-run
/home/aseps/MCP/.venv/bin/python scripts/build_identity_index.py --apply && sha256sum storage/reports/identity-v1.json
/home/aseps/MCP/.venv/bin/python scripts/build_identity_index.py --apply && sha256sum storage/reports/identity-v1.json
find storage/extracted storage/normalized storage/pointers storage/geometry storage/layout \
  -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum
# HARUS: ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c
cd /home/aseps/MCP && make tasks-check
```

## 10. Format laporan akhir

1. Status per fase P0.0a–d: LULUS/GAGAL + bukti (perintah + exit code + hash).
2. Tabel delta fidelity: `slug | ratio_lama | ratio_baru | verdict_lama | verdict_baru`.
3. Jika ada FAIL baru: berhenti, laporkan angkanya, **jangan** buat waiver sendiri.
4. Daftar berkas dibuat/diubah.
5. `identity-v1.json`: `total`, `unique_keys`, `duplicate_groups`, collision rate,
   `grid_escalations`.
6. Konfirmasi digest kanonik identik + 0 mutasi.
7. Hand-off P0.1: 3–5 butir.

## 11. Larangan eksplisit

- Tidak membangun PageModel v2 atau artefak `storage/pagemodel-v2/*.json` selain schema.
- Tidak mengubah `build_pointers.py`, `run_semantic.py`, `build_diff_triage.py`.
- Tidak menyentuh teks/artefak kanonik L0–L4.
- Tidak memanggil OCR/VLM/DLA.
- Tidak mengubah taksonomi `diff-triage`.
- Tidak commit/push; tidak `sudo`; tidak bypass gate.

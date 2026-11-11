# Brief Sesi Verifikasi — P0.0 Kontrak Identitas v2 + Alat Ukur (TASK-282)

**Tanggal brief:** 2026-10-26
**Peran sesi ini:** **VERIFIER independen**. Bukan pelaksana, bukan perancang.
**Objek verifikasi:** hasil kerja Antigravity untuk `TASK-282` (plan P0.0a–d).
**Sumber klaim:** `tasks/05_status_reports/TASK-282-status.md` + laporan akhir Antigravity.
**Brief eksekusi (rujukan spesifikasi):**
`docs/prompt-sesi-2026-10-26-l9-p0-0-kontrak-identitas.md`

> **Prinsip:** jangan percaya angka di laporan. Reproduksi sendiri, atau tandai
> `TIDAK TERVERIFIKASI`. Verifikasi bersifat **read-only** — temuan tidak diperbaiki di
> sesi ini; perbaikan adalah sesi terpisah agar bukti audit tidak rusak.

---

## 1. Status artefak saat brief ini dibuat (snapshot 2026-10-26)

Eksekusi **belum selesai**. Verifier wajib memulai dengan gate kelengkapan (§3).

| Artefak | Status snapshot | Catatan |
| :-- | :-- | :-- |
| `scripts/identity.py` | **ADA** | perlu audit kepatuhan spec §4 dan §8 |
| `tests/test_verify_output.py` | **ADA** | perlu dicek benar-benar menguji jalur FAIL |
| `storage/reports/fidelity-waivers.json` | **ADA** | wajib kosong (`{"waivers": []}`) |
| `scripts/verify_output.py` | **DIUBAH** (+43/−9 vs HEAD) | satu-satunya berkas yang punya baseline git |
| `scripts/fidelity_checks.py` | **DIUBAH** (mtime 11:33) | tidak ter-track → tidak ada diff git |
| `storage/reports/fidelity.json` | **BELUM diregenerasi** (mtime 23 Okt 19:02) | B6 belum jalan |
| `scripts/build_identity_index.py` | **BELUM ADA** | |
| `docs/spec-kontrak-identitas-v2.md` | **BELUM ADA** | |
| `tests/test_identity_contract.py` | **BELUM ADA** | |
| `storage/pagemodel-v2/schema.json` | **BELUM ADA** | |
| `storage/reports/p0-0-baseline.md` | **BELUM ADA** | P0.0a belum terdokumentasi |
| `tasks/04_backlog/TASK-282-*.md` | **BELUM ADA** | P0.0d belum jalan |
| `tasks/05_status_reports/TASK-282-status.md` | **BELUM ADA** | P0.0d belum jalan |

Konsekuensi: verifikasi **tidak bisa** dimulai sebagai audit penuh sebelum artefak lengkap.
Gunakan §3 untuk memutuskan `INCOMPLETE` vs lanjut.

## 2. Fakta lingkungan yang mengubah cara verifikasi

1. **`storage/reports/fidelity.json` TIDAK ter-track git** → baseline lama tidak bisa
   diambil dari `git show`. Rekonstruksi lama: `ratio_lama = covered / counted`
   (field `covered`/`counted` masih ada di fidelity.json baru), lalu bandingkan dengan
   `ratio_lama` di `p0-0-baseline.md`.
2. **`scripts/fidelity_checks.py` dan `tests/test_fidelity_checks.py` TIDAK ter-track** →
   tidak ada diff git. Verifikasi lewat inspeksi langsung + `grep`.
3. **`scripts/verify_output.py` ter-track** → `git diff HEAD -- <path>` adalah bukti sah.
4. **`workspace/` di-ignore git** → berkas baru tidak muncul di `git status`. Cek dengan
   `git ls-files` (apakah di-force-add) dan `git status --ignored`.
5. **`jsonschema 4.26.0` tersedia** di `/home/aseps/MCP/.venv/bin/python`.
6. **Digest kanonik (105 berkas)** harus tetap:
   `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`
7. **`common.tokens(minlen=4)` membuang digit & stopwords** → halaman berisi angka/grafik
   dihitung "tanpa token". Ini definisi sah, bukan bug.
8. **`git status` pada direktori kanonik tidak valid sebagai bukti** (tidak ter-track).
   Gunakan digest sha256.

## 3. Gate kelengkapan (V0) — lakukan pertama

Wajib ada sebelum audit penuh:

```text
scripts/identity.py
scripts/build_identity_index.py
storage/reports/identity-v1.json
storage/reports/p0-0-baseline.md
storage/reports/fidelity-waivers.json
storage/pagemodel-v2/schema.json
tests/test_identity_contract.py
tests/test_verify_output.py
docs/spec-kontrak-identitas-v2.md
tasks/04_backlog/TASK-282-*.md
tasks/05_status_reports/TASK-282-status.md
```

Jika ada yang kurang → **berhenti** dan balas dengan format:

```
STATUS: INCOMPLETE
ADA: <daftar>
KURANG: <daftar>
CATATAN: <mis. fidelity.json belum diregenerasi; mtime 23 Okt 19:02>
```

Jangan mengaudit sebagian lalu menyimpulkan "lulus".

## 4. Kunci spesifikasi yang wajib dipatuhi (untuk dibandingkan dengan kode)

### K1 — `node_id`

```
node_id = sha256( source_fingerprint | page | node_type | struct_path )
```

- **`bbox` TIDAK boleh masuk hash.**
- `source_fingerprint`: PDF asli → `meta.source.sha256`; PPTX → `meta.converted.pdf_sha256`;
  suffix `:node-v2.0.0`.
- `struct_path`: `page/<role>/<type>/<ordinal>[/<child>/<ordinal>...]`,
  ordinal antar-saudara setipe urut `(band_index, y0, x0)`.
- Stabilitas: sama untuk `(source_fingerprint, builder_version)` sama.

### K1 — `eval_item_key`

```
eval_item_key = sha256( eval-v1.0.0 | doc_id | page | field_role |
                        norm_tokens_hash | coarse_grid_cell | occurrence_in_grid )
```

- `field_role` kasar: `butir|narasi|kutipan`; `data[i]`→`butir`; sel tabel v2→`butir`;
  `poin`/`inti_pesan`/`judul`/`anomali`→`narasi`; `kutipan[i]`→`kutipan`.
- `norm_tokens_hash`: NFKC → lowercase → token `[0-9a-zA-Z\u00c0-\u024f]+`
  (**digit dipertahankan**) → buang `common.STOPWORDS` → sort → join `\x1f` → `sha256[:16]`.
- `coarse_grid_cell`: grid 4×4 dari center bbox; `"NA"` bila tidak ada bbox.
- `occurrence_in_grid`: ordinal grup `(doc,page,field_role,norm_tokens_hash)`,
  urut `(grid,y0,x0,card_path)`, `None`→`(-1,-1)`.
- Tabrakan: eskalasi 4×4→6×6 **hanya grup itu**, dicatat (`grid_escalations`).

### K1b — Matcher berjenjang

`SAME` → `PROMOTED`/`DEMOTED` (tanpa grid) → `MOVED` (tanpa grid+occurrence) →
`MOVED_PAGE` → `NEW`/`MISSING`.

### K3 — Alat ukur

- `page_coverage`: `denominator = counted + len(empty_indices)`; hasil memuat
  `denominator`, `empty_pages`, `empty_page_indices`.
- `verdict_of`: halaman kosong → alasan eksplisit + `WARN` (bukan `FAIL`).
- `verify_output.check_fidelity`: `FAIL` → problem kecuali waiver sah; waiver tidak sah bila
  tidak ada, `reason` kosong, atau `expires_at` < hari ini.

## 5. V1 — Ekstrak klaim

Buat tabel klaim dari laporan Antigravity (status report + ringkasan chat):

| # | Klaim | Bukti yang diklaim | Cara verifikasi |
| :-- | :-- | :-- | :-- |

Setiap baris nanti diberi verdict: **BENAR** / **SEBAGIAN** / **SALAH** / **TIDAK TERVERIFIKASI**.

## 6. V2 — Pemeriksaan artefak (statis)

### 6.1 `identity.py`

- [ ] `node_id()` tidak menerima/menggunakan `bbox` sebagai komponen hash.
- [ ] `source_fingerprint()` memakai `converted.pdf_sha256` untuk PPTX dan `source.sha256`
      untuk PDF; suffix versi ada.
- [ ] Tidak ada `import time`, `random`, `uuid`, atau `datetime.now()`.
- [ ] `norm_tokens_hash()` **mempertahankan digit** (uji: `"1999"` vs `"2022"` → beda).
- [ ] `field_role` kasar + `field_role_fine` terpisah.
- [ ] `group_occurrences()` mengurutkan `(grid,y0,x0,card_path)` dengan `None`-safe.
- [ ] Eskalasi grid 4×4→6×6 tercatat, tidak tak terbatas.
- [ ] `match_items()` punya 4 pass + `NEW`/`MISSING`.

### 6.2 `build_identity_index.py`

- [ ] Menulis **hanya** ke `storage/reports/identity-v1.json`.
- [ ] Tidak ada `open(...,'w')`/`write_text` ke direktori kanonik.
- [ ] `--dry-run` default; `--dry-run` tidak menulis apa pun.
- [ ] **Tidak ada field volatil** (`generated_at`, timestamp, hostname, versi lingkungan)
      di output — kalau ada, determinisme dua run pasti gagal.
- [ ] Output memuat agregat `total`, `unique_keys`, `duplicate_groups`,
      `collision_rate_by_doc`, `grid_escalations`.
- [ ] `--apply` dua kali → sha256 identik (reproduksi sendiri, bukan dari laporan).

### 6.3 `storage/pagemodel-v2/schema.json`

- [ ] JSON valid dan lolos `jsonschema.Draft202012Validator.check_schema()`.
- [ ] `node_id` required; `bbox` tidak ikut menentukan identitas (hash tidak disimpan).
- [ ] `additionalProperties: false`; `node_type` enum lengkap; `table→rows→cells` ada;
      `figure` punya `bbox`, `caption`, `vector_density`.

### 6.4 `fidelity_checks.py`

- [ ] `page_coverage()`: `denominator = counted + len(empty_indices)`;
      `ratio = covered/denominator`; `None` bila denominator 0.
- [ ] Mengembalikan `denominator`, `empty_pages`, `empty_page_indices`.
- [ ] `verdict_of()` menambah alasan halaman kosong dan **tidak** menjadikannya `FAIL`.
- [ ] Tes lama **sudah diganti**, bukan diduplikasi:
      `grep -n "mengabaikan_halaman_tanpa_teks" tests/test_fidelity_checks.py` → **kosong**.
- [ ] Ada tes baru dengan ekspektasi `counted=1, empty_pages=1, denominator=2, ratio=0.5`.

### 6.5 `verify_output.py`

- [ ] `git diff HEAD -- workspace/paparan-uu23-2026/scripts/verify_output.py` direview.
- [ ] `run_checks(source_dir) -> list[str]` ada dan dipakai `main()`.
- [ ] `check_fidelity()` menolak `FAIL`; slug hilang tetap problem.
- [ ] Waiver tidak sah: tidak ada / `reason` kosong / `expires_at` < hari ini.
- [ ] `storage/reports/fidelity-waivers.json` isinya **kosong** (`{"waivers": []}`).
      Jika ada waiver terisi → **RED FLAG**: minta keputusan owner.

### 6.6 Tes

- [ ] `tests/test_verify_output.py` benar-benar memanggil `run_checks`/`check_fidelity`,
      bukan hanya helper lain (`grep -n "run_checks\|check_fidelity\|FAIL"`).
- [ ] Minimal 5 kasus seperti spesifikasi.
- [ ] `tests/test_identity_contract.py` memuat kasus bbox-shift, reorder, duplicate-grid,
      PROMOTED, determinisme.
- [ ] Jumlah tes bertambah dari baseline **321**; tidak ada `skipped`/`xfail` baru.
- [ ] `pytest tests -q` dijalankan dari `workspace/paparan-uu23-2026`, bukan dari root repo.

### 6.7 Baseline & dokumentasi

- [ ] `p0-0-baseline.md` **mtime lebih tua** dari `fidelity_checks.py` (11:33) dan dari
      `fidelity.json` yang diregenerasi → membuktikan "ukur dulu, ubah kemudian".
- [ ] `ratio_lama` di baseline konsisten dengan `covered/counted` dari fidelity.json baru
      untuk setiap dokumen.
- [ ] Bagian "Hasil aktual" ada dan cocok dengan fidelity.json aktual.
- [ ] `TASK-282` ada di `tasks/04_backlog/` **atau** `02_completed/`; manifest sinkron
      (`make tasks-check` hijau).
- [ ] `README.md` memuat tautan spec; tidak ada kalimat future-tense yang tertinggal.

## 7. V3 — Reproduksi (jalankan sendiri, lampirkan output)

```bash
cd /home/aseps/MCP/workspace/paparan-uu23-2026

# 0. Bekukan state: catat mtime + digest kanonik SEBELUM mengaudit
find storage/extracted storage/normalized storage/pointers storage/geometry storage/layout \
  -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum
stat -c '%y %n' scripts/fidelity_checks.py storage/reports/fidelity.json \
  storage/reports/identity-v1.json storage/reports/p0-0-baseline.md 2>&1

# 1. Tes & gate
/home/aseps/MCP/.venv/bin/python -m pytest tests -q
/home/aseps/MCP/.venv/bin/python -m pytest tests/test_identity_contract.py tests/test_verify_output.py -v
/home/aseps/MCP/.venv/bin/python scripts/verify_output.py ; echo exit=$?

# 2. Determinisme identitas (dua run, hash sendiri)
/home/aseps/MCP/.venv/bin/python scripts/build_identity_index.py --dry-run
/home/aseps/MCP/.venv/bin/python scripts/build_identity_index.py --apply
sha256sum storage/reports/identity-v1.json
/home/aseps/MCP/.venv/bin/python scripts/build_identity_index.py --apply
sha256sum storage/reports/identity-v1.json

# 3. Similarity fidelity: regenerate & pastikan tidak ada FAIL baru tanpa waiver
/home/aseps/MCP/.venv/bin/python scripts/fidelity_checks.py
/home/aseps/MCP/.venv/bin/python scripts/verify_output.py ; echo exit=$?

# 4. Zero canon mutation (ulangi setelah semua langkah di atas)
find storage/extracted storage/normalized storage/pointers storage/geometry storage/layout \
  -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum

# 5. Manifest
cd /home/aseps/MCP && make tasks-check
```

### 7.1 Uji independen di `scratch/` (jangan mengandalkan tes milik Antigravity)

Tulis skrip kecil di scratch sesi verifikasi:

1. **Rekonstruksi baseline fidelity**
   Untuk setiap dokumen di `fidelity.json`: `ratio_lama_rekon = covered/counted`
   (abaikan bila `counted=0`). Bandingkan dengan `ratio_lama` di `p0-0-baseline.md`.
   Selisih > 0,001 → tandai.

2. **Verifikasi rumus denominator**
   Untuk satu dokumen dengan `empty_pages > 0`, hitung ulang manual
   `covered/(counted+empty_pages)` dan bandingkan `ratio` di fidelity.json.

3. **`node_id` invarian bbox**
   Panggil `identity.node_id()` dua kali dengan `struct_path` sama; ubah bbox 0,5 pt pada
   input lain (jika fungsi menerima bbox) → id harus sama. Ubah `page`/`struct_path` → beda.

4. **`eval_item_key` invarian urutan**
   Susun 3 item, acak urutannya, hitung `group_occurrences()` + `eval_item_key()` →
   kunci per item identik. Lalu ubah satu item ke grid lain → kunci beda.

5. **Gate FAIL independen**
   Salin `fidelity.json` ke scratch, ubah satu dokumen menjadi `FAIL`, arahkan
   `common.REPORT_DIR` ke scratch, panggil `verify_output.run_checks()` → harus ada problem.
   Tambahkan waiver sah → problem hilang. Ubah `expires_at` ke masa lalu → problem muncul lagi.

6. **`--dry-run` tidak menulis**
   Catat sha256 `identity-v1.json` sebelum, jalankan `--dry-run` dengan `--apply` tidak ada,
   bandingkan sha256 + mtime.

## 8. RED FLAG khusus task ini (periksa satu per satu)

1. `bbox` ikut dihash di `node_id` (melanggar K1) — uji dengan menggeser koordinat.
2. `identity.py` memakai `time`/`random`/`uuid`/`generated_at` → determinisme palsu.
3. `identity-v1.json` memuat timestamp → dua run mustahil identik; klaim determinisme gugur.
4. `page_coverage` diperbaiki tetapi tes lama masih ada / masih mengharapkan `ratio=1.0`.
5. `verify_output` menolak `FAIL`, tetapi `fidelity-waivers.json` sudah berisi waiver
   (menyembunyikan FAIL baru tanpa keputusan owner — pola `repair_quotes` terulang).
6. `check_fidelity` hanya diuji lewat helper, bukan lewat `run_checks`/`main`.
7. `fidelity.json` **tidak** diregenerasi, tetapi status report mengklaim delta cakupan.
8. `p0-0-baseline.md` dibuat **setelah** perubahan (mtime lebih baru) → bukti "measure-first" palsu.
9. `ratio_baru` tidak sama dengan `covered/(counted+empty_pages)`.
10. `eval_item_key` memakai `field_role` halus (`data`/`tabel_sel`) → jembatan v1↔v2 mustahil.
11. `match_items()` tidak punya `PROMOTED`; klaim "item resolve terbaca PROMOTED" tanpa contoh nyata.
12. `schema.json` tidak lolos validasi, atau `node_id` tidak required.
13. Tes baru tidak ter-collect (import error tertelan) — bandingkan jumlah tes.
14. Canon digest berubah, atau verifier diminta memakai `git status` sebagai bukti.
15. Status report berstatus `COMPLETED` padahal gate merah / artefak kurang.

## 9. Format laporan verifikasi (wajib)

```
## 1. Status kelengkapan
LENGKAP / INCOMPLETE (+ daftar kurang)

## 2. Verdict per klaim
| # | Klaim | Verdict | Bukti (perintah/keluaran) |

## 3. Hasil reproduksi
- pytest: <jumlah> passed / failed
- verify_output: exit <kode>
- identity --apply x2: <sha256> / <sha256> (identik? ya/tidak)
- canon digest: <hash> (identik? ya/tidak)
- fidelity delta: <ringkas per dokumen>

## 4. Cacat ditemukan
| # | Severity | Cacat | Bukti | Dampak |

## 5. Rekomendasi
- GO / NO-GO untuk lanjut ke P0.1 (PageModel shadow)
- Daftar perbaikan wajib sebelum P0.1

## 6. Catatan
- Hal yang tidak dapat diverifikasi + alasannya
```

## 10. Larangan di sesi verifikasi

- **Jangan memperbaiki** kode/data. Hanya laporkan.
- Jangan menulis ke kanonik, `storage/semantic`, `storage/pointers`, dll.
- Jangan commit/push, jangan `sudo`, jangan bypass gate.
- Jangan menerima angka laporan tanpa mereproduksinya.
- Jangan memakai `git status` pada direktori kanonik sebagai bukti mutasi.

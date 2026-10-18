# TASK-212: Investigasi & Remediasi Record Ganda pada Dataset Atomik SARM (KL-17 & KL-26)

**Dibuat:** 2026-10-17
**Status:** COMPLETED
**Priority:** HIGH (P1 — integritas data; menginflasi baseline record kanonik & seluruh turunannya)
**Assignee:** (agent — investigasi; remediasi menunggu go-ahead pemilik)
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Dataset kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}`
- Container: `storage/processed/saran_masukan_atomik/markdown/{kl}/*_clean.md` (`SARM_KL_17_Bappenas_clean.md`, `SARM_KL_26_Kemenekraf_clean.md`)
- Berkas sumber hulu: `storage/reports/saran_masukan_kl_extracted/17_Bappenas_*.md`, `26_Kementerian_Ekonomi_Kreatif_*.md`
- Generator atomizer: `scripts/atomize_saran_kl_squad2.py` (grup `OUTPUTS`) — beserta artefak batch squad
- Manifest & linter: `workspace/evaluasi-uu23-2014/manifests/dokumen_sumber.json`, `scripts/lint_sarmak_atomik.py`

---

## 1. Latar Belakang & Justifikasi

Saat verifikasi manual berkas `16_Bappenas` (TASK-211) ditemukan bahwa **satu berkas sumber menghasilkan record ganda**:
sumber `17_Bappenas_...` hanya memuat **11 heading** (`## 1.` … `## 11.`), tetapi dataset kanonik memuat **22 record KL-17**
yang **berpasangan identik** (`001`≡`012`, `002`≡`013`, …, `011`≡`022`).

Scan seluruh master (839 record) untuk **duplikat penuh** (semua field identik kecuali `id_usulan`) menemukan **14 grup duplikat → 14 record berlebih**:

| Dokumen | Record | Duplikat | Unik |
|:--|--:|--:|--:|
| `SARM-KL-17` (Bappenas) | 22 | 11 | 11 |
| `SARM-KL-26` (Kemenekraf) | 6 | 3 | 3 |
| **Total** | | **14** | |

**Artinya master `839` mengandung ~14 record fantom (efektif ~825 unik).** Ini menginflasi: angka baseline record,
`manifests/dokumen_sumber.json` (ringkasan per-artefak), serta kanal publik turunan (matriks redline / arsip `serve/`).
Kelas cacat ini **berbeda** dari TASK-211 (yang menangani "usulan terlewat" pada berkas nol-record); di sini justru sebaliknya — **record dobel**.

---

## 2. Konteks Sesi Sebelumnya (keterangan pemilik)

Eksekusi skrip atomik **disupervisi oleh agent Antigravity Hub**. Antigravity menyusun prompting ke sub-agent VS Code
dan **membagi batch menjadi Squad 1, Squad 2, Squad 3**, sementara Antigravity sendiri **juga ikut mengeksekusi** skrip.
⇒ Hipotesis utama: **eksekusi ganda/overlap lintas agen** (dua eksekutor menulis hasil untuk berkas yang sama, atau
penulisan bersifat *append* alih-alih *idempotent rewrite*) — menghasilkan baris duplikat untuk sebagian dokumen.

Catatan penting: **tidak semua dokumen terduplikasi.** `KL-09`/`KL-31`/`KL-35` sama-sama punya berkas di daftar
`narrative` **dan** `atomize` pada `OUTPUTS`, tetapi **tidak** terduplikasi → berarti "overlap daftar" saja **bukan**
penyebab tunggal; pola khusus `KL-17`/`KL-26` perlu diidentifikasi (bentuk konten/heading vs tabel).

---

## 3. Bukti Precompute (read-only, dapat direproduksi)

```bash
# 1) jumlah heading sumber vs jumlah record dataset
grep -cE '^## [0-9]+\.' storage/reports/saran_masukan_kl_extracted/17_Bappenas_Penyampaian_Masukan_UU_Pemda_sign_pdf.md   # -> 11
# 2) duplikat penuh seluruh master (bandingkan semua field minus id_usulan)
#    -> 14 grup (KL-17: 11, KL-26: 3)
# 3) contoh: SARM-KL-17-001 == SARM-KL-17-012 (minus id) -> True, halaman_sumber sama (Hal. 2)
```

Skrip inventaris read-only untuk verifikasi cepat dapat ditambahkan ke `workspace/evaluasi-uu23-2014/scripts/`
(sejalan konvensi `audit_folding_sumber.py`).

---

## 4. Tujuan

Menemukan **akar penyebab** record ganda secara pasti (mekanisme, bukan dugaan), lalu **menghapus duplikat secara
deterministik** dan **me-re-baseline** dataset/turunan tanpa merusak record yang sah.

## 5. Ruang Lingkup

**Termasuk:** investigasi read-only (log/batch/atomizer) → identifikasi mekanisme; remediasi ganda (dedup idempoten);
re-baseline + penyegaran snapshot & kanal publik; pelaporan temuan.

**Non-goals:** mengetik ulang/mengarang record; mengubah `inputs/` bebas; mengubah berkas ber-record yang tidak terduplikasi;
perubahan skema keempat.

---

## 6. Fase Kerja (bergate)

### Fase A — Investigasi akar (read-only) — SELESAI 2026-10-17
- [x] A.1 Telusuri mekanisme `scripts/atomize_saran_kl_squad2.py` yang bisa meng-*emit* ganda untuk dokumen berbasis heading.
- [x] A.2 Telusuri artefak batch/eksekusi multi-agen (Squad 1/2/3 + Antigravity) yang tersedia; cari bukti penulisan ganda
      (mis. batch yang memuat dokumen sama dua kali, atau tulis *append*).
- [x] A.3 Bandingkan karakteristik `KL-17`/`KL-26` (terduplikasi) vs `KL-09`/`KL-31`/`KL-35` (tidak) → tetapkan pembeda yang menentukan.
- [x] A.4 Petakan **semua** dokumen yang berpotensi terduplikasi (bukan hanya 14 yang terbukti), termasuk duplikat parsial.
- **Gate A:** laporan akar penyebab (mekanisme) + daftar terdampak. **Nol perubahan.**
  → [`workspace/evaluasi-uu23-2014/docs/investigasi-record-ganda.md`](../../workspace/evaluasi-uu23-2014/docs/investigasi-record-ganda.md)

### Fase B — Keputusan & remediasi — SELESAI 2026-10-17
- [x] B.1 Dedup deterministik (idempoten, **tanpa append**) atas 14 record berlebih pada `sarmak_master_atomik.{json,jsonl}`.
- [x] B.2 Regenerasi container `*_clean.md` (`KL_17`, `KL_26`) & ringkasan manifest; selaraskan hitungan.
- [x] B.3 Re-baseline: master `839` → **`825`**; segarkan snapshot `inputs/` (via `scripts/stage_inputs.py`) + kanal publik (matriks redline / arsip `serve/`).
- [x] B.4 Jalankan gate: lint kanonik **hijau**, baseline PG terjaga (492 / 164-164-164), drift/manifest sinkron.
- **Gate B:** bukti (0 duplikat, lint hijau, diff terbatas) + keputusan tercatat di `docs/keputusan.md` (**#27**).

---

## 7. Acceptance Criteria (Definisi Selesai, terukur)

- [x] **Akar penyebab teridentifikasi** (mekanisme konkret + bukti), bukan hipotesis.
- [x] **Duplikat penuh = 0** di master (bukti: `audit_record_ganda.py` → **0 grup**, exit 0).
- [x] Master diremajakan ke **825** record (839 − 14) dengan **diff terbatas hanya pada 14 baris duplikat** (added=0, removed=14, changed=0).
- [x] **Lint kanonik hijau** (`825 LOLOS`) & baseline PG terjaga (492 / 164-164-164).
- [x] Snapshot `inputs/` + kanal publik disegerkan; manifest dokumen sinkron (**44 dok / 825 record / 297 lampiran**).
- [x] Gate repo hijau: `pytest tests/test_tasks_manifest.py` + lint.

## 8. Subtasks

- [x] TASK-212-A: Investigasi akar record ganda (Fase A).
- [x] TASK-212-B: Dedup deterministik + re-baseline + penyegaran turunan (Fase B).

## 9. Dependensi

- Depends on: None (investigasi). Terkait: TASK-210 (klaster nol-record), TASK-206/207 (konformansi & metrik), TASK-205 (audit atomik), TASK-204 (ekstraksi naskah).
- Blocks: Toutalkan keputusan re-baseline yang bergantung pada angka record (kanal publik, evaluasi konformansi).

## 10. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Menghapus record yang sah (bukan duplikat) | Dedup hanya untuk grup yang **identik penuh** (semua field minus id); dry-run + laporan sebelum `--apply` |
| Re-baseline merusak turunan (kanal publik/baseline PG) | `.bak` + dry-run default + `--apply` + persetujuan pemilik; verifikasi baseline PG |
| Akar penyebab luput padahal duplikasi sistemik | Fase A.4 memetakan **semua** kandidat, termasuk duplikat parsial |
| Overlap antar-squad terulang di batch berikutnya | Setelah akar ditemukan → guardrail penulisan idempoten (tanpa append) |

## 11. Catatan

- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`). Proyek `workspace/evaluasi-uu23-2014` **tidak dilacak git** (integritas via hash `inputs/SOURCES.json`).
- Setiap mutasi dataset/DB: `.bak` + dry-run default + `--apply` + persetujuan eksplisit.
- Konteks multi-agen (Antigravity + Squad 1/2/3) dicatat sebagai kunci investigasi Fase A.2.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | Command Code Agent | Dibuat dari temuan verifikasi TASK-211 (berkas `16_Bappenas`): 14 grup duplikat penuh (KL-17 ×11, KL-26 ×3) menginflasi master 839; akar penyebab & remediasi disiapkan bergerbang |
| 2026-10-17 | ACTIVE | Command Code Agent | **Fase A SELESAI (read-only).** Akar = fallback `build()` mengiterasi `atomize + narrative` tanpa dedup; KL-17/KL-26 terdaftar di kedua daftar dan extractor primernya kosong ⇒ pass kedua menerbitkan ID baru (012–022 / 004–006). Tulis batch mode `"w"` ⇒ dugaan eksekusi ganda/append tidak terbukti & tidak diperlukan. Auditor baru `scripts/audit_record_ganda.py` (exit 1). Laporan: `docs/investigasi-record-ganda.md`. Temuan samping: `DAERAH-19-001/009` bukan duplikat, melainkan cacat pemetaan kolom (di luar lingkup). **Fase B menunggu go-ahead.** |
| 2026-10-17 | COMPLETED | Command Code Agent | **Fase B SELESAI (go-ahead pemilik).** Fix: `fallback_files = dict.fromkeys(atomize+narrative)` di `build()`. Kontrol determinisme: squad2/5 identik; squad3 −3 (`KL-26-004/005/006`), squad4 −11 (`KL-17-012…022`), 0 added/changed. Regenerasi hanya mengubah 2 container (`KL_17`, `KL_26`). Master **839 → 825** (`added=0`, `removed=14`, `changed=0`); target **445 BATANG / 297 LAMPIRAN / 83 KAJIAN**; lint **825 LOLOS**; PG **492 · 164/164/164**; manifest **44 dok / 825 rec / 297 lampiran**; snapshot COPY 8; kanal publik (**825 butir**) & 43 halaman dokumen disegarkan; auditor duplikat **exit 0**. Keputusan **#27**. |

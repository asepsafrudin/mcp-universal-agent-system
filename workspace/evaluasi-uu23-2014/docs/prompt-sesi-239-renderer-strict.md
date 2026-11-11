# Prompt Sesi 239 — Renderer Matriks Strict (TASK-238)

**Baca ini dulu. Jangan memuat ulang percakapan lama.**  
Anda mengambil alih **TASK-238** di `/home/aseps/MCP`.

## 1. Status saat ini

- Master atomik **778 record aktif**; **belum diubah**.
- Peta presentasi strict sudah dibuat dan direkonsiliasi **778 = 778**:
  - I — Redline Batang **158**
  - II — Redline Lampiran **206**
  - K1 — Kajian Eksplisit **75**
  - K2 — Kajian Permasalahan **116**
  - K3 — Harmonisasi & Klarifikasi **99**
  - K4 — Status & Tindak Lanjut **124**
- Matriks publik dan arsip **masih versi lama**; renderer belum mendukung struktur strict.
- Sisa keputusan:
  - **7 keputusan legal** di decision sheet (belum diterapkan).
  - **38 HITL** (30 telaah, 5 koreksi manual, 3 rekomendasi).
  - **25 `PERLU_KEPUTUSAN`** (norma kosong) dan **13 `KEWENANGAN_PARSIAL`**.

## 2. Baca hanya ini

1. Task: `tasks/01_active/TASK-238-renderer-matriks-strict-uu23.md`
2. Peta final: `workspace/evaluasi-uu23-2014/storage/reports/strict-final-preview.md`
3. Peta mesin: `.../storage/reports/strict-presentasi.jsonl`
4. Decision sheet: `.../storage/reports/decision-sheet.md`
5. `workspace/evaluasi-uu23-2014/review/README.md`
6. Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`

## 3. Keputusan yang sudah diterapkan

- `SARM-DAERAH-02-045` dkk. (6 record) → K2 `USULAN_TANPA_DRAFT`.
- `SARM-DAERAH-02-089` → K3 `CATATAN_TRANSISI` (bukan penghapusan).
- `SARM-DAERAH-04-011` → K2 `CATATAN_PERMASALAHAN`, `LOKUS_INFERENSI`.
- Data quality: `06-088` duplikat, `08-124` bukan usulan, `08-066` OCR rusak.
- **Belum** diterapkan: 7 keputusan legal di `decision-sheet`.

## 4. Urutan kerja

1. **Cek ledger keputusan.** Jika `storage/attestations/keputusan-manual.jsonl` sudah ada:
   - validasi (`--require-two-person`), lalu `apply_keputusan_manual.py --apply`.
   - Regenerasi `build_strict_final.py`.
2. **Kontrak data renderer (238-A).** Baca `strict-presentasi.jsonl`; pastikan 778 ID unik,
   `presentasi`/`alasan`/`lokus` terisi.
3. **Renderer strict (238-B–D).**
   - I/II: hanya section `I_REDLINE_BATANG`/`II_REDLINE_LAMPIRAN`; teks normative;
     **tanpa** fallback kewenangan dan **tanpa** `*Rekomendasi:*`.
   - K1: kartu kajian (judul, pertimbangan, dasar hukum).
   - K2/K3/K4: kelompok per lokus, badge alasan, tautan sumber.
   - Header: rekonsiliasi 778 + “dipindah, bukan dihapus”.
4. **Dry-run + diff (238-E).** Output ke direktori preview, diff vs matriks terbit;
   pastikan hanya perubahan yang disengaja.
5. **Gate + publikasi (238-F).** Backup md/html/public asset; render; publish; arsip;
   PII; HTTP; pytest.
6. **Metrik & dokumentasi (238-G).** Denominator gerbang baru; metrik lama tetap terbit.

## 5. Gate wajib

```bash
P=/home/aseps/MCP/.venv/bin/python
$P workspace/evaluasi-uu23-2014/scripts/build_strict_final.py
$P workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py --dry-run --output-dir /tmp/matriks-strict
$P -m pytest workspace/evaluasi-uu23-2014/tests -q
# setelah diff disetujui:
$P scripts/render_matriks_html.py
$P scripts/publish_public.py
$P workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py
```

## 6. Aturan

- Tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- Jangan mengubah master atomik pada task ini.
- Jangan publikasi tanpa backup + diff + persetujuan.
- Jangan mencampur teks rekomendasi/masalah ke I/II.
- Preview/decision sheet disinkronkan oleh `build_review_uu23.py`; jangan hapus manual.

## 7. Jebakan yang sudah ditemukan

- **Shared slug**: `05+06 Kalbar` dan `27+28 Perumahan` berbagi berkas bersih; filter record
  harus memakai `berkas_bersih`, bukan `dokumen_sumber`.
- **`<br>` leakage**: normalisasi `<br>` sebelum escape; jangan tampilkan tag mentah.
- **`rujukan_pasal` tercemar**: ambil prefiks lokus; sisanya ke `pokok_masalah`.
- **Lokus inferensi**: `Pasal 350` pada 04-011 tidak eksplisit di sumber; tandai
  `LOKUS_INFERENSI` dan biarkan verifikator mengusulkan.

## 8. Task

`tasks/01_active/TASK-238-renderer-matriks-strict-uu23.md`

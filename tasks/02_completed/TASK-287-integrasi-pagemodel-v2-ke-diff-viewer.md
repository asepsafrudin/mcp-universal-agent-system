# TASK-287: Integrasi PageModel v2 & Hasil Pencocokan Identitas ke Visualizer HTML Diff (storage/diff)

**Dibuat:** 2026-10-26  
**Status:** COMPLETED (sesi L13)  
**Priority:** HIGH (visualisasi spasial butir PROMOTED, tab PageModel v2, dan badge evolusi identitas di viewer diff)  
**Assignee:** Antigravity (Gemini IDE Agent, sesi L13)  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L13 / Presentasi Visual Hilir)  
**Terkait:** TASK-286 (resolver semantik P0.3), TASK-285 (pengayaan PageModel v2 & cut-over), TASK-283 (PageModel v2 shadow mode), TASK-280 (diff viewer L7)  
**Target artefak:**
- `scripts/build_page_diff_html.py` (integrasi pembaca PageModel v2 & hasil pencocokan identitas)
- `storage/diff/_assets/{style.css,app.js}` (styling badge evolusi & layer overlay PROMOTED)
- `storage/diff/index.html` dan `storage/diff/<slug>.html` (17 dokumen teregenerasi dengan `--reuse-images --reproducible`)
- `tests/test_page_diff.py` (unit test pelengkap untuk fitur visualizer PageModel v2)
- `workspace/paparan-uu23-2026/README.md` (dokumentasi seksi L13)
- `tasks/05_status_reports/TASK-287-status.md` (laporan status penyelesaian)
**Basis path:** `scripts/`, `storage/`, `tests/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

Pada Fase P0.1–P0.3 (TASK-283, TASK-285, TASK-286), infrastruktur PageModel v2 kanonik (15.095 node) dan resolver semantik berjenjang telah sukses merekonsiliasi data:
- Sebanyak **310 butir `NO_REGION`** berhasil diangkat menjadi **`PROMOTED`** dengan koordinat spasial grid dan bounding box presisi.
- Sebanyak **200 butir** berstatus `SAME`, **104 butir** `MOVED`, dan **461 pasangan semantik** terpetakan di halaman asalnya.
- Sebanyak **838 figur** memiliki densitas vektor dan **379 blok** terklasifikasikan sebagai peran `kutipan`.

Namun, visualizer web interaktif pada [`storage/diff/`](storage/diff/) sebelumnya masih beroperasi menggunakan data pointer v1 lama:
1. Butir `NO_REGION` yang kini telah berstatus `PROMOTED` masih tampil tanpa kotak overlay di atas gambar slide (`bbox: null`).
2. Tab tata letak masih menampilkan rekonstruksi heuristik kolom ad-hoc lama, bukan pohon hierarki dokumen PageModel v2 yang kaya atribut.
3. Reviewer/pengguna belum dapat melihat badge status evolusi identitas (`PROMOTED`, `SAME`, `MOVED`) secara langsung pada butir-butir bukti saat meninjau slide.

Oleh karena itu, sesi kerja **Sesi L13 / TASK-287** dilaksanakan untuk mengalirkan hasil-hasil mutakhir PageModel v2 dan rekonsiliasi semantik ke dalam antarmuka visual `storage/diff`.

---

## 2. Tujuan & Realisasi

1. **F0 — Recon & Desain UI Visualizer:**
   - Audit skema data `identity-v2-match.json` dan `pagemodel-v2/*.json` untuk pemetaan ke elemen viewer.
   - Tetapkan skema warna layer overlay: aksen Cyan `#0891b2` dengan label `★` untuk `PROMOTED`, chip status evolusi identitas, serta styling pohon dokumen.
2. **F1 — Integrasi Data ke `build_page_diff_html.py`:**
   - Bangun pemuat data `load_pagemodel_pages(slug)` dan `load_identity_matches()`.
   - Perkaya butir pointer L4 di `load_pointers(slug)` dengan atribut evolusi identitas (`evolution_status`, `v2_bbox`, `v2_grid`, `v2_score`, `v2_match_type`, `v2_node_id`). Terbukti 310 dari 310 butir `PROMOTED` (100%) memiliki koordinat valid.
3. **F2 — Implementasi Template & Styling Viewer:**
   - Tambahkan layer overlay baru di atas gambar slide untuk butir `PROMOTED` (`.ov-ptr-promoted`, label `data[...] ★`, tooltip identitas v2).
   - Tambahkan tab visualisasi baru: **PageModel v2** (`render_pagemodel_tab`, hierarki simpul, peran `kutipan`, densitas vektor figur, reading order).
   - Sematkan chip status evolusi dan koordinat leaf v2 di tabel Bukti L4.
4. **F3 — Regenerasi Penuh & Uji Kualitas:**
   - Jalankan `build_page_diff_html.py --reuse-images --reproducible` untuk seluruh 17 dokumen tanpa merender ulang 311 gambar PNG.
   - Verifikasi hasil: 310 overlay promoted terpasang, 812 chip badge promoted tersebar, 311 halaman memiliki tab PageModel v2 aktif.
   - Jalankan seluruh suite 393 test pytest (100% lolos) dan `verify_output.py`.
5. **F4 — Verifikasi Gerbang & Penutupan:**
   - Buktikan zero canon mutation (digest 105 berkas kanonik tetap `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`).
   - Daftarkan penyelesaian task pada manifest global dan buat status report penutupan di `tasks/05_status_reports/TASK-287-status.md`.

---

## 3. Batasan Ketat (Non-Tujuan)

- **TIDAK** memutasi berkas kanonik di `storage/{extracted,normalized,pointers,geometry,layout}`.
- **TIDAK** merender ulang 311 gambar PNG halaman (menggunakan `--reuse-images` untuk efisiensi komputasi).
- **TIDAK** mengubah isi data PageModel v2 atau `identity-v2-match.json` (hanya bertindak sebagai konsumen read-only).
- **DILARANG `sudo`** di seluruh workspace.

---

## 4. Hasil & Bukti Eksekusi

### 4.1 Visualizer Diff Terpadu
- **Overlay Spasial PROMOTED:** 310 butir `NO_REGION` v1 kini digambar sebagai kotak spasial berkelas `.ov-ptr-promoted` dengan warna aksen Cyan `#0891b2`, z-index 3, label `★`, dan tooltip resolusi semantik.
- **Tabel Bukti L4:** Dilengkapi kolom `Evolusi v2` dengan chip badge (`PROMOTED`, `SAME`, `MOVED`, `MISSING`), serta menampilkan koordinat leaf node v2 dan grid cell (`4x4:r...c...`).
- **Tab PageModel v2:** Tersedia di seluruh 311 halaman dokumen, menampilkan ringkasan statistik (total simpul, region, blok, figur, kutipan), pohon simpul interaktif dengan kedalaman terindentasi, densitas vektor figur, peran kutipan, dan urutan baca (`reading_order`).

### 4.2 Pengujian & Integritas
- **Unit Testing:** 32 passed di `tests/test_page_diff.py` (termasuk 6 test baru).
- **Suite Keseluruhan:** 393 passed di `workspace/paparan-uu23-2026/tests`.
- **Konsistensi Pipeline:** `scripts/verify_output.py` menghasilkan `✅ Verifikasi lolos: 17 dokumen, manifest, INDEX, dan verdict konsisten`.
- **Integritas Kanonik:** Digest SHA-256 pada 105 berkas kanonik L0–L4 tetap identik di `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` (`Matches expected: True`).

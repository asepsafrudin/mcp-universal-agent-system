# TASK-288: Audit Visual Manual Halaman Berstatus Warning / Anomali (Sesi L14 / Human-in-the-Loop Review Diff)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED (sesi L14)  
**Priority:** HIGH (audit visual langsung oleh manusia melalui visualizer storage/diff, pembahasan interaktif temuan warning, token loss, dan anomali tata letak)  
**Assignee:** Antigravity (Gemini IDE Agent, sesi L14) & User (Lead Reviewer)  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L14 / Validasi Visual & Human Inspection)  
**Terkait:** TASK-287 (integrasi PageModel v2 & evolusi identitas di viewer), TASK-286 (resolver semantik), TASK-281 (triage defect R1–R4), TASK-280 (diff viewer L7)  
**Target artefak:**
- `storage/reports/manual-visual-audit.md` (katalog catatan & disposisi verifikasi hasil observasi manusia per halaman)
- `storage/reports/manual-visual-audit.json` (data terstruktur disposisi audit visual manual)
- `workspace/paparan-uu23-2026/README.md` (dokumentasi sesi L14)
- `tasks/05_status_reports/TASK-288-status.md` (laporan status penyelesaian sesi L14)
**Basis path:** `scripts/`, `storage/`, `tests/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

Visualizer web interaktif [`storage/diff/`](workspace/paparan-uu23-2026/storage/diff/) yang dibangun pada TASK-280 dan disempurnakan pada TASK-287 menyajikan perbandingan berdampingan (*side-by-side*) antara citra asli slide presentasi (kiri) dan data ekstraksi struktural, bukti L4, serta temuan otomatis (kanan).

Meskipun sistem ekstraksi otomatis telah mencapai status PASS dan 100% invarian kanonik terpenuhi, masih terdapat **103 halaman** yang memiliki penanda status **`warn` / `warning`** yang tersebar di 16 dokumen. Indikator peringatan ini mencakup:
1. **Temuan Semantik (`WARNING`):** Angka di kartu L3 yang tidak terdeteksi di teks ekstraksi (mis. angka dalam diagram lingkaran, bagan grafik, atau tabel gambar), rujukan hukum berstatus dicabut/sebagian dicabut, atau rujukan tanpa konteks.
2. **Cakupan Token / Beda Token (`token 85%–94%`):** Sebagian token teks sumber PDF/PPTX baseline tidak masuk ke teks ekstraksi (mis. label aksis diagram, watermark, atau nomor slide).
3. **Cakupan Karakter Lemah (`cakupan < median`):** Halaman slide dengan teks sangat ringkas atau dominan gambar/infografis visual.
4. **Presisi Bukti L4 Awal (`NO_REGION` v1):** Butir kutipan yang memerlukan verifikasi manual apakah posisinya pada slide bersesuaian dengan kotak spasial v2 (aksen Cyan `★`).
5. **Urutan Baca Multi-Kolom (`urutan baca: N lompatan`):** Potensi disorientasi alur baca teks pada tata letak kompleks.

Anomali-anomali di atas tidak dapat diselesaikan secara buta oleh algoritma tanpa validasi visual manusia (*human-in-the-loop inspection*). Diperlukan sesi audit visual interaktif di mana pengguna dan asisten meninjau halaman demi halaman melalui antarmuka web diff dan menetapkan status disposisi resmi.

---

## 2. Taksonomi Disposisi Audit Visual

Setiap halaman ber-`warn` yang ditinjau akan diberikan salah satu dari 4 status disposisi kanonik:
- **`VERIFIED_INTENDED` (Sesuai Desain):** Anomali merupakan karakteristik alami slide (mis. diagram infografis murni, cover judul, token hilang berupa nomor slide dekoratif). Tidak ada tindakan perbaikan yang diperlukan.
- **`WAIVER_JUSTIFIED` (Pengecualian Berdasar):** Angka/kutipan berada di dalam gambar bitmap atau grafik vektor yang memang tidak memiliki layer teks OCR, namun maknanya valid secara visual.
- **`ACTION_CARD_ERRATA` (Koreksi Kartu L3):** Kartu L3 salah mengutip angka atau menyitir rujukan yang keliru; perlu catatan errata kartu.
- **`ACTION_EXTRACTION_GAP` (Celah Ekstraksi):** Terdapat teks substantif penting pada slide yang terlewatkan oleh ekstraktor teks; perlu ditandai untuk penanganan khusus.

---

## 3. Rencana Kerja Bernomor (Sesi L14)

- **Fase F0 — Inventarisasi & Klasterisasi Halaman Ber-Warn:**
  Ekstraksi katalog lengkap 103 halaman berstatus warn/warning dari `storage/diff/*.html`, dikelompokkan menurut dokumen dan tingkat keparahan (prioritas tinggi: dokumen aktif pengguna `diskusi-kemendagri-9-maret-2026` dan dokumen dengan temuan terbanyak).
- **Fase F1 — Audit Interaktif Dokumen Prioritas (Klaster 1):**
  Pembahasan interaktif halaman demi halaman untuk dokumen aktif pengguna (`diskusi-kemendagri-9-maret-2026`) dan dokumen klaster pertama (`bahan-sekretaris-29-april-2026`, `pengantar-diskusi-uu-23`).
- **Fase F2 — Audit Interaktif Dokumen Grafis & Analitik (Klaster 2):**
  Pembahasan interaktif halaman pada dokumen padat grafik dan angka (`fgd-revisi-uu-23-2014-copy`, `materi-fitra-fgd-dagri-uu-23-tahun-2014`, `share-bappenas-...`).
- **Fase F3 — Audit Dokumen Regulasi & Rekomendasi (Klaster 3):**
  Pembahasan interaktif halaman pada sisa dokumen regulasi dan kebijakan otonomi daerah.
- **Fase F4 — Konsolidasi Disposisi, Laporan Audit & Penutupan Sesi:**
  Kompilasi seluruh keputusan verifikasi manusia ke dalam `storage/reports/manual-visual-audit.{md,json}`, pembaruan README, dan penyusunan laporan status TASK-288.

---

## 4. Batasan Ketat (Non-Tujuan)

- **DILARANG** memutasi berkas kanonik L0–L4 (`storage/{extracted,normalized,pointers,geometry,layout}`).
- **DILARANG `sudo`** di seluruh workspace.
- **TIDAK** menjalankan aksi perbaikan kode/data sebelum keputusan audit visual disepakati bersama pengguna dalam sesi.
